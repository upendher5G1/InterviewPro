from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import PublicIdModel


class Application(PublicIdModel):
    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="applications")
    job = models.ForeignKey("jobs.Job", on_delete=models.CASCADE, related_name="applications")
    resume = models.ForeignKey("resumes.Resume", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.APPLIED, db_index=True)
    cover_note = models.TextField(blank=True, max_length=2000)
    recruiter_notes = models.TextField(blank=True, max_length=4000)  # never shown to the candidate
    status_changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["candidate", "job"], name="one_application_per_job")]
        indexes = [models.Index(fields=["job", "status"])]

    def __str__(self):
        return f"{self.candidate.email} -> {self.job.title} ({self.status})"
