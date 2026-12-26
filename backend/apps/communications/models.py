import uuid

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.db.models import Q

from apps.common.models import PublicIdModel


def private_storage():
    return storages["private"]


def recording_upload_to(instance, filename):
    return f"recordings/{instance.room.public_id}/{uuid.uuid4().hex}.webm"


class InterviewSession(PublicIdModel):
    """A scheduled human-to-human interview between one recruiter and one candidate."""

    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        LIVE = "LIVE", "Live"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No show"

    recruiter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions_hosted")
    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions_attended")
    application = models.ForeignKey("applications.Application", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="sessions")
    title = models.CharField(max_length=200)
    scheduled_start = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveSmallIntegerField(default=45)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SCHEDULED, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["scheduled_start"]
        indexes = [models.Index(fields=["recruiter", "scheduled_start"]), models.Index(fields=["candidate", "scheduled_start"])]

    def __str__(self):
        return f"{self.title} ({self.scheduled_start:%Y-%m-%d %H:%M})"


class InterviewParticipant(PublicIdModel):
    class Role(models.TextChoices):
        RECRUITER = "RECRUITER", "Recruiter"
        CANDIDATE = "CANDIDATE", "Candidate"

    class Invitation(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="session_participations")
    role = models.CharField(max_length=10, choices=Role.choices)
    invitation_status = models.CharField(max_length=10, choices=Invitation.choices, default=Invitation.PENDING)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "user"], name="one_participant_row_per_user")]


class VideoRoom(PublicIdModel):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        ACTIVE = "ACTIVE", "Active"
        ENDED = "ENDED", "Ended"

    session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name="room")
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.WAITING)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)


class VideoParticipant(PublicIdModel):
    room = models.ForeignKey(VideoRoom, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)
    camera_on = models.BooleanField(default=True)
    mic_on = models.BooleanField(default=True)
    screen_sharing = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["room", "user"], name="one_video_participant_row")]


class ChatMessage(PublicIdModel):
    room = models.ForeignKey(VideoRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    text = models.CharField(max_length=2000)

    class Meta:
        ordering = ["created_at", "id"]


class RecordingConsent(PublicIdModel):
    """Recording is allowed only while every participant has an explicit, current 'granted' row."""

    room = models.ForeignKey(VideoRoom, on_delete=models.CASCADE, related_name="consents")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    granted = models.BooleanField(default=False)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["room", "user"], name="one_consent_row_per_user")]


class Recording(PublicIdModel):
    room = models.ForeignKey(VideoRoom, on_delete=models.CASCADE, related_name="recordings")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    file = models.FileField(storage=private_storage, upload_to=recording_upload_to, max_length=255)
    size_bytes = models.PositiveBigIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)
    retention_until = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]


class SessionNote(PublicIdModel):
    """Private interviewer notes. Never shown to the candidate."""

    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    text = models.TextField(max_length=5000)

    class Meta:
        ordering = ["created_at"]


class SessionFeedback(PublicIdModel):
    class Recommendation(models.TextChoices):
        STRONG_HIRE = "STRONG_HIRE", "Strong hire"
        HIRE = "HIRE", "Hire"
        MAYBE = "MAYBE", "Maybe"
        NO_HIRE = "NO_HIRE", "No hire"

    session = models.OneToOneField(InterviewSession, on_delete=models.CASCADE, related_name="feedback")
    recruiter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    rating = models.PositiveSmallIntegerField()  # 1-5
    recommendation = models.CharField(max_length=12, choices=Recommendation.choices)
    strengths = models.TextField(blank=True)
    weaknesses = models.TextField(blank=True)
    comments = models.TextField(blank=True)
