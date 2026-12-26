from datetime import timedelta
from unittest import mock

from django.core.files.base import ContentFile
from django.utils import timezone

from apps.accounts.models import Role
from apps.ai_interviewer.services import ensure_default_config
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.evaluations.models import FinalEvaluation
from apps.job_roles.models import JobRole
from apps.job_roles.seeding import seed_job_roles
from apps.question_bank.seeding import seed_question_bank
from apps.resumes.models import Resume

from . import services
from .models import AttemptQuestion, AttemptRound, InterviewAttempt

RESUME = ("Asha Rao. Python and Django developer. Built a hotel booking REST API with PostgreSQL and Redis caching "
          "and JWT authentication. B.Tech in Computer Science from TKR Engineering College. Skills: Python, Django, "
          "SQL, Git, REST APIs, Docker. Internship project: expense tracker with weather integration.")
GOOD = {"dimension_scores": {"technical_correctness": 90, "problem_solving": 90, "communication_clarity": 90,
                             "relevance": 90, "practical_understanding": 90, "answer_completeness": 90},
        "correctness": "CORRECT", "explanation": "ok", "evaluator": "test", "strengths": [], "weaknesses": [],
        "missing_concepts": [], "relevant_points": [], "learning_recommendations": [], "follow_up": None,
        "fallback": False}
BAD = {**GOOD, "dimension_scores": {k: 10 for k in GOOD["dimension_scores"]}}


def scoring(value=90.0, evaluation=None):
    return mock.patch("apps.evaluations.services.evaluate_text",
                      return_value=(value, evaluation or (GOOD if value >= 50 else BAD)))


def give_resume(user):
    r = Resume(candidate=user, original_name="r.pdf", content_type="application/pdf", size_bytes=10, sha256="a" * 64,
               extracted_text=RESUME, status="PROCESSED", is_primary=True)
    r.file.save("r.pdf", ContentFile(b"%PDF-1.4"), save=False)
    r.save()
    return r


class InterviewFlowTests(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        seed_question_bank()
        services.ensure_default_template()
        ensure_default_config()
        cls.role = JobRole.objects.get(name="Python Developer") if JobRole.objects.filter(name="Python Developer").exists() \
            else JobRole.objects.filter(category__code="IT").first()
        cls.hr_role = JobRole.objects.filter(category__code="NON_IT").first()

    def setUp(self):
        super().setUp()
        self.user = make_user("cand@example.com")
        give_resume(self.user)
        self.c = client_for(self.user)

    # helpers
    def start(self, role=None, client=None):
        return (client or self.c).post("/api/v1/interviews/", {"role": str((role or self.role).public_id)}, format="json")

    def url(self, attempt_id, tail=""):
        return f"/api/v1/interviews/{attempt_id}/{tail}"

    def play_round(self, attempt_id, number, value=90.0, retry=False):
        r = self.c.post(self.url(attempt_id, f"rounds/{number}/{'retry' if retry else 'start'}/"))
        self.assertIn(r.status_code, (200, 201), r.content)
        data = r.json()
        with scoring(value):
            for _ in range(60):
                q = data.get("current_question")
                if not q:
                    break
                if q["question_type"] == "MCQ":
                    correct = AttemptQuestion.objects.get(public_id=q["id"]).correct_option
                    body = {"question": q["id"], "selected_option": correct}
                else:
                    body = {"question": q["id"], "answer_text": "A reasonable and detailed answer for this question."}
                r = self.c.post(self.url(attempt_id, f"rounds/{number}/answers/"), body, format="json")
                self.assertEqual(r.status_code, 200, r.content)
                data = r.json()
        return data

    # ---- start rules
    def test_resume_is_required(self):
        user = make_user("noresume@example.com")
        r = self.start(client=client_for(user))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "resume_required")

    def test_start_returns_round_states_and_prevents_duplicates(self):
        r = self.start()
        self.assertEqual(r.status_code, 201)
        states = [x["state"] for x in r.json()["rounds"]]
        self.assertEqual(states, ["AVAILABLE", "LOCKED", "LOCKED", "LOCKED", "LOCKED"])
        again = self.start()
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["id"], r.json()["id"])
        self.assertEqual(InterviewAttempt.objects.filter(candidate=self.user).count(), 1)

    def test_recruiter_cannot_start_and_others_get_404(self):
        recruiter = make_user("rec@example.com", role=Role.RECRUITER)
        self.assertEqual(self.start(client=client_for(recruiter)).status_code, 403)
        attempt_id = self.start().json()["id"]
        other = client_for(make_user("other@example.com"))
        self.assertEqual(other.get(self.url(attempt_id)).status_code, 404)
        self.assertEqual(other.post(self.url(attempt_id, "rounds/1/start/")).status_code, 404)

    # ---- progression
    def test_locked_round_cannot_be_started(self):
        attempt_id = self.start().json()["id"]
        r = self.c.post(self.url(attempt_id, "rounds/2/start/"))
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["code"], "round_locked")
        self.assertEqual(self.c.post(self.url(attempt_id, "rounds/9/start/")).status_code, 404)

    def test_round_question_counts_follow_template(self):
        attempt_id = self.start().json()["id"]
        data = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()
        self.assertEqual(data["total_questions"], 6)
        self.assertIsNotNone(data["current_question"])
        self.assertEqual(data["messages"][0]["kind"], "INTRO")

    def test_question_payload_hides_answers(self):
        attempt_id = self.start().json()["id"]
        self.play_round(attempt_id, 1)
        data = self.c.post(self.url(attempt_id, "rounds/2/start/")).json()
        text = str(data["current_question"])
        for hidden in ("correct_option", "keywords", "reference_answer", "test_cases"):
            self.assertNotIn(hidden, text)

    def test_one_question_at_a_time(self):
        attempt_id = self.start().json()["id"]
        data = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()
        later = AttemptQuestion.objects.filter(attempt_round__attempt__public_id=attempt_id).order_by("order")[1]
        with scoring():
            r = self.c.post(self.url(attempt_id, "rounds/1/answers/"),
                            {"question": str(later.public_id), "answer_text": "jumping ahead"}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["code"], "not_current_question")
        q = data["current_question"]
        with scoring():
            ok = self.c.post(self.url(attempt_id, "rounds/1/answers/"), {"question": q["id"], "answer_text": "An answer."},
                             format="json")
            dup = self.c.post(self.url(attempt_id, "rounds/1/answers/"), {"question": q["id"], "answer_text": "Again."},
                              format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(dup.status_code, 409)

    def test_empty_answer_rejected_but_skip_allowed(self):
        attempt_id = self.start().json()["id"]
        q = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()["current_question"]
        r = self.c.post(self.url(attempt_id, "rounds/1/answers/"), {"question": q["id"], "answer_text": " "}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.c.post(self.url(attempt_id, "rounds/1/answers/"), {"question": q["id"], "skipped": True}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["answered"], 1)

    def test_pass_unlocks_next_and_passed_round_stays_passed(self):
        attempt_id = self.start().json()["id"]
        result = self.play_round(attempt_id, 1, 90)
        self.assertEqual(result["state"], "PASSED")
        self.assertEqual(result["result"]["passed"], True)
        detail = self.c.get(self.url(attempt_id)).json()
        self.assertEqual([x["state"] for x in detail["rounds"]][:2], ["PASSED", "AVAILABLE"])
        again = self.c.post(self.url(attempt_id, "rounds/1/start/"))
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.json()["code"], "round_passed")

    def test_fail_requires_retry_and_gets_fresh_questions(self):
        attempt_id = self.start().json()["id"]
        self.play_round(attempt_id, 1, 90)
        first = self.play_round(attempt_id, 2, 10)
        self.assertEqual(first["state"], "FAILED")
        detail = self.c.get(self.url(attempt_id)).json()
        self.assertEqual(detail["rounds"][2]["state"], "LOCKED")  # round 3 stays locked
        self.assertEqual(detail["rounds"][1]["state"], "FAILED")
        r = self.c.post(self.url(attempt_id, "rounds/2/start/"))
        self.assertEqual((r.status_code, r.json()["code"]), (409, "retry_required"))
        second = self.play_round(attempt_id, 2, 10, retry=True)
        self.assertEqual(second["try_number"], 2)
        tries = AttemptRound.objects.filter(attempt__public_id=attempt_id, round_number=2).order_by("try_number")
        t1 = set(tries[0].questions.values_list("text_hash", flat=True))
        t2 = set(tries[1].questions.values_list("text_hash", flat=True))
        self.assertFalse(t1 & t2, "a retry must not repeat recent questions")
        self.assertEqual(tries.count(), 2)  # both tries are kept

    def test_retry_only_for_failed_round(self):
        attempt_id = self.start().json()["id"]
        r = self.c.post(self.url(attempt_id, "rounds/1/retry/"))
        self.assertEqual((r.status_code, r.json()["code"]), (409, "not_failed"))

    def test_start_open_round_is_idempotent(self):
        attempt_id = self.start().json()["id"]
        a = self.c.post(self.url(attempt_id, "rounds/1/start/"))
        b = self.c.post(self.url(attempt_id, "rounds/1/start/"))
        self.assertEqual((a.status_code, b.status_code), (201, 200))
        self.assertEqual(a.json()["id"], b.json()["id"])
        self.assertEqual(AttemptRound.objects.filter(attempt__public_id=attempt_id).count(), 1)

    def test_question_snapshot_survives_bank_edits(self):
        attempt_id = self.start().json()["id"]
        self.play_round(attempt_id, 1)
        self.c.post(self.url(attempt_id, "rounds/2/start/"))
        aq = AttemptQuestion.objects.filter(attempt_round__attempt__public_id=attempt_id,
                                            attempt_round__round_number=2).first()
        original = aq.text
        aq.bank_question.text = "Completely different wording now?"
        aq.bank_question.save()
        aq.refresh_from_db()
        self.assertEqual(aq.text, original)

    def test_full_run_completes_attempt_and_builds_final_evaluation(self):
        attempt_id = self.start().json()["id"]
        for n in range(1, 6):
            self.assertEqual(self.play_round(attempt_id, n, 85)["state"], "PASSED", n)
        detail = self.c.get(self.url(attempt_id)).json()
        self.assertEqual(detail["status"], "COMPLETED")
        final = FinalEvaluation.objects.get(attempt__public_id=attempt_id)
        self.assertEqual(len(final.round_scores), 5)
        self.assertGreater(float(final.overall_score), 70)
        # no code was ever asked for while the executor is disabled
        self.assertFalse(AttemptQuestion.objects.filter(attempt_round__attempt__public_id=attempt_id,
                                                        question_type="CODING").exists())
        closed = self.c.post(self.url(attempt_id, "rounds/1/start/"))
        self.assertEqual(closed.status_code, 409)

    def test_non_it_role_full_run(self):
        attempt_id = self.start(self.hr_role).json()["id"]
        for n in range(1, 6):
            self.assertEqual(self.play_round(attempt_id, n, 85)["state"], "PASSED", n)

    # ---- grading
    def test_mcq_is_auto_graded_on_the_server(self):
        attempt_id = self.start().json()["id"]
        self.play_round(attempt_id, 1)
        self.play_round(attempt_id, 2)
        data = self.c.post(self.url(attempt_id, "rounds/3/start/")).json()
        ar = AttemptRound.objects.get(attempt__public_id=attempt_id, round_number=3)
        mcq = ar.questions.filter(question_type="MCQ").order_by("order").first()
        self.assertIsNotNone(mcq)
        for q in ar.questions.order_by("order"):
            cur = self.c.get(self.url(attempt_id, "rounds/3/")).json()["current_question"]
            self.assertEqual(cur["id"], str(q.public_id))
            body = ({"question": cur["id"], "selected_option": q.correct_option} if q.question_type == "MCQ"
                    else {"question": cur["id"], "answer_text": "x"})
            with scoring(0.0, BAD):
                self.c.post(self.url(attempt_id, "rounds/3/answers/"), body, format="json")
            if q == mcq:
                break
        self.assertEqual(float(mcq.answer.score), 100.0)
        self.assertEqual(mcq.answer.evaluation["correctness"], "CORRECT")

    def test_invalid_mcq_option_rejected(self):
        attempt_id = self.start().json()["id"]
        self.play_round(attempt_id, 1)
        self.play_round(attempt_id, 2)
        self.c.post(self.url(attempt_id, "rounds/3/start/"))
        ar = AttemptRound.objects.get(attempt__public_id=attempt_id, round_number=3)
        mcq = ar.questions.filter(question_type="MCQ").first()
        # advance until the MCQ is current
        for q in ar.questions.order_by("order"):
            if q == mcq:
                break
            with scoring(50.0):
                self.c.post(self.url(attempt_id, "rounds/3/answers/"),
                            {"question": str(q.public_id), "answer_text": "x", "selected_option": "a"}, format="json")
        r = self.c.post(self.url(attempt_id, "rounds/3/answers/"), {"question": str(mcq.public_id),
                                                                    "selected_option": "z"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_follow_up_is_inserted_right_after_and_scored_with_parent(self):
        attempt_id = self.start().json()["id"]
        q = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()["current_question"]
        ev = {**GOOD, "follow_up": "Can you explain how you would handle that at larger scale?"}
        with scoring(90.0, ev):
            data = self.c.post(self.url(attempt_id, "rounds/1/answers/"),
                               {"question": q["id"], "answer_text": "first answer"}, format="json").json()
        self.assertTrue(data["current_question"]["is_follow_up"])
        self.assertEqual(data["current_question"]["order"], 2)
        self.assertEqual(data["total_questions"], 7)
        ar = AttemptRound.objects.get(attempt__public_id=attempt_id, round_number=1)
        self.assertEqual(ar.question_count, 6)
        self.assertEqual(list(ar.questions.order_by("order").values_list("order", flat=True)), list(range(1, 8)))

    def test_timeout_is_recorded_server_side(self):
        attempt_id = self.start().json()["id"]
        q = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()["current_question"]
        AttemptQuestion.objects.filter(public_id=q["id"]).update(presented_at=timezone.now() - timedelta(hours=1))
        data = self.c.get(self.url(attempt_id, "rounds/1/")).json()
        self.assertEqual(data["answered"], 1)
        self.assertNotEqual(data["current_question"]["id"], q["id"])
        answer = AttemptQuestion.objects.get(public_id=q["id"]).answer
        self.assertTrue(answer.timed_out)
        self.assertEqual(float(answer.score), 0.0)

    def test_finish_early_fails_round_and_end_abandons_attempt(self):
        attempt_id = self.start().json()["id"]
        self.c.post(self.url(attempt_id, "rounds/1/start/"))
        r = self.c.post(self.url(attempt_id, "rounds/1/finish/"))
        self.assertEqual(r.json()["state"], "FAILED")
        self.assertTrue(r.json()["ended_early"])
        end = self.c.post(self.url(attempt_id, "end/"))
        self.assertEqual(end.json()["status"], "ABANDONED")
        self.assertEqual(self.c.post(self.url(attempt_id, "rounds/1/retry/")).status_code, 409)
        self.assertEqual(self.start().status_code, 201)  # a fresh attempt can be started afterwards

    def test_provider_failure_falls_back_visibly(self):
        from services.ai import AIProviderError
        attempt_id = self.start().json()["id"]
        q = self.c.post(self.url(attempt_id, "rounds/1/start/")).json()["current_question"]

        class Broken:
            def evaluate_answer(self, **kw):
                raise AIProviderError("down")

            def summarize_round(self, **kw):
                raise AIProviderError("down")

        with mock.patch("apps.evaluations.services.get_ai_service", return_value=Broken()):
            r = self.c.post(self.url(attempt_id, "rounds/1/answers/"),
                            {"question": q["id"], "answer_text": "I used Django and PostgreSQL for the booking API."},
                            format="json")
        self.assertEqual(r.status_code, 200)
        answer = AttemptQuestion.objects.get(public_id=q["id"]).answer
        self.assertTrue(answer.evaluation["fallback"])
        self.assertIn("not AI", answer.evaluator)

    def test_seed_is_idempotent_and_template_valid(self):
        before = seed_question_bank()
        self.assertEqual(before["questions_created"], 0)
        template = services.resolve_template(self.role)
        self.assertEqual(template.rounds.count(), 5)


class ResumeRetryExhaustionTests(BaseAPITestCase):
    """Repeated retries of the resume round must keep working even when fresh wording runs out."""

    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        seed_question_bank()
        services.ensure_default_template()
        ensure_default_config()
        cls.role = JobRole.objects.filter(category__code="IT").first()

    def test_many_failed_tries_still_start(self):
        user = make_user("loop@example.com")
        give_resume(user)
        c = client_for(user)
        attempt_id = c.post("/api/v1/interviews/", {"role": str(self.role.public_id)}, format="json").json()["id"]
        for i in range(8):
            tail = "start" if i == 0 else "retry"
            r = c.post(f"/api/v1/interviews/{attempt_id}/rounds/1/{tail}/")
            self.assertEqual(r.status_code, 201, (i, r.content))
            self.assertEqual(r.json()["total_questions"], 6)
            self.assertEqual(c.post(f"/api/v1/interviews/{attempt_id}/rounds/1/finish/").json()["state"], "FAILED")
