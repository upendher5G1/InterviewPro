from apps.accounts.models import Role
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.job_roles.models import JobRole
from apps.job_roles.seeding import seed_job_roles

from .models import Job


def recruiter_with_company(email, company_name):
    user = make_user(email, role=Role.RECRUITER)
    client_for(user).post("/api/v1/recruiter/company/", {"name": company_name}, format="json")
    return user


class JobRoleTests(BaseAPITestCase):
    def test_seed_is_idempotent_and_complete(self):
        first = seed_job_roles()
        second = seed_job_roles()
        self.assertEqual(first["roles_created"], 18)
        self.assertEqual(second["roles_created"], 0)
        self.assertEqual(JobRole.objects.filter(category__code="IT").count(), 10)
        self.assertEqual(JobRole.objects.filter(category__code="NON_IT").count(), 8)
        self.assertTrue(JobRole.objects.get(name="Python Developer").skills.exists())

    def test_list_returns_only_active_roles_with_skills(self):
        seed_job_roles()
        JobRole.objects.filter(name="Accountant").update(is_active=False)
        client = client_for(make_user("c@example.com"))
        data = client.get("/api/v1/job-roles/").json()
        names = [r["name"] for r in data]
        self.assertEqual(len(names), 17)
        self.assertNotIn("Accountant", names)
        self.assertTrue(all(r["skills"] for r in data))
        self.assertEqual(len(client.get("/api/v1/job-roles/?category__code=NON_IT").json()), 7)

    def test_roles_require_login_and_are_read_only(self):
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/v1/job-roles/").status_code, 401)
        client = client_for(make_user("c@example.com"))
        self.assertEqual(client.post("/api/v1/job-roles/", {"name": "x"}, format="json").status_code, 405)


class JobTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        seed_job_roles()
        self.recruiter = recruiter_with_company("r@example.com", "Acme")
        self.rc = client_for(self.recruiter)
        self.candidate = client_for(make_user("c@example.com"))
        self.role = JobRole.objects.get(name="Django Developer")

    def post_job(self, client=None, **kw):
        body = {"title": "Backend Engineer", "description": "Build and maintain our Django services.",
                "location": "Hyderabad", "role": str(self.role.public_id), "status": "OPEN", **kw}
        return (client or self.rc).post("/api/v1/jobs/", body, format="json")

    def test_recruiter_without_company_cannot_post(self):
        lone = client_for(make_user("lone@example.com", role=Role.RECRUITER))
        r = self.post_job(lone)
        self.assertEqual(r.status_code, 400)

    def test_create_copies_core_role_skills_by_default(self):
        r = self.post_job()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("Django", r.json()["skills"])
        self.assertEqual(r.json()["company"]["name"], "Acme")

    def test_explicit_skills_override_defaults(self):
        r = self.post_job(skills=["Python", " python ", "Docker"])
        self.assertEqual(sorted(r.json()["skills"]), ["Docker", "Python"])

    def test_cannot_publish_without_description(self):
        r = self.rc.post("/api/v1/jobs/", {"title": "X", "description": "short", "status": "OPEN"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_candidates_see_only_open_jobs_and_cannot_write(self):
        self.post_job()
        self.post_job(title="Hidden draft", status="DRAFT")
        titles = [j["title"] for j in self.candidate.get("/api/v1/jobs/").json()["results"]]
        self.assertEqual(titles, ["Backend Engineer"])
        self.assertEqual(self.post_job(self.candidate).status_code, 403)
        job_id = self.rc.get("/api/v1/jobs/").json()["results"][0]["id"]
        self.assertEqual(self.candidate.patch(f"/api/v1/jobs/{job_id}/", {"title": "x"}, format="json").status_code, 403)

    def test_search_and_filters(self):
        self.post_job(title="Django Engineer")
        self.post_job(title="React Engineer", location="Pune", skills=["React"])
        self.assertEqual(self.candidate.get("/api/v1/jobs/?q=react").json()["count"], 1)
        self.assertEqual(self.candidate.get("/api/v1/jobs/?location=pune").json()["count"], 1)

    def test_other_company_recruiter_cannot_see_or_edit(self):
        job_id = self.post_job().json()["id"]
        other = client_for(recruiter_with_company("o@example.com", "Other Corp"))
        self.assertEqual(other.get("/api/v1/jobs/").json()["count"], 0)
        self.assertEqual(other.patch(f"/api/v1/jobs/{job_id}/", {"title": "hijack"}, format="json").status_code, 404)
        self.assertEqual(other.delete(f"/api/v1/jobs/{job_id}/").status_code, 404)

    def test_delete_blocked_when_job_has_applications(self):
        job_id = self.post_job().json()["id"]
        self.candidate.post("/api/v1/applications/", {"job": job_id}, format="json")
        self.assertEqual(self.rc.delete(f"/api/v1/jobs/{job_id}/").status_code, 409)
        self.assertEqual(self.rc.patch(f"/api/v1/jobs/{job_id}/", {"status": "CLOSED"}, format="json").status_code, 200)

    def test_has_applied_flag(self):
        job_id = self.post_job().json()["id"]
        self.assertFalse(self.candidate.get(f"/api/v1/jobs/{job_id}/").json()["has_applied"])
        self.candidate.post("/api/v1/applications/", {"job": job_id}, format="json")
        self.assertTrue(self.candidate.get(f"/api/v1/jobs/{job_id}/").json()["has_applied"])
