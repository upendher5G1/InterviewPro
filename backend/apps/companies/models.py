from django.conf import settings
from django.db import models

from apps.common.models import PublicIdModel


class Company(PublicIdModel):
    class Size(models.TextChoices):
        S1_10 = "1-10", "1-10"
        S11_50 = "11-50", "11-50"
        S51_200 = "51-200", "51-200"
        S201_1000 = "201-1000", "201-1000"
        S1000P = "1000+", "1000+"

    name = models.CharField(max_length=200)
    website = models.URLField(blank=True)
    industry = models.CharField(max_length=100, blank=True)
    size = models.CharField(max_length=20, choices=Size.choices, blank=True)
    location = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="companies_created")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class RecruiterProfile(PublicIdModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recruiter_profile")
    company = models.ForeignKey(Company, null=True, blank=True, on_delete=models.SET_NULL, related_name="recruiters")
    job_title = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    bio = models.TextField(blank=True)

    def __str__(self):
        return f"Recruiter {self.user.email}"
