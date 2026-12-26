from apps.accounts.models import Role
from apps.common.testing import BaseAPITestCase, client_for, make_user

from apps.jobs.tests import recruiter_with_company


class ApplicationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.recruiter = recruiter_with_company("r@example.com", "Acme")
        self.rc = client_for(self.recruiter)
        self.job = self.rc.post("/api/v1/jobs/", {"title": "Dev", "description": "A real job description here.",
                                                   "status": "OPEN"}, format="json").json()["id"]
        self.cand_user = make_user("c@example.com", first_name="Cara")
        self.cc = client_for(self.cand_user)

    def apply(self, client=None, job=None):
        return (client or self.cc).post("/api/v1/applications/", {"job": job or self.job, "cover_note": "Hire me"},
                                        format="json")

    def test_apply_and_duplicate(self):
        r = self.apply()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["status"], "APPLIED")
        self.assertNotIn("recruiter_notes", r.json())
        self.assertEqual(self.apply().status_code, 409)

    def test_cannot_apply_to_draft_or_closed_job(self):
        draft = self.rc.post("/api/v1/jobs/", {"title": "D", "status": "DRAFT"}, format="json").json()["id"]
        self.assertEqual(self.apply(job=draft).status_code, 400)
        self.rc.patch(f"/api/v1/jobs/{self.job}/", {"status": "CLOSED"}, format="json")
        self.assertEqual(self.apply().status_code, 400)

    def test_recruiter_cannot_apply(self):
        self.assertEqual(self.apply(client=self.rc).status_code, 403)

    def test_candidate_sees_only_own_applications(self):
        self.apply()
        other = client_for(make_user("o@example.com"))
        self.assertEqual(other.get("/api/v1/applications/").json()["count"], 0)
        self.assertEqual(self.cc.get("/api/v1/applications/").json()["count"], 1)

    def test_recruiter_sees_candidate_summary_and_can_shortlist_and_reject(self):
        app_id = self.apply().json()["id"]
        listing = self.rc.get("/api/v1/applications/").json()["results"]
        self.assertEqual(listing[0]["candidate"]["email"], "c@example.com")
        r = self.rc.post(f"/api/v1/applications/{app_id}/shortlist/")
        self.assertEqual(r.json()["status"], "SHORTLISTED")
        r = self.rc.patch(f"/api/v1/applications/{app_id}/", {"status": "REJECTED", "recruiter_notes": "Not a fit"}, format="json")
        self.assertEqual(r.json()["status"], "REJECTED")
        self.assertEqual(r.json()["recruiter_notes"], "Not a fit")
        # internal notes stay hidden from the candidate
        mine = self.cc.get(f"/api/v1/applications/{app_id}/").json()
        self.assertNotIn("recruiter_notes", mine)
        self.assertEqual(mine["status"], "REJECTED")

    def test_candidate_cannot_change_status_or_notes(self):
        app_id = self.apply().json()["id"]
        r = self.cc.patch(f"/api/v1/applications/{app_id}/", {"status": "SHORTLISTED"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.cc.post(f"/api/v1/applications/{app_id}/shortlist/").status_code, 403)

    def test_other_company_cannot_touch_application(self):
        app_id = self.apply().json()["id"]
        other = client_for(recruiter_with_company("o@example.com", "Other"))
        self.assertEqual(other.get("/api/v1/applications/").json()["count"], 0)
        self.assertEqual(other.post(f"/api/v1/applications/{app_id}/shortlist/").status_code, 404)

    def test_withdraw(self):
        app_id = self.apply().json()["id"]
        self.assertEqual(self.cc.post(f"/api/v1/applications/{app_id}/withdraw/").json()["status"], "WITHDRAWN")
        self.assertEqual(self.rc.post(f"/api/v1/applications/{app_id}/shortlist/").status_code, 400)


class RecruiterCandidateSearchTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.recruiter = recruiter_with_company("r@example.com", "Acme")
        self.rc = client_for(self.recruiter)
        self.job = self.rc.post("/api/v1/jobs/", {"title": "Dev", "description": "A real job description here.",
                                                   "status": "OPEN"}, format="json").json()["id"]
        self.applicant = make_user("applicant@example.com")
        self.hidden = make_user("hidden@example.com")
        self.open = make_user("open@example.com")
        client_for(self.applicant).post("/api/v1/applications/", {"job": self.job}, format="json")
        client_for(self.open).patch("/api/v1/candidates/profile/", {"is_discoverable": True, "skills": ["Python"]}, format="json")

    def test_search_shows_only_applicants_and_opted_in_candidates(self):
        emails = {c["email"] for c in self.rc.get("/api/v1/recruiter/candidates/").json()["results"]}
        self.assertEqual(emails, {"applicant@example.com", "open@example.com"})

    def test_skill_filter(self):
        emails = [c["email"] for c in self.rc.get("/api/v1/recruiter/candidates/?skill=python").json()["results"]]
        self.assertEqual(emails, ["open@example.com"])

    def test_detail_blocked_for_unrelated_candidate(self):
        self.assertEqual(self.rc.get(f"/api/v1/recruiter/candidates/{self.hidden.public_id}/").status_code, 404)

    def test_detail_flags_resume_access_only_for_applicants(self):
        applicant = self.rc.get(f"/api/v1/recruiter/candidates/{self.applicant.public_id}/").json()
        discoverable = self.rc.get(f"/api/v1/recruiter/candidates/{self.open.public_id}/").json()
        self.assertTrue(applicant["can_view_resume"])
        self.assertFalse(discoverable["can_view_resume"])

    def test_candidates_cannot_search(self):
        self.assertEqual(client_for(self.hidden).get("/api/v1/recruiter/candidates/").status_code, 403)
