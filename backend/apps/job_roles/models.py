from django.db import models

from apps.common.models import PublicIdModel


class RoleCategory(PublicIdModel):
    code = models.CharField(max_length=20, unique=True)  # IT | NON_IT
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "role categories"

    def __str__(self):
        return self.name


class JobRole(PublicIdModel):
    category = models.ForeignKey(RoleCategory, on_delete=models.PROTECT, related_name="roles")
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["category__name", "name"]

    def __str__(self):
        return self.name

    @property
    def is_technical(self):
        return self.category.code == "IT"


class RoleSkill(PublicIdModel):
    role = models.ForeignKey(JobRole, on_delete=models.CASCADE, related_name="skills")
    name = models.CharField(max_length=100)
    is_core = models.BooleanField(default=True)
    weight = models.PositiveSmallIntegerField(default=3)  # 1-5, influences question selection

    class Meta:
        ordering = ["-weight", "name"]
        constraints = [models.UniqueConstraint(fields=["role", "name"], name="unique_skill_per_role")]

    def __str__(self):
        return f"{self.role.name}: {self.name}"
