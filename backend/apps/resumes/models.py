import os
import uuid

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.db.models import Q

from apps.common.models import PublicIdModel


def private_storage():
    return storages["private"]


def resume_upload_to(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"resumes/{instance.candidate.public_id}/{uuid.uuid4().hex}{ext}"


class Resume(PublicIdModel):
    class Status(models.TextChoices):
        UPLOADED = "UPLOADED", "Uploaded"
        PROCESSED = "PROCESSED", "Text extracted"
        FAILED = "FAILED", "Extraction failed"

    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="resumes")
    file = models.FileField(storage=private_storage, upload_to=resume_upload_to, max_length=255)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    extracted_text = models.TextField(blank=True)
    page_count = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UPLOADED)
    error = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["candidate"], condition=Q(is_primary=True), name="one_primary_resume"),
        ]

    def __str__(self):
        return f"{self.original_name} ({self.candidate.email})"
