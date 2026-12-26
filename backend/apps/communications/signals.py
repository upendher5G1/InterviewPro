from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Recording


@receiver(post_delete, sender=Recording)
def delete_recording_file(sender, instance, **kwargs):
    """Cascade deletes (account deletion, session removal) must not leave recordings behind on disk or S3."""
    try:
        instance.file.delete(save=False)
    except Exception:
        pass
