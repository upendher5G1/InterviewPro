from django.utils.text import slugify

from .models import JobRole, RoleCategory, RoleSkill
from .seed_data import CATEGORY_NAMES, ROLE_DATA


def seed_job_roles() -> dict:
    """Idempotent. Creates what is missing and never overwrites edits an administrator made."""
    created_roles = 0
    for code, roles in ROLE_DATA.items():
        category, _ = RoleCategory.objects.get_or_create(code=code, defaults={"name": CATEGORY_NAMES[code]})
        for name, skills in roles.items():
            role, was_created = JobRole.objects.get_or_create(
                name=name, defaults={"category": category, "slug": slugify(name.replace("/", "-"))})
            created_roles += int(was_created)
            if was_created:
                for index, skill in enumerate(skills):
                    RoleSkill.objects.get_or_create(role=role, name=skill, defaults={"weight": 5 - min(index, 4)})
    return {"roles_created": created_roles}
