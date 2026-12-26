from django.core.management.base import BaseCommand

from apps.job_roles.seeding import seed_job_roles


class Command(BaseCommand):
    help = "Create the default IT and Non-IT job roles with skills (safe to run repeatedly)."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Job roles: {seed_job_roles()}"))
