import hashlib
import re

from django.conf import settings
from django.db import models

from apps.common.models import PublicIdModel


class RoundType(models.TextChoices):
    RESUME = "RESUME", "Resume-based"
    TECHNICAL = "TECHNICAL", "Technical"
    CODING = "CODING", "Coding / practical"
    HR = "HR", "HR"
    MANAGERIAL = "MANAGERIAL", "Managerial"


def question_hash(text: str) -> str:
    """Stable fingerprint of a question's wording, used for duplicate detection."""
    normalised = re.sub(r"[^a-z0-9 ]+", "", " ".join(text.lower().split()))
    return hashlib.sha1(normalised.encode()).hexdigest()


class QuestionBank(PublicIdModel):
    class QuestionType(models.TextChoices):
        MCQ = "MCQ", "Multiple choice"
        WRITTEN = "WRITTEN", "Written / spoken"
        CODING = "CODING", "Coding"
        TASK = "TASK", "Practical task"

    class Difficulty(models.TextChoices):
        EASY = "EASY", "Easy"
        MEDIUM = "MEDIUM", "Medium"
        HARD = "HARD", "Hard"

    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Written by a person"
        TEMPLATE = "TEMPLATE", "Skill template"
        AI = "AI", "AI generated"
        OFFLINE = "OFFLINE", "Offline template generator"

    class Audience(models.TextChoices):
        ALL = "ALL", "All roles"
        IT = "IT", "IT roles"
        NON_IT = "NON_IT", "Non-IT roles"

    role = models.ForeignKey("job_roles.JobRole", null=True, blank=True, on_delete=models.CASCADE,
                             related_name="questions")  # null = generic question, scoped by `audience`
    audience = models.CharField(max_length=7, choices=Audience.choices, default=Audience.ALL)
    round_type = models.CharField(max_length=10, choices=RoundType.choices, db_index=True)
    question_type = models.CharField(max_length=8, choices=QuestionType.choices, default=QuestionType.WRITTEN)
    difficulty = models.CharField(max_length=6, choices=Difficulty.choices, default=Difficulty.MEDIUM)
    text = models.TextField()
    options = models.JSONField(default=list, blank=True)  # [{"id": "a", "text": "..."}]
    correct_option = models.CharField(max_length=1, blank=True)
    reference_answer = models.TextField(blank=True)
    keywords = models.JSONField(default=list, blank=True)  # key concepts a strong answer covers
    test_cases = models.JSONField(default=list, blank=True)  # [{"input": "", "expected": "", "hidden": bool}]
    starter_code = models.TextField(blank=True)
    language = models.CharField(max_length=20, blank=True)
    skills = models.JSONField(default=list, blank=True)
    time_limit_seconds = models.PositiveIntegerField(default=180)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL)
    text_hash = models.CharField(max_length=40, db_index=True, editable=False)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["round_type", "role", "is_active", "difficulty"])]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.question_type == self.QuestionType.MCQ:
            ids = [o.get("id") for o in (self.options or []) if isinstance(o, dict)]
            if len(ids) < 2 or len(set(ids)) != len(ids):
                raise ValidationError({"options": "A multiple-choice question needs at least two options with unique ids."})
            if self.correct_option not in ids:
                raise ValidationError({"correct_option": "The correct option must be one of the option ids."})
        if self.question_type == self.QuestionType.CODING:
            cases = self.test_cases or []
            if not cases or not all(isinstance(c, dict) and "input" in c and "expected" in c for c in cases):
                raise ValidationError({"test_cases": "A coding question needs test cases with 'input' and 'expected'."})

    def save(self, *args, **kwargs):
        self.text_hash = question_hash(self.text)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.text[:80]
