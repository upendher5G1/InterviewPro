from apps.accounts.models import Role
from apps.common.models import AuditLog
from apps.common.testing import BaseAPITestCase, client_for, make_user

from .models import CandidateProfile, Education


class CandidateProfileTests(BaseAPITestCase):
    def test_profile_created_automatically_for_candidates_only(self):
        c = make_user("c@example.com")
        r = make_user("r@example.com", role=Role.RECRUITER)
        a = make_user("a@example.com", role=Role.ADMIN)
        self.assertTrue(CandidateProfile.objects.filter(user=c).exists())
        self.assertFalse(CandidateProfile.objects.filter(user=r).exists())
        self.assertFalse(CandidateProfile.objects.filter(user=a).exists())
        self.assertTrue(r.recruiter_profile)

    def test_candidate_can_read_and_update_profile(self):
        user = make_user("c@example.com")
        client = client_for(user)
        r = client.patch("/api/v1/candidates/profile/", {
            "headline": "Backend dev", "summary": "I build APIs with Django and care about quality.",
            "phone": "+91 99999 99999", "years_experience": "2.5",
            "skills": ["Python", " django ", "python", "SQL"],
        }, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        body = r.json()
        self.assertEqual(body["skills"], ["Python", "django", "SQL"])  # trimmed and de-duplicated
        self.assertEqual(body["experience_level"], "JUNIOR")
        self.assertGreater(body["completeness"]["percent"], 0)
        self.assertIn("Resume uploaded", body["completeness"]["missing"])

    def test_profile_validation(self):
        client = client_for(make_user("c@example.com"))
        self.assertEqual(client.patch("/api/v1/candidates/profile/", {"years_experience": "99"}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/v1/candidates/profile/", {"skills": ["x" * 41]}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/v1/candidates/profile/", {"skills": "python"}, format="json").status_code, 400)

    def test_recruiter_and_anonymous_cannot_use_candidate_endpoints(self):
        recruiter = client_for(make_user("r@example.com", role=Role.RECRUITER))
        self.assertEqual(recruiter.get("/api/v1/candidates/profile/").status_code, 403)
        self.assertEqual(recruiter.get("/api/v1/candidates/education/").status_code, 403)
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/v1/candidates/profile/").status_code, 401)

    def test_education_crud_and_isolation_between_candidates(self):
        a, b = make_user("a@example.com"), make_user("b@example.com")
        ca, cb = client_for(a), client_for(b)
        r = ca.post("/api/v1/candidates/education/", {"institution": "TKR", "degree": "B.Tech",
                                                       "start_year": 2022, "end_year": 2026}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        edu_id = r.json()["id"]
        self.assertEqual(len(ca.get("/api/v1/candidates/education/").json()), 1)
        # Another candidate can neither see, change nor delete it (404, not 403: no existence leak).
        self.assertEqual(cb.get("/api/v1/candidates/education/").json(), [])
        self.assertEqual(cb.patch(f"/api/v1/candidates/education/{edu_id}/", {"degree": "x"}, format="json").status_code, 404)
        self.assertEqual(cb.delete(f"/api/v1/candidates/education/{edu_id}/").status_code, 404)
        self.assertTrue(Education.objects.filter(public_id=edu_id).exists())
        self.assertEqual(ca.delete(f"/api/v1/candidates/education/{edu_id}/").status_code, 204)

    def test_education_year_validation(self):
        client = client_for(make_user("a@example.com"))
        r = client.post("/api/v1/candidates/education/", {"institution": "X", "degree": "Y", "start_year": 2024,
                                                           "end_year": 2020}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_experience_validation(self):
        client = client_for(make_user("a@example.com"))
        bad = client.post("/api/v1/candidates/experience/", {
            "company_name": "A", "title": "Dev", "start_date": "2024-01-01", "is_current": True,
            "end_date": "2024-06-01"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = client.post("/api/v1/candidates/experience/", {
            "company_name": "A", "title": "Dev", "start_date": "2024-01-01", "is_current": True}, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)


class AuditHookTests(BaseAPITestCase):
    def test_registration_and_login_are_audited(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.post("/api/v1/auth/register/", {"email": "n@example.com", "password": "Str0ng!Passw0rd#1",
                                                "first_name": "N", "last_name": "N", "role": "CANDIDATE"}, format="json")
        client.post("/api/v1/auth/login/", {"email": "n@example.com", "password": "Str0ng!Passw0rd#1"}, format="json")
        actions = set(AuditLog.objects.values_list("action", flat=True))
        self.assertTrue({"auth.register", "auth.login"} <= actions)
