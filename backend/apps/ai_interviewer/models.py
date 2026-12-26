from django.db import models

from apps.common.models import PublicIdModel


class AIInterviewConfig(PublicIdModel):
    """Persona and behaviour of the AI interviewer. A config with role=None is the platform default."""

    role = models.ForeignKey("job_roles.JobRole", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    name = models.CharField(max_length=100, default="Default interviewer")
    persona_name = models.CharField(max_length=60, default="Alex")
    tone = models.CharField(max_length=80, default="professional, friendly and neutral")
    intro_template = models.TextField(default=(
        "Hello {candidate}, I'm {persona}. This is the {round} for the {role} role. I will ask one question at a "
        "time. Take your time, answer in your own words, and we'll move on once you submit."))
    outro_template = models.TextField(default="Thank you, {candidate}. That is the end of this round.")
    follow_ups_enabled = models.BooleanField(default=True)
    voice_enabled = models.BooleanField(default=True)  # browser voice (or a configured server provider)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class AIConversation(PublicIdModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ENDED = "ENDED", "Ended"

    attempt_round = models.OneToOneField("interviews.AttemptRound", on_delete=models.CASCADE, related_name="conversation")
    status = models.CharField(max_length=6, choices=Status.choices, default=Status.ACTIVE)
    config = models.JSONField(default=dict)  # snapshot of the persona used


class AIMessage(PublicIdModel):
    class Sender(models.TextChoices):
        AI = "AI", "Interviewer"
        CANDIDATE = "CANDIDATE", "Candidate"
        SYSTEM = "SYSTEM", "System"

    class Kind(models.TextChoices):
        INTRO = "INTRO", "Introduction"
        QUESTION = "QUESTION", "Question"
        FOLLOW_UP = "FOLLOW_UP", "Follow-up"
        ANSWER = "ANSWER", "Answer"
        OUTRO = "OUTRO", "Closing"
        NOTICE = "NOTICE", "Notice"

    conversation = models.ForeignKey(AIConversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(max_length=10, choices=Sender.choices)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    content = models.TextField()
    attempt_question = models.ForeignKey("interviews.AttemptQuestion", null=True, blank=True, on_delete=models.SET_NULL,
                                         related_name="messages")

    class Meta:
        ordering = ["created_at", "id"]


class Transcript(PublicIdModel):
    """Text of a spoken answer and where it came from."""

    class Source(models.TextChoices):
        BROWSER_STT = "BROWSER_STT", "Browser speech recognition"
        PROVIDER_STT = "PROVIDER_STT", "Server speech-to-text provider"

    answer = models.OneToOneField("interviews.CandidateAnswer", on_delete=models.CASCADE, related_name="transcript")
    text = models.TextField()
    source = models.CharField(max_length=14, choices=Source.choices)
    language = models.CharField(max_length=15, blank=True)
    confidence = models.FloatField(null=True, blank=True)
