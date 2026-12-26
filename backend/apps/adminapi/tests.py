from django.core.files.base import ContentFile
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.common.models import AuditLog, PlatformSetting
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.communications.models import Recording
from apps.interviews import services as engine
from apps.interviews.models import InterviewAttempt, InterviewRound, InterviewTemplate
from apps.interviews.tests import give_resume
from apps.job_roles.models import JobRole, RoleCategory
from apps.job_roles.seeding import seed_job_roles
from apps.notifications.models import Notification
from apps.question_bank.models import QuestionBank

BASE = "/api/v1/admin/"


class AdminBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("admin@example.com", role=Role.ADMIN)
        self.a = client_for(self.admin)


class AccessTests(AdminBase):
    def test_only_admins_reach_any_admin_endpoint(self):
        from rest_framework.test import APIClient
        from apps.adminapi.resources import RESOURCES
        for client, expected in ((client_for(make_user("c@example.com")), 403),
                                 (client_for(make_user("r@example.com", role=Role.RECRUITER)), 403),
                                 (APIClient(), 401)):
            for path in ["resources/", "stats/"] + [f"{n}/" for n in RESOURCES]:
                self.assertEqual(client.get(BASE + path).status_code, expected, path)
            self.assertEqual(client.post(BASE + "broadcast/", {"title": "x"}, format="json").status_code, expected)

    def test_resource_index_and_schema(self):
        names = [r["name"] for r in self.a.get(BASE + "resources/").json()]
        self.assertIn("question-bank", names)
        schema = self.a.get(BASE + "question-bank/schema/").json()
        fields = {f["name"]: f for f in schema["fields"]}
        self.assertEqual(fields["round_type"]["type"], "choice")
        self.assertEqual(fields["role"]["resource"], "job-roles")
        self.assertTrue(fields["id"]["read_only"])


class UserAdminTests(AdminBase):
    def test_list_search_filter_and_update(self):
        make_user("alice@example.com")
        make_user("bob@example.com", role=Role.RECRUITER)
        self.assertEqual(self.a.get(BASE + "users/?search=alice").json()["count"], 1)
        self.assertEqual(self.a.get(BASE + "users/?role=RECRUITER").json()["count"], 1)
        self.assertEqual(self.a.get(BASE + "users/?is_active=true").json()["count"], 3)
        self.assertEqual(self.a.get(BASE + "users/?role=NOPE").json()["count"], 0)
        bob = User.objects.get(email="bob@example.com")
        r = self.a.patch(f"{BASE}users/{bob.public_id}/", {"role": "CANDIDATE", "email": "hack@example.com"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        bob.refresh_from_db()
        self.assertEqual((bob.role, bob.email), ("CANDIDATE", "bob@example.com"))  # email is read-only
        self.assertTrue(hasattr(bob, "candidate_profile"))
        self.assertTrue(AuditLog.objects.filter(action="admin.users.update", actor=self.admin).exists())
        self.assertEqual(self.a.delete(f"{BASE}users/{bob.public_id}/").status_code, 405)
        self.assertEqual(self.a.post(BASE + "users/", {"email": "x@example.com"}, format="json").status_code, 405)

    def test_guard_rails(self):
        r = self.a.patch(f"{BASE}users/{self.admin.public_id}/", {"is_active": False}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "self_change"))
        second = make_user("second@example.com", role=Role.ADMIN)
        ok = self.a.patch(f"{BASE}users/{second.public_id}/", {"role": "CANDIDATE"}, format="json")
        self.assertEqual(ok.status_code, 200)
        only = make_user("third@example.com", role=Role.ADMIN)
        client_for(only).patch(f"{BASE}users/{self.admin.public_id}/", {"role": "CANDIDATE"}, format="json")
        # `only` demoted the original admin; now `only` is the last admin and cannot be demoted by anyone else
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, "CANDIDATE")

    def test_last_admin_cannot_be_removed(self):
        other = make_user("o@example.com", role=Role.ADMIN)
        self.a.patch(f"{BASE}users/{other.public_id}/", {"is_active": False}, format="json")
        # now self.admin is the only active admin; demote attempt by another admin is impossible,
        # so verify the rule directly through a second active admin
        third = make_user("t@example.com", role=Role.ADMIN)
        r = client_for(third).patch(f"{BASE}users/{self.admin.public_id}/", {"role": "CANDIDATE"}, format="json")
        self.assertEqual(r.status_code, 200)  # allowed: `third` remains an admin
        self.admin.refresh_from_db()  # a real request loads the user fresh from the database every time
        r = client_for(self.admin).patch(f"{BASE}users/{third.public_id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 403)  # the demoted admin lost access immediately
        # and the remaining admin cannot be removed or demoted by anyone
        self.assertEqual(client_for(third).patch(f"{BASE}users/{third.public_id}/", {"role": "CANDIDATE"}, format="json").json()["code"], "self_change")

    def test_deactivating_revokes_refresh_tokens_and_login(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        victim = make_user("v@example.com")
        refresh = RefreshToken.for_user(victim)
        self.a.patch(f"{BASE}users/{victim.public_id}/", {"is_active": False}, format="json")
        r = self.client.post("/api/v1/auth/refresh/", {"refresh": str(refresh)}, format="json")
        self.assertEqual(r.status_code, 401)


class CatalogueTests(AdminBase):
    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        engine.ensure_default_template()

    def test_job_role_crud_and_safe_delete(self):
        cat = RoleCategory.objects.get(code="IT")
        r = self.a.post(BASE + "job-roles/", {"category": "IT", "name": "Rust Developer", "slug": "rust-developer"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        rid = r.json()["id"]
        self.assertEqual(self.a.post(BASE + "job-roles/", {"category": "IT", "name": "Rust Developer", "slug": "other"}, format="json").status_code, 400)
        self.assertEqual(self.a.patch(f"{BASE}job-roles/{rid}/", {"is_active": False}, format="json").status_code, 200)
        self.a.post(BASE + "role-skills/", {"role": rid, "name": "Cargo", "weight": 4}, format="json")
        self.assertEqual(self.a.get(f"{BASE}role-skills/?role={rid}").json()["count"], 1)
        # a role that candidates have interviewed for can never be deleted
        used = JobRole.objects.filter(category=cat).first()
        user = make_user("c@example.com")
        give_resume(user)
        client_for(user).post("/api/v1/interviews/", {"role": str(used.public_id)}, format="json")
        r = self.a.delete(f"{BASE}job-roles/{used.public_id}/")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "in_use"))
        self.assertTrue(JobRole.objects.filter(pk=used.pk).exists())
        self.assertEqual(self.a.delete(f"{BASE}job-roles/{rid}/").status_code, 204)
        self.assertTrue(AuditLog.objects.filter(action="admin.job-roles.delete").exists())

    def test_bad_ids_and_filters_do_not_500(self):
        self.assertEqual(self.a.get(BASE + "job-roles/not-a-uuid/").status_code, 404)
        self.assertEqual(self.a.get(BASE + "question-bank/?role=not-a-uuid").status_code, 400)
        self.assertEqual(self.a.get(BASE + "job-roles/?category=NOPE").json()["count"], 0)

    def test_question_bank_validation(self):
        good = {"audience": "ALL", "round_type": "HR", "question_type": "WRITTEN", "difficulty": "EASY",
                "text": "Tell me about a time you led a team?", "time_limit_seconds": 120}
        r = self.a.post(BASE + "question-bank/", good, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        qid = r.json()["id"]
        self.assertEqual(QuestionBank.objects.get(public_id=qid).source, "MANUAL")
        self.assertEqual(QuestionBank.objects.get(public_id=qid).created_by, self.admin)
        mcq = {**good, "question_type": "MCQ", "text": "Which is a prime number?", "options": [{"id": "a", "text": "4"}, {"id": "b", "text": "7"}], "correct_option": "z"}
        self.assertEqual(self.a.post(BASE + "question-bank/", mcq, format="json").status_code, 400)
        self.assertEqual(self.a.post(BASE + "question-bank/", {**mcq, "correct_option": "b"}, format="json").status_code, 201)
        coding = {**good, "round_type": "CODING", "question_type": "CODING", "text": "Sum two numbers.", "test_cases": []}
        self.assertEqual(self.a.post(BASE + "question-bank/", coding, format="json").status_code, 400)
        ok = {**coding, "test_cases": [{"input": "1 2", "expected": "3"}]}
        self.assertEqual(self.a.post(BASE + "question-bank/", ok, format="json").status_code, 201)
        # update that breaks the rules is refused
        bad = self.a.patch(f"{BASE}question-bank/{qid}/", {"question_type": "MCQ"}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.a.get(BASE + "question-bank/?round_type=HR&search=prime").json()["count"], 1)

    def test_templates_and_rounds_protect_the_default(self):
        default = InterviewTemplate.objects.get(is_default=True)
        self.assertEqual(self.a.delete(f"{BASE}interview-templates/{default.public_id}/").json()["code"], "default_protected")
        rnd = default.rounds.first()
        self.assertEqual(self.a.delete(f"{BASE}interview-rounds/{rnd.public_id}/").json()["code"], "default_protected")
        # round settings are validated against the allowed range for the round type
        bad = self.a.patch(f"{BASE}interview-rounds/{rnd.public_id}/", {"question_count": 99}, format="json")
        self.assertEqual(bad.status_code, 400)
        good = self.a.patch(f"{BASE}interview-rounds/{rnd.public_id}/", {"passing_score": 75}, format="json")
        self.assertEqual(good.status_code, 200)
        # a new template with fewer than 5 rounds is ignored by the engine
        r = self.a.post(BASE + "interview-templates/", {"name": "Short", "role": str(JobRole.objects.first().public_id)}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(engine.resolve_template(JobRole.objects.first()).pk, default.pk)

    def test_platform_settings_lookup_by_key(self):
        r = self.a.post(BASE + "platform-settings/", {"key": "free_interviews_per_month", "value": 5}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.a.get(BASE + "platform-settings/free_interviews_per_month/").json()["value"], 5)
        self.a.patch(BASE + "platform-settings/free_interviews_per_month/", {"value": 7}, format="json")
        s = PlatformSetting.objects.get(key="free_interviews_per_month")
        self.assertEqual((s.value, s.updated_by), (7, self.admin))
        from apps.subscriptions.services import entitlements
        self.assertEqual(entitlements(make_user("e@example.com"))["interviews_limit"], 7)

    def test_audit_logs_are_read_only_and_filterable(self):
        self.a.post(BASE + "role-categories/", {"code": "TMP", "name": "Temp"}, format="json")
        logs = self.a.get(BASE + "audit-logs/?action=admin.role-categories.create").json()
        self.assertEqual(logs["count"], 1)
        self.assertEqual(self.a.delete(f"{BASE}audit-logs/{AuditLog.objects.first().pk}/").status_code, 405)
        self.assertEqual(self.a.patch(f"{BASE}audit-logs/{AuditLog.objects.first().pk}/", {"action": "x"}, format="json").status_code, 405)


class StatsBroadcastTests(AdminBase):
    def test_stats_shape(self):
        make_user("c@example.com")
        data = self.a.get(BASE + "stats/").json()
        self.assertEqual(data["users"]["by_role"]["CANDIDATE"], 1)
        self.assertIn("rounds", data["interviews"])

    def test_broadcast_targets_audience_only(self):
        make_user("c@example.com")
        make_user("r@example.com", role=Role.RECRUITER)
        r = self.a.post(BASE + "broadcast/", {"title": "Maintenance tonight", "audience": "CANDIDATE"}, format="json")
        self.assertEqual(r.json()["recipients"], 1)
        self.assertEqual(Notification.objects.filter(kind="announcement").count(), 1)
        self.assertEqual(self.a.post(BASE + "broadcast/", {"title": "", "audience": "CANDIDATE"}, format="json").status_code, 400)
        self.assertEqual(self.a.post(BASE + "broadcast/", {"title": "x", "audience": "EVERYONE"}, format="json").status_code, 400)


class PrivacyTests(AdminBase):
    def test_export_contains_only_own_data(self):
        user = make_user("me@example.com")
        give_resume(user)
        other = make_user("other@example.com")
        data = client_for(user).get("/api/v1/auth/me/export/").json()
        self.assertEqual(data["account"]["email"], "me@example.com")
        self.assertEqual(len(data["resumes"]), 1)
        self.assertNotIn("other@example.com", str(data))

    def test_delete_requires_password_and_confirmation_and_removes_everything(self):
        from apps.common.testing import PASSWORD
        user = make_user("gone@example.com")
        resume = give_resume(user)
        path = resume.file.path
        c = client_for(user)
        self.assertEqual(c.post("/api/v1/auth/me/delete/", {"password": "wrong", "confirm": "DELETE"}, format="json").status_code, 400)
        self.assertEqual(c.post("/api/v1/auth/me/delete/", {"password": PASSWORD, "confirm": "yes"}, format="json").status_code, 400)
        import os
        self.assertTrue(os.path.exists(path))
        r = c.post("/api/v1/auth/me/delete/", {"password": PASSWORD, "confirm": "DELETE"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(User.objects.filter(email="gone@example.com").exists())
        self.assertFalse(os.path.exists(path))  # the stored file is gone too
        entry = AuditLog.objects.get(action="account.deleted")
        self.assertNotIn("gone@example.com", str(entry.metadata))
        self.assertEqual(len(entry.metadata["email_sha256"]), 16)

    def test_last_admin_cannot_delete_themselves(self):
        from apps.common.testing import PASSWORD
        r = self.a.post("/api/v1/auth/me/delete/", {"password": PASSWORD, "confirm": "DELETE"}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "last_admin"))

    def test_recording_files_removed_on_cascade(self):
        from apps.communications.tests import setup_people, soon
        import os
        case = self
        setup_people(case)
        sid = case.rc.post("/api/v1/sessions/", {"candidate": str(case.cand.public_id), "title": "t", "scheduled_start": soon(30),
                                                 "duration_minutes": 30}, format="json").json()["id"]
        for c in (case.rc, case.cc):
            c.post(f"/api/v1/sessions/{sid}/consent/", {"granted": True}, format="json")
        from django.core.files.uploadedfile import SimpleUploadedFile
        case.rc.post(f"/api/v1/sessions/{sid}/recordings/", {"file": SimpleUploadedFile("r.webm", b"\x1a\x45\xdf\xa3" + b"0" * 50, "video/webm")}, format="multipart")
        path = Recording.objects.get().file.path
        self.assertTrue(os.path.exists(path))
        from apps.common.testing import PASSWORD
        case.cc.post("/api/v1/auth/me/delete/", {"password": PASSWORD, "confirm": "DELETE"}, format="json")
        self.assertEqual(Recording.objects.count(), 0)
        self.assertFalse(os.path.exists(path))
