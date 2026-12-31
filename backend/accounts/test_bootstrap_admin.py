import os
import secrets
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase

from accounts.models import User


class BootstrapAdminTests(TestCase):
    def setUp(self):
        self.bootstrap_password = f"Admin-{secrets.token_urlsafe(18)}-9!"

    def credentials(self):
        return {
            "DJANGO_SUPERUSER_USERNAME": "instro-owner",
            "DJANGO_SUPERUSER_EMAIL": "owner@example.com",
            "DJANGO_SUPERUSER_PASSWORD": self.bootstrap_password,
        }

    @patch.dict(os.environ, {}, clear=True)
    def test_creates_initial_superuser_from_environment(self):
        output = StringIO()
        with patch.dict(os.environ, self.credentials()):
            call_command("bootstrap_admin", stdout=output)

        user = User.objects.get(username="instro-owner")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertTrue(user.check_password(self.credentials()["DJANGO_SUPERUSER_PASSWORD"]))
        self.assertNotIn(self.credentials()["DJANGO_SUPERUSER_PASSWORD"], output.getvalue())

    def test_existing_superuser_is_not_changed_and_needs_no_environment(self):
        user = User.objects.create_superuser(
            username="existing-owner",
            email="existing@example.com",
            password=self.bootstrap_password,
            role=User.Role.CLIENT,
        )
        original_hash = user.password
        output = StringIO()

        with patch.dict(os.environ, {}, clear=True):
            call_command("bootstrap_admin", stdout=output)

        user.refresh_from_db()
        self.assertEqual(user.password, original_hash)
        self.assertTrue(user.check_password(self.bootstrap_password))
        self.assertNotIn(self.bootstrap_password, output.getvalue())

    @patch.dict(os.environ, {}, clear=True)
    def test_missing_credentials_report_only_variable_names(self):
        with self.assertRaises(CommandError) as raised:
            call_command("bootstrap_admin")

        message = str(raised.exception)
        self.assertIn("DJANGO_SUPERUSER_USERNAME", message)
        self.assertIn("DJANGO_SUPERUSER_EMAIL", message)
        self.assertIn("DJANGO_SUPERUSER_PASSWORD", message)
        self.assertNotIn(self.bootstrap_password, message)

    def test_existing_non_superuser_username_is_not_promoted_or_overwritten(self):
        user = User.objects.create_user(
            username="instro-owner",
            email="member@example.com",
            password=self.bootstrap_password,
            role=User.Role.CLIENT,
        )
        with patch.dict(os.environ, self.credentials()):
            with self.assertRaises(CommandError):
                call_command("bootstrap_admin")

        user.refresh_from_db()
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(self.bootstrap_password))
