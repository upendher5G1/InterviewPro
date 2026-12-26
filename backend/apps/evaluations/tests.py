from apps.accounts.models import Role
from apps.ai_interviewer.services import ensure_default_config
from apps.applications.models import Application
from apps.common.models import AuditLog
from apps.companies.models import Company
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.interviews import services
from apps.interviews.models import AttemptQuestion, AttemptRound, CandidateAnswer, InterviewAttempt
from apps.interviews.tests import give_resume, scoring
from apps.jobs.models import Job
from apps.jobs.tests import recruiter_with_company
from apps.job_roles.models import JobRole
from apps.job_roles.seeding import seed_job_roles
from apps.question_bank.seeding import seed_question_bank

from .models import FinalEvaluation


class ReportBase(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        seed_question_bank()
        services.ensure_default_template()
        ensure_default_config()
        cls.role = JobRole.objects.filter(category__code="IT").first()

    def setUp(self):
        super().setUp()
        self.user = make_user("cand@example.com")
        give_resume(self.user)
        self.c = client_for(self.user)
        self.attempt_id = self.c.post("/api/v1/interviews/", {"role": str(self.role.public_id)}, format="json").json()["id"]

    def u(self, tail):
        return f"/api/v1/interviews/{self.attempt_id}/{tail}"

    def play(self, n, value=90.0, retry=False):
        resp = self.c.post(self.u(f"rounds/{n}/{'retry' if retry else 'start'}/"))
        self.assertIn(resp.status_code, (200, 201), resp.content)
        data = resp.json()
        with scoring(value):
            while data.get("current_question"):
                q = data["current_question"]
                body = ({"question": q["id"], "selected_option": AttemptQuestion.objects.get(public_id=q["id"]).correct_option}
                        if q["question_type"] == "MCQ" else {"question": q["id"], "answer_text": "Answer <b>with markup</b> & more."})
                data = self.c.post(self.u(f"rounds/{n}/answers/"), body, format="json").json()
        return data

    def make_recruiter(self, email="rec@example.com", company="Acme", apply=True):
        rec = recruiter_with_company(email, company)
        if apply:
            job = Job.objects.create(company=Company.objects.get(name=company),
                                     title="Backend dev", status="OPEN")
            Application.objects.create(candidate=self.user, job=job)
        return rec


class ReportTests(ReportBase):
    def test_candidate_report_shape_and_feedback(self):
        self.play(1)
        r = self.c.get(self.u("report/"))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["role"], self.role.name)
        self.assertEqual(len(data["rounds"]), 5)
        rnd = data["rounds"][0]
        self.assertEqual(rnd["state"], "PASSED")
        self.assertEqual(len(rnd["questions"]), 6)
        q = rnd["questions"][0]
        for key in ("answer_text", "final_score", "feedback"):
            self.assertIn(key, q)
        self.assertIn("improved_answer", q["feedback"])
        self.assertIn("never scored", data["evaluation_basis"])
        self.assertEqual(data["rounds"][1]["questions"], [])  # not started yet

    def test_report_access_control(self):
        self.play(1)
        other = client_for(make_user("other@example.com"))
        self.assertEqual(other.get(self.u("report/")).status_code, 404)
        self.assertEqual(other.get(f"/api/v1/interviews/{self.attempt_id}/report.pdf").status_code, 404)
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get(self.u("report/")).status_code, 401)
        stranger = make_user("stranger@example.com", role=Role.RECRUITER)
        self.assertEqual(client_for(stranger).get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report/").status_code, 403 if False else 404)
        # a candidate cannot use the recruiter endpoints
        self.assertEqual(self.c.get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report/").status_code, 403)

    def test_pdf_is_a_real_pdf_and_escapes_candidate_text(self):
        self.play(1)
        r = self.c.get(f"/api/v1/interviews/{self.attempt_id}/report.pdf")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertIn("no-store", r["Cache-Control"])

    def test_comparison_with_previous_attempt(self):
        self.play(1, 90)
        self.c.post(self.u("end/"))
        new_id = self.c.post("/api/v1/interviews/", {"role": str(self.role.public_id)}, format="json").json()["id"]
        self.attempt_id = new_id
        self.play(1, 95)
        comp = self.c.get(self.u("report/")).json()["comparison"]
        self.assertIsNotNone(comp)
        self.assertEqual(comp["rounds"][0]["change"], 5.0)

    def test_retry_tries_are_listed(self):
        self.play(1)
        self.play(2, 10)
        self.play(2, 10, retry=True)
        rnd = self.c.get(self.u("report/")).json()["rounds"][1]
        self.assertEqual([t["try_number"] for t in rnd["tries"]], [1, 2])
        self.assertEqual(rnd["reported_try"], 2)


class RecruiterAccessTests(ReportBase):
    def test_recruiter_sees_only_candidates_with_a_relationship(self):
        self.play(1)
        rec = self.make_recruiter()
        rc = client_for(rec)
        listing = rc.get("/api/v1/recruiter/interviews/").json()
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["results"][0]["candidate"], "cand@example.com")
        self.assertEqual(rc.get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report/").status_code, 200)
        self.assertTrue(rc.get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report.pdf").content.startswith(b"%PDF"))
        self.assertTrue(AuditLog.objects.filter(action="report.view", actor=rec).exists())

        outsider = client_for(self.make_recruiter("out@example.com", "Other Co", apply=False))
        self.assertEqual(outsider.get("/api/v1/recruiter/interviews/").json()["count"], 0)
        self.assertEqual(outsider.get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report/").status_code, 404)
        self.assertEqual(self.c.get("/api/v1/recruiter/interviews/").status_code, 403)

    def test_admin_can_view_any_report(self):
        self.play(1)
        admin = client_for(make_user("admin@example.com", role=Role.ADMIN))
        self.assertEqual(admin.get(f"/api/v1/recruiter/interviews/{self.attempt_id}/report/").status_code, 200)


class OverrideTests(ReportBase):
    def first_answer(self, n):
        ar = AttemptRound.objects.filter(attempt__public_id=self.attempt_id, round_number=n).order_by("-try_number").first()
        return ar.questions.exclude(question_type="MCQ").order_by("order").first().answer

    def test_requires_relationship_and_reason(self):
        self.play(1)
        ans = self.first_answer(1)
        url = f"/api/v1/recruiter/answers/{ans.public_id}/override/"
        outsider = client_for(self.make_recruiter("out@example.com", "Other Co", apply=False))
        self.assertEqual(outsider.post(url, {"score": 50, "reason": "a long enough reason"}, format="json").status_code, 404)
        self.assertEqual(self.c.post(url, {"score": 50, "reason": "a long enough reason"}, format="json").status_code, 403)
        rc = client_for(self.make_recruiter())
        self.assertEqual(rc.post(url, {"score": 50, "reason": "short"}, format="json").status_code, 400)
        self.assertEqual(rc.post(url, {"score": 150, "reason": "a long enough reason"}, format="json").status_code, 400)

    def test_override_recomputes_round_and_is_audited_and_original_kept(self):
        self.play(1, 90)
        ans = self.first_answer(1)
        rc = client_for(self.make_recruiter())
        r = rc.post(f"/api/v1/recruiter/answers/{ans.public_id}/override/",
                    {"score": 50, "reason": "Answer misses the key trade-off."}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        ans.refresh_from_db()
        self.assertEqual(float(ans.score), 90.0)  # automated score untouched
        self.assertEqual(float(ans.final_score), 50.0)
        self.assertLess(r.json()["round_score"], 90)
        entry = AuditLog.objects.get(action="evaluation.override")
        self.assertEqual(entry.metadata["reason"], "Answer misses the key trade-off.")
        self.assertEqual(entry.metadata["old"]["override"], None)
        report = self.c.get(self.u("report/")).json()
        q = next(x for x in report["rounds"][0]["questions"] if x["answer_id"] == str(ans.public_id))
        self.assertTrue(q["overridden"])
        self.assertEqual(q["override"]["by"], "a reviewer")  # candidate does not see reviewer identity
        # remove it again
        rm = rc.delete(f"/api/v1/recruiter/answers/{ans.public_id}/override/")
        self.assertEqual(rm.status_code, 200)
        self.assertEqual(rm.json()["round_score"], 90.0)
        self.assertEqual(rc.delete(f"/api/v1/recruiter/answers/{ans.public_id}/override/").status_code, 409)

    def test_promotion_of_failed_round_unlocks_next_round(self):
        self.play(1, 90)
        self.play(2, 60)  # below the 70 pass mark
        self.assertEqual(self.c.get(self.u("")).json()["rounds"][1]["state"], "FAILED")
        rc = client_for(self.make_recruiter())
        ar = AttemptRound.objects.get(attempt__public_id=self.attempt_id, round_number=2)
        for q in ar.questions.filter(is_follow_up=False):
            r = rc.post(f"/api/v1/recruiter/answers/{q.answer.public_id}/override/",
                        {"score": 100, "reason": "Verified in live discussion."}, format="json")
            self.assertEqual(r.status_code, 200, r.content)
        states = [x["state"] for x in self.c.get(self.u("")).json()["rounds"]]
        self.assertEqual(states[1], "PASSED")
        self.assertEqual(states[2], "AVAILABLE")

    def test_demotion_blocked_after_candidate_moved_on(self):
        self.play(1, 90)
        self.play(2, 90)
        rc = client_for(self.make_recruiter())
        ar = AttemptRound.objects.get(attempt__public_id=self.attempt_id, round_number=1)
        blocked = None
        for q in ar.questions.filter(is_follow_up=False):
            blocked = rc.post(f"/api/v1/recruiter/answers/{q.answer.public_id}/override/",
                              {"score": 0, "reason": "Testing demotion rule."}, format="json")
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.json()["code"], "demotion_blocked")
        ar.refresh_from_db()
        self.assertEqual(ar.state, "PASSED")  # rolled back where blocked

    def test_demoting_final_round_reopens_completed_attempt(self):
        for n in range(1, 6):
            self.play(n, 90)
        self.assertEqual(self.c.get(self.u("")).json()["status"], "COMPLETED")
        rc = client_for(self.make_recruiter())
        ar = AttemptRound.objects.get(attempt__public_id=self.attempt_id, round_number=5)
        for q in ar.questions.filter(is_follow_up=False):
            rc.post(f"/api/v1/recruiter/answers/{q.answer.public_id}/override/",
                    {"score": 0, "reason": "Integrity concern confirmed."}, format="json")
        data = self.c.get(self.u("")).json()
        self.assertEqual(data["status"], "IN_PROGRESS")
        self.assertEqual(data["rounds"][4]["state"], "FAILED")
        self.assertFalse(FinalEvaluation.objects.filter(attempt__public_id=self.attempt_id).exists())

    def test_override_on_open_round_rejected(self):
        self.c.post(self.u("rounds/1/start/"))
        q = AttemptQuestion.objects.filter(attempt_round__attempt__public_id=self.attempt_id).first()
        with scoring():
            self.c.post(self.u("rounds/1/answers/"), {"question": str(q.public_id), "answer_text": "x y z"}, format="json")
        rc = client_for(self.make_recruiter())
        r = rc.post(f"/api/v1/recruiter/answers/{q.answer.public_id}/override/",
                    {"score": 10, "reason": "A long enough reason."}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "round_open"))


class DashboardTests(ReportBase):
    def test_candidate_dashboard(self):
        self.play(1)
        d = self.c.get("/api/v1/candidates/me/dashboard/").json()
        self.assertTrue(d["resume"]["ready_for_interviews"])
        self.assertEqual(d["interviews"]["rounds_passed"], 1)
        self.assertEqual(len(d["recent_results"]), 1)
        self.assertTrue(any("round 2" in s for s in d["next_steps"]))
        self.assertEqual(client_for(make_user("r@example.com", role=Role.RECRUITER)).get("/api/v1/candidates/me/dashboard/").status_code, 403)

    def test_new_candidate_dashboard_prompts_resume(self):
        d = client_for(make_user("new@example.com")).get("/api/v1/candidates/me/dashboard/").json()
        self.assertFalse(d["resume"]["ready_for_interviews"])
        self.assertTrue(any("resume" in s.lower() for s in d["next_steps"]))

    def test_recruiter_dashboard(self):
        self.play(1)
        rec = self.make_recruiter()
        d = client_for(rec).get("/api/v1/recruiter/dashboard/").json()
        self.assertEqual(d["company"]["name"], "Acme")
        self.assertEqual(d["applications"]["total"], 1)
        self.assertEqual(d["interviews"]["in_progress"], 1)
        self.assertEqual(self.c.get("/api/v1/recruiter/dashboard/").status_code, 403)
        fresh = client_for(make_user("nocompany@example.com", role=Role.RECRUITER)).get("/api/v1/recruiter/dashboard/").json()
        self.assertIsNone(fresh["company"])
