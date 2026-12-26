from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import Role

User = get_user_model()


@receiver(post_save, sender=User)
def create_role_profile(sender, instance, created, **kwargs):
    if not created:
        return
    if instance.role == Role.CANDIDATE:
        from .models import CandidateProfile
        CandidateProfile.objects.get_or_create(user=instance)
    elif instance.role == Role.RECRUITER:
        from apps.companies.models import RecruiterProfile
        RecruiterProfile.objects.get_or_create(user=instance)
