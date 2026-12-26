"""Shared helpers for tests."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Role

User = get_user_model()
PASSWORD = "Str0ng!Passw0rd#1"


def make_user(email="user@example.com", role=Role.CANDIDATE, verified=True, password=PASSWORD, **kw):
    return User.objects.create_user(email, password, role=role, is_email_verified=verified, **kw)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class BaseAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()  # throttle counters live in the cache
