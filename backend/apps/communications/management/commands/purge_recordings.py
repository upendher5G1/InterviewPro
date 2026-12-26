from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.common.audit import log_action
from apps.communications.models import Recording


class Command(BaseCommand):
    help = "Delete recordings whose retention period has passed (file and row). Run daily, e.g. from Celery beat or cron."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        expired = list(Recording.objects.filter(retention_until__lte=timezone.now()))
        for rec in expired:
            if options["dry_run"]:
                continue
            log_action(None, "recording.purged", rec, session=str(rec.room.session.public_id))
            rec.file.delete(save=False)
            rec.delete()
        verb = "Would delete" if options["dry_run"] else "Deleted"
        self.stdout.write(f"{verb} {len(expired)} expired recording(s).")
