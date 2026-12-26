from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Role

User = get_user_model()


class UserModelTests(TestCase):
    def test_create_user_defaults_to_candidate(self):
        user = User.objects.create_user("Test@Example.com", "StrongPass123!")
        self.assertEqual(user.email, "Test@example.com")
        self.assertEqual(user.role, Role.CANDIDATE)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertIsNotNone(user.public_id)

    def test_email_is_required(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", "StrongPass123!")

    def test_superuser_is_admin_role(self):
        user = User.objects.create_superuser("admin@example.com", "StrongPass123!")
        self.assertEqual(user.role, Role.ADMIN)
        self.assertTrue(user.is_staff and user.is_superuser)
