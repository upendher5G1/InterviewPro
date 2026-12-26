from django.db import models

from apps.common.models import PublicIdModel


class EvaluationMetric(PublicIdModel):
    """One scored dimension of one answer (technical correctness, clarity, ...)."""

    answer = models.ForeignKey("interviews.CandidateAnswer", on_delete=models.CASCADE, related_name="metrics")
    dimension = models.CharField(max_length=40)
    score = models.DecimalField(max_digits=5, decimal_places=1)
    weight = models.DecimalField(max_digits=4, decimal_places=2, default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["answer", "dimension"], name="one_metric_per_dimension")]


class RoundEvaluation(PublicIdModel):
    attempt_round = models.OneToOneField("interviews.AttemptRound", on_delete=models.CASCADE, related_name="evaluation")
    score = models.DecimalField(max_digits=5, decimal_places=1)
    passed = models.BooleanField()
    summary = models.TextField(blank=True)
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    recommended_topics = models.JSONField(default=list)
    dimension_scores = models.JSONField(default=dict)
    evaluator = models.CharField(max_length=100, blank=True)


class FinalEvaluation(PublicIdModel):
    attempt = models.OneToOneField("interviews.InterviewAttempt", on_delete=models.CASCADE, related_name="final_evaluation")
    overall_score = models.DecimalField(max_digits=5, decimal_places=1)
    passed = models.BooleanField()
    round_scores = models.JSONField(default=dict)
    summary = models.TextField(blank=True)
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    areas_to_improve = models.JSONField(default=list)
    recommended_topics = models.JSONField(default=list)
    evaluator = models.CharField(max_length=100, blank=True)
