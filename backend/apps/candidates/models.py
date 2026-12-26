from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.common.models import PublicIdModel


class CandidateProfile(PublicIdModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="candidate_profile")
    phone = models.CharField(max_length=30, blank=True)
    headline = models.CharField(max_length=160, blank=True)
    summary = models.TextField(blank=True)
    location = models.CharField(max_length=150, blank=True)
    years_experience = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal("0.0"))
    skills = models.JSONField(default=list, blank=True)
    linkedin_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    # Opt-in: recruiters can find this profile in candidate search only when the candidate allows it.
    is_discoverable = models.BooleanField(default=False)

    def __str__(self):
        return f"Candidate {self.user.email}"

    @property
    def experience_level(self):
        years = float(self.years_experience)
        if years < 1:
            return "FRESHER"
        if years < 3:
            return "JUNIOR"
        if years < 6:
            return "MID"
        return "SENIOR"


class Education(PublicIdModel):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="education")
    institution = models.CharField(max_length=200)
    degree = models.CharField(max_length=150)
    field_of_study = models.CharField(max_length=150, blank=True)
    start_year = models.PositiveSmallIntegerField(null=True, blank=True)
    end_year = models.PositiveSmallIntegerField(null=True, blank=True)
    grade = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["-end_year", "-start_year", "id"]


class WorkExperience(PublicIdModel):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="experience")
    company_name = models.CharField(max_length=200)
    title = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date", "id"]
