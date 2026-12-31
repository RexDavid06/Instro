import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from accounts.models import User


class Command(BaseCommand):
    help = "Create the initial Instro Django superuser from backend environment variables."

    credential_names = (
        "DJANGO_SUPERUSER_USERNAME",
        "DJANGO_SUPERUSER_EMAIL",
        "DJANGO_SUPERUSER_PASSWORD",
    )

    def handle(self, *args, **options):
        if User.objects.filter(is_superuser=True).exists():
            self.stdout.write("A Django superuser already exists; no account was changed.")
            return

        credentials = {name: os.environ.get(name, "") for name in self.credential_names}
        missing = [name for name, value in credentials.items() if not value.strip()]
        if missing:
            raise CommandError(
                "Cannot bootstrap the initial administrator. Set the following backend "
                "environment variables: " + ", ".join(missing)
            )

        username = credentials["DJANGO_SUPERUSER_USERNAME"].strip()
        email = credentials["DJANGO_SUPERUSER_EMAIL"].strip()
        password = credentials["DJANGO_SUPERUSER_PASSWORD"]

        try:
            email = User._meta.get_field("email").clean(email, None)
        except ValidationError as exc:
            raise CommandError("DJANGO_SUPERUSER_EMAIL must be a valid email address.") from exc

        if User.objects.filter(username__iexact=username).exists():
            raise CommandError(
                "The configured administrator username already belongs to a non-superuser. "
                "Choose a different DJANGO_SUPERUSER_USERNAME."
            )

        candidate = User(
            username=username,
            email=email,
            role=User.Role.CLIENT,
        )
        try:
            validate_password(password, candidate)
        except ValidationError as exc:
            raise CommandError("DJANGO_SUPERUSER_PASSWORD does not meet the configured password requirements.") from exc

        try:
            with transaction.atomic():
                if User.objects.filter(is_superuser=True).exists():
                    self.stdout.write("A Django superuser already exists; no account was changed.")
                    return
                User.objects.create_superuser(
                    username=username,
                    email=email,
                    password=password,
                    role=User.Role.CLIENT,
                )
        except IntegrityError as exc:
            if User.objects.filter(is_superuser=True).exists():
                self.stdout.write("A Django superuser already exists; no account was changed.")
                return
            raise CommandError(
                "Could not create the administrator account. Check the configured username "
                "and production database. No existing password was changed."
            ) from exc

        self.stdout.write("Initial Django superuser created successfully.")
