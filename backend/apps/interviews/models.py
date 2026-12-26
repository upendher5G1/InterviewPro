from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.common.models import PublicIdModel
from apps.question_bank.models import QuestionBank, RoundType

ROUND_RANGES = {1: (5, 10), 2: (10, 20), 3: (5, 10), 4: (10, 25), 5: (10, 20)}
ROUND_TYPES = {1: RoundType.RESUME, 2: RoundType.TECHNICAL, 3: RoundType.CODING, 4: RoundType.HR, 5: RoundType.MANAGERIAL}
ROUND_TITLES = {1: "Resume-based interview", 2: "Technical interview", 3: "Coding / practical assessment",
                4: "HR interview", 5: "Managerial interview"}


class InterviewTemplate(PublicIdModel):
    """Configuration of the five rounds. A template with role=None is the platform default."""

    role = models.ForeignKey("job_roles.JobRole", null=True, blank=True, on_delete=models.CASCADE,
                             related_name="templates")
    name = models.CharField(max_length=150)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    history_window = models.PositiveSmallIntegerField(default=5)  # avoid questions from the last N tries of a round
    default_passing_score = models.PositiveSmallIntegerField(default=70)

    class Meta:
        ordering = ["-is_default", "name"]

    def __str__(self):
        return self.name


class InterviewRound(PublicIdModel):
    template = models.ForeignKey(InterviewTemplate, on_delete=models.CASCADE, related_name="rounds")
    round_number = models.PositiveSmallIntegerField()
    round_type = models.CharField(max_length=10, choices=RoundType.choices)
    title = models.CharField(max_length=120)
    question_count = models.PositiveSmallIntegerField()
    passing_score = models.PositiveSmallIntegerField(default=70)
    time_limit_seconds = models.PositiveIntegerField(default=240)  # default per question; bank value can be lower
    weights = models.JSONField(default=dict, blank=True)  # evaluation dimension weights
    follow_ups_max = models.PositiveSmallIntegerField(default=2)

    class Meta:
        ordering = ["template", "round_number"]
        constraints = [
            models.UniqueConstraint(fields=["template", "round_number"], name="one_round_number_per_template"),
            models.CheckConstraint(condition=Q(round_number__gte=1, round_number__lte=5), name="round_number_1_to_5"),
            models.CheckConstraint(condition=Q(passing_score__lte=100), name="passing_score_max_100"),
        ]

    def clean(self):
        low, high = ROUND_RANGES.get(self.round_number, (1, 50))
        if not low <= (self.question_count or 0) <= high:
            raise ValidationError({"question_count": f"Round {self.round_number} allows {low}-{high} questions."})
        if self.round_type != ROUND_TYPES.get(self.round_number):
            raise ValidationError({"round_type": "Round type does not match the round number."})

    def save(self, *args, **kwargs):
        self.full_clean(exclude=["template"])
        super().save(*args, **kwargs)


class InterviewAttempt(PublicIdModel):
    """One candidate's run through the five rounds for one role."""

    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        ABANDONED = "ABANDONED", "Ended early"

    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interview_attempts")
    role = models.ForeignKey("job_roles.JobRole", on_delete=models.PROTECT, related_name="attempts")
    template = models.ForeignKey(InterviewTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    resume = models.ForeignKey("resumes.Resume", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    resume_text = models.TextField(blank=True)  # snapshot: later resume edits never change an old interview
    experience_level = models.CharField(max_length=10, default="FRESHER")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    config = models.JSONField(default=dict)  # snapshot of the template's rounds at start time
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(fields=["candidate", "role"], condition=Q(status="IN_PROGRESS"),
                                    name="one_active_attempt_per_candidate_role"),
        ]
        indexes = [models.Index(fields=["candidate", "role", "status"])]


class AttemptRound(PublicIdModel):
    """One try at one round. A failed round gets a new row on retry; every try is kept."""

    class State(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"

    attempt = models.ForeignKey(InterviewAttempt, on_delete=models.CASCADE, related_name="rounds")
    round_number = models.PositiveSmallIntegerField()
    try_number = models.PositiveSmallIntegerField(default=1)
    round_type = models.CharField(max_length=10, choices=RoundType.choices)
    title = models.CharField(max_length=120)
    state = models.CharField(max_length=12, choices=State.choices, default=State.IN_PROGRESS)
    passing_score = models.PositiveSmallIntegerField()  # snapshot
    weights = models.JSONField(default=dict)  # snapshot
    follow_ups_max = models.PositiveSmallIntegerField(default=0)
    question_count = models.PositiveSmallIntegerField()
    score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    ended_early = models.BooleanField(default=False)

    class Meta:
        ordering = ["attempt", "round_number", "try_number"]
        constraints = [
            models.UniqueConstraint(fields=["attempt", "round_number", "try_number"], name="unique_try_per_round"),
            models.UniqueConstraint(fields=["attempt", "round_number"], condition=Q(state="IN_PROGRESS"),
                                    name="one_in_progress_try_per_round"),
        ]


class AttemptQuestion(PublicIdModel):
    """Immutable snapshot of a question as it was asked. Editing the bank never changes past interviews."""

    attempt_round = models.ForeignKey(AttemptRound, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveSmallIntegerField()
    bank_question = models.ForeignKey(QuestionBank, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    text_hash = models.CharField(max_length=40, db_index=True)
    source = models.CharField(max_length=10, default="MANUAL")
    question_type = models.CharField(max_length=8)
    difficulty = models.CharField(max_length=6)
    text = models.TextField()
    options = models.JSONField(default=list, blank=True)
    correct_option = models.CharField(max_length=1, blank=True)
    reference_answer = models.TextField(blank=True)
    keywords = models.JSONField(default=list, blank=True)
    test_cases = models.JSONField(default=list, blank=True)
    starter_code = models.TextField(blank=True)
    language = models.CharField(max_length=20, blank=True)
    skills = models.JSONField(default=list, blank=True)
    time_limit_seconds = models.PositiveIntegerField(default=180)
    is_follow_up = models.BooleanField(default=False)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="follow_ups")
    presented_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["attempt_round", "order"]
        constraints = [models.UniqueConstraint(fields=["attempt_round", "order"], name="unique_order_in_round")]


class CandidateAnswer(PublicIdModel):
    class Status(models.TextChoices):
        EVALUATED = "EVALUATED", "Evaluated"
        PENDING = "PENDING", "Pending"

    class InputMode(models.TextChoices):
        TEXT = "TEXT", "Typed"
        VOICE = "VOICE", "Voice (transcribed)"

    attempt_question = models.OneToOneField(AttemptQuestion, on_delete=models.CASCADE, related_name="answer")
    answer_text = models.TextField(blank=True)
    selected_option = models.CharField(max_length=1, blank=True)
    code = models.TextField(blank=True)
    language = models.CharField(max_length=20, blank=True)
    input_mode = models.CharField(max_length=5, choices=InputMode.choices, default=InputMode.TEXT)
    skipped = models.BooleanField(default=False)
    timed_out = models.BooleanField(default=False)
    time_taken_seconds = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    evaluation = models.JSONField(default=dict, blank=True)
    evaluator = models.CharField(max_length=100, blank=True)
    override_score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    override_reason = models.CharField(max_length=500, blank=True)
    overridden_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="+")
    overridden_at = models.DateTimeField(null=True, blank=True)

    @property
    def final_score(self):
        return self.override_score if self.override_score is not None else self.score


class QuestionAttemptHistory(models.Model):
    """Which questions a candidate has been asked, used to avoid repeats across recent tries."""

    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    role = models.ForeignKey("job_roles.JobRole", on_delete=models.CASCADE, related_name="+")
    round_number = models.PositiveSmallIntegerField()
    attempt_round = models.ForeignKey(AttemptRound, on_delete=models.CASCADE, related_name="history")
    question = models.ForeignKey(QuestionBank, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    text_hash = models.CharField(max_length=40)
    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["candidate", "role", "round_number", "used_at"])]
