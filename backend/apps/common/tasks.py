from celery import shared_task
from django.core.management import call_command


@shared_task
def purge_expired_recordings():
    """Deletes interview recordings older than RECORDING_RETENTION_DAYS (files and rows)."""
    call_command("purge_recordings")
