import re
from urllib.parse import unquote

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import Role

User = get_user_model()
PASSWORD = "Str0ng!Passw0rd#1"


def url(name):
    from django.urls import reverse
    return reverse(name)


def make_user(email="user@example.com", role=Role.CANDIDATE, verified=True, password=PASSWORD, **kw):
    return User.objects.create_user(email, password, role=role, is_email_verified=verified, **kw)


def last_mail_params():
    body = mail.outbox[-1].body
    link = re.search(r"https?://\S+", body).group(0)
    return {k: unquote(v) for k, v in re.findall(r"[?&]([a-z]+)=([^&\s]+)", link)}


class AuthTestBase(APITestCase):
    def setUp(self):
        cache.clear()  # throttle counters live in the cache

    def login(self, email="user@example.com", password=PASSWORD):
        return self.client.post(url("auth-login"), {"email": email, "password": password}, format="json")

    def auth(self, user, password=PASSWORD):
        data = self.login(user.email, password).json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        return data


class RegistrationTests(AuthTestBase):
    payload = {"email": "New@Example.com", "password": PASSWORD, "first_name": "Ada", "last_name": "Lovelace",
               "role": "CANDIDATE"}

    def test_register_candidate_creates_unverified_user_and_sends_email(self):
        r = self.client.post(url("auth-register"), self.payload, format="json")
        self.assertEqual(r.status_code, 201)
        user = User.objects.get(email="new@example.com")
        self.assertEqual(user.role, Role.CANDIDATE)
        self.assertFalse(user.is_email_verified)
        self.assertNotIn("password", r.json()["user"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("token", last_mail_params())

    def test_register_recruiter(self):
        r = self.client.post(url("auth-register"), {**self.payload, "role": "RECRUITER"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(User.objects.get(email="new@example.com").role, Role.RECRUITER)

    def test_cannot_self_register_as_admin(self):
        r = self.client.post(url("auth-register"), {**self.payload, "role": "ADMIN"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_cannot_set_privileged_flags_through_registration(self):
        r = self.client.post(url("auth-register"), {**self.payload, "is_staff": True, "is_superuser": True,
                                                    "is_email_verified": True}, format="json")
        self.assertEqual(r.status_code, 201)
        user = User.objects.get(email="new@example.com")
        self.assertFalse(user.is_staff or user.is_superuser or user.is_email_verified)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        make_user("new@example.com")
        r = self.client.post(url("auth-register"), self.payload, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.json())

    def test_weak_password_is_rejected(self):
        r = self.client.post(url("auth-register"), {**self.payload, "password": "12345678"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.json())

    def test_missing_fields_are_rejected(self):
        r = self.client.post(url("auth-register"), {"email": "a@b.com"}, format="json")
        self.assertEqual(r.status_code, 400)


class LoginAndTokenTests(AuthTestBase):
    def test_login_returns_tokens_and_user(self):
        make_user()
        r = self.login()
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["access"] and body["refresh"])
        self.assertEqual(body["user"]["role"], "CANDIDATE")
        self.assertNotIn("password", body["user"])

    def test_login_is_case_insensitive_on_email(self):
        make_user("user@example.com")
        self.assertEqual(self.login("USER@Example.com").status_code, 200)

    def test_wrong_password_and_unknown_email_look_identical(self):
        make_user()
        a = self.login(password="wrong-password")
        b = self.login(email="nobody@example.com")
        self.assertEqual(a.status_code, 401)
        self.assertEqual(b.status_code, 401)
        self.assertEqual(a.json(), b.json())

    def test_inactive_user_cannot_login(self):
        make_user(is_active=False)
        self.assertEqual(self.login().status_code, 401)

    @override_settings(REQUIRE_VERIFIED_EMAIL_FOR_LOGIN=True)
    def test_unverified_user_blocked_when_verification_required(self):
        make_user(verified=False)
        r = self.login()
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["code"], "email_not_verified")

    @override_settings(REQUIRE_VERIFIED_EMAIL_FOR_LOGIN=True)
    def test_verified_user_can_login_when_verification_required(self):
        make_user(verified=True)
        self.assertEqual(self.login().status_code, 200)

    def test_refresh_rotates_and_old_refresh_is_blacklisted(self):
        make_user()
        first = self.login().json()
        r = self.client.post(url("auth-refresh"), {"refresh": first["refresh"]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(r.json()["refresh"], first["refresh"])
        reuse = self.client.post(url("auth-refresh"), {"refresh": first["refresh"]}, format="json")
        self.assertEqual(reuse.status_code, 401)

    def test_logout_blacklists_refresh_token(self):
        make_user()
        tokens = self.login().json()
        r = self.client.post(url("auth-logout"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(r.status_code, 204)
        again = self.client.post(url("auth-refresh"), {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(again.status_code, 401)

    def test_logout_with_garbage_token_is_400(self):
        r = self.client.post(url("auth-logout"), {"refresh": "not-a-token"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_login_is_rate_limited(self):
        make_user()
        codes = [self.login(password="bad").status_code for _ in range(12)]
        self.assertIn(429, codes)


class EmailVerificationTests(AuthTestBase):
    def test_verify_email_marks_user_verified(self):
        user = make_user(verified=False)
        from . import services
        r = self.client.post(url("auth-verify-email"), {"token": services.make_verification_token(user)},
                             format="json")
        self.assertEqual(r.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)

    def test_tampered_token_rejected(self):
        user = make_user(verified=False)
        from . import services
        token = services.make_verification_token(user) + "x"
        r = self.client.post(url("auth-verify-email"), {"token": token}, format="json")
        self.assertEqual(r.status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)

    @override_settings(EMAIL_VERIFICATION_MAX_AGE=-1)
    def test_expired_token_rejected(self):
        user = make_user(verified=False)
        from . import services
        r = self.client.post(url("auth-verify-email"), {"token": services.make_verification_token(user)},
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("expired", r.json()["token"].lower())

    def test_resend_only_emails_unverified_existing_users(self):
        make_user("unverified@example.com", verified=False)
        make_user("verified@example.com", verified=True)
        for email in ("unverified@example.com", "verified@example.com", "ghost@example.com"):
            r = self.client.post(url("auth-resend-verification"), {"email": email}, format="json")
            self.assertEqual(r.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["unverified@example.com"])


class PasswordFlowTests(AuthTestBase):
    def test_forgot_password_sends_email_for_known_user_only(self):
        make_user()
        known = self.client.post(url("auth-forgot-password"), {"email": "user@example.com"}, format="json")
        unknown = self.client.post(url("auth-forgot-password"), {"email": "ghost@example.com"}, format="json")
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.json(), unknown.json())
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_password_happy_path_and_single_use(self):
        user = make_user()
        self.client.post(url("auth-forgot-password"), {"email": user.email}, format="json")
        params = last_mail_params()
        new = "An0ther!Str0ngPass"
        r = self.client.post(url("auth-reset-password"), {**params, "new_password": new}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.login(password=new).status_code, 200)
        self.assertEqual(self.login(password=PASSWORD).status_code, 401)
        again = self.client.post(url("auth-reset-password"), {**params, "new_password": "Y3t!Another$Pass"},
                                 format="json")
        self.assertEqual(again.status_code, 400)

    def test_reset_with_bad_token_or_uid_rejected(self):
        user = make_user()
        self.client.post(url("auth-forgot-password"), {"email": user.email}, format="json")
        params = last_mail_params()
        for bad in ({**params, "token": "bad-token"}, {**params, "uid": "AAAA"}):
            r = self.client.post(url("auth-reset-password"), {**bad, "new_password": "An0ther!Str0ngPass"},
                                 format="json")
            self.assertEqual(r.status_code, 400)

    def test_reset_rejects_weak_password(self):
        user = make_user()
        self.client.post(url("auth-forgot-password"), {"email": user.email}, format="json")
        r = self.client.post(url("auth-reset-password"), {**last_mail_params(), "new_password": "password"},
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password", r.json())

    def test_reset_revokes_existing_refresh_tokens(self):
        user = make_user()
        old = self.login().json()
        self.client.post(url("auth-forgot-password"), {"email": user.email}, format="json")
        self.client.post(url("auth-reset-password"), {**last_mail_params(), "new_password": "An0ther!Str0ngPass"},
                         format="json")
        r = self.client.post(url("auth-refresh"), {"refresh": old["refresh"]}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_change_password_requires_auth(self):
        r = self.client.post(url("auth-change-password"), {"old_password": PASSWORD, "new_password": "x"},
                             format="json")
        self.assertEqual(r.status_code, 401)

    def test_change_password_wrong_old_password(self):
        user = make_user()
        self.auth(user)
        r = self.client.post(url("auth-change-password"),
                             {"old_password": "nope", "new_password": "An0ther!Str0ngPass"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("old_password", r.json())

    def test_change_password_success_rotates_sessions(self):
        user = make_user()
        old = self.auth(user)
        new = "An0ther!Str0ngPass"
        r = self.client.post(url("auth-change-password"), {"old_password": PASSWORD, "new_password": new},
                             format="json")
        self.assertEqual(r.status_code, 200)
        fresh = r.json()
        self.client.credentials()
        self.assertEqual(self.client.post(url("auth-refresh"), {"refresh": old["refresh"]}, format="json").status_code,
                         401)
        self.assertEqual(self.client.post(url("auth-refresh"), {"refresh": fresh["refresh"]}, format="json").status_code,
                         200)
        self.assertEqual(self.login(password=new).status_code, 200)

    def test_change_password_rejects_weak_new_password(self):
        user = make_user()
        self.auth(user)
        r = self.client.post(url("auth-change-password"), {"old_password": PASSWORD, "new_password": "123"},
                             format="json")
        self.assertEqual(r.status_code, 400)


class ProfileTests(AuthTestBase):
    def test_me_requires_authentication(self):
        self.assertEqual(self.client.get(url("auth-me")).status_code, 401)

    def test_me_returns_profile(self):
        user = make_user(first_name="Ada")
        self.auth(user)
        r = self.client.get(url("auth-me"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["email"], "user@example.com")
        self.assertEqual(r.json()["first_name"], "Ada")

    def test_patch_updates_names_but_not_role_or_email(self):
        user = make_user()
        self.auth(user)
        r = self.client.patch(url("auth-me"), {"first_name": "Grace", "role": "ADMIN", "email": "evil@example.com",
                                               "is_email_verified": False}, format="json")
        self.assertEqual(r.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Grace")
        self.assertEqual(user.role, Role.CANDIDATE)
        self.assertEqual(user.email, "user@example.com")
        self.assertTrue(user.is_email_verified)
