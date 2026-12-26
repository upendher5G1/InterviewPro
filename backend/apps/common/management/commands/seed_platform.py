from django.core.management.base import BaseCommand

from apps.ai_interviewer.services import ensure_default_config
from apps.interviews.services import ensure_default_template
from apps.job_roles.seeding import seed_job_roles
from apps.question_bank.seeding import seed_question_bank
from apps.subscriptions.seeding import seed_plans


class Command(BaseCommand):
    help = "Seed job roles, the question bank, the default five-round template and the AI interviewer persona. Idempotent."

    def handle(self, *args, **options):
        self.stdout.write(f"Job roles: {seed_job_roles()}")
        self.stdout.write(f"Question bank: {seed_question_bank()}")
        self.stdout.write(f"Plans: {seed_plans()}")
        ensure_default_template()
        ensure_default_config()
        self.stdout.write(self.style.SUCCESS("Platform seed complete."))
