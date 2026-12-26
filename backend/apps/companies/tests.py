from apps.accounts.models import Role
from apps.common.testing import BaseAPITestCase, client_for, make_user


class RecruiterProfileTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = make_user("r@example.com", role=Role.RECRUITER)
        self.client = client_for(self.user)

    def test_profile_get_and_update_including_names(self):
        r = self.client.patch("/api/v1/recruiter/profile/", {"job_title": "Talent Lead", "first_name": "Rita"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["job_title"], "Talent Lead")
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Rita")

    def test_company_lifecycle(self):
        self.assertEqual(self.client.get("/api/v1/recruiter/company/").status_code, 404)
        r = self.client.post("/api/v1/recruiter/company/", {"name": "Acme", "industry": "Software"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.client.post("/api/v1/recruiter/company/", {"name": "Second"}, format="json").status_code, 409)
        self.assertEqual(self.client.patch("/api/v1/recruiter/company/", {"location": "Hyderabad"}, format="json").json()["location"], "Hyderabad")
        self.assertEqual(self.client.get("/api/v1/recruiter/profile/").json()["company"]["name"], "Acme")

    def test_candidate_cannot_use_recruiter_endpoints(self):
        candidate = client_for(make_user("c@example.com"))
        self.assertEqual(candidate.get("/api/v1/recruiter/profile/").status_code, 403)
        self.assertEqual(candidate.post("/api/v1/recruiter/company/", {"name": "X"}, format="json").status_code, 403)
