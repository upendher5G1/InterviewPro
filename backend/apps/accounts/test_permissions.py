from django.core.cache import cache
from rest_framework.test import APITestCase

from .models import Role
from .test_auth import PASSWORD, make_user, url

PROBES = {
    Role.CANDIDATE: "access-candidate",
    Role.RECRUITER: "access-recruiter",
    Role.ADMIN: "access-admin",
}


class RolePermissionTests(APITestCase):
    def setUp(self):
        cache.clear()

    def sign_in(self, user):
        data = self.client.post(url("auth-login"), {"email": user.email, "password": PASSWORD}, format="json").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        return data

    def test_anonymous_gets_401_everywhere(self):
        for name in PROBES.values():
            self.assertEqual(self.client.get(url(name)).status_code, 401)

    def test_each_role_reaches_only_its_own_area(self):
        for role in PROBES:
            user = make_user(f"{role.lower()}@example.com", role=role)
            self.sign_in(user)
            for target, name in PROBES.items():
                expected = 200 if target == role else 403
                self.assertEqual(self.client.get(url(name)).status_code, expected, f"{role} -> {target}")
            self.client.credentials()

    def test_authorization_uses_database_role_not_token_claim(self):
        user = make_user(role=Role.CANDIDATE)
        self.sign_in(user)  # token carries role=CANDIDATE
        user.role = Role.RECRUITER
        user.save(update_fields=["role"])
        self.assertEqual(self.client.get(url("access-candidate")).status_code, 403)
        self.assertEqual(self.client.get(url("access-recruiter")).status_code, 200)

    def test_deactivated_user_loses_access_with_existing_token(self):
        user = make_user()
        self.sign_in(user)
        user.is_active = False
        user.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(url("access-candidate")).status_code, 401)

    def test_tampered_token_rejected(self):
        user = make_user()
        token = self.sign_in(user)  # sets credentials
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token['access']}tampered")
        self.assertEqual(self.client.get(url("access-candidate")).status_code, 401)

    def test_refresh_token_cannot_be_used_as_access_token(self):
        user = make_user()
        token = self.sign_in(user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token['refresh']}")
        self.assertEqual(self.client.get(url("access-candidate")).status_code, 401)

    def test_public_endpoint_ignores_invalid_authorization_header(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer garbage")
        r = self.client.post(url("auth-forgot-password"), {"email": "a@b.com"}, format="json")
        self.assertEqual(r.status_code, 200)
