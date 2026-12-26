from django.apps import apps

from .models import CandidateProfile


def get_or_create_profile(user) -> CandidateProfile:
    profile, _ = CandidateProfile.objects.get_or_create(user=user)
    return profile


def profile_completeness(profile: CandidateProfile) -> dict:
    """Weighted checklist, returned with the missing items so the UI can tell the user what to add."""
    has_resume = False
    try:
        has_resume = apps.get_model("resumes", "Resume").objects.filter(candidate=profile.user).exists()
    except LookupError:  # pragma: no cover
        pass
    checks = [
        ("phone", "Phone number", 10, bool(profile.phone)),
        ("headline", "Headline", 10, bool(profile.headline)),
        ("summary", "Summary", 15, len(profile.summary.strip()) >= 30),
        ("location", "Location", 5, bool(profile.location)),
        ("skills", "At least 3 skills", 15, len(profile.skills) >= 3),
        ("education", "Education", 15, profile.education.exists()),
        ("experience", "Work experience (or fresher with years = 0)",
         10, profile.experience.exists() or float(profile.years_experience) == 0.0),
        ("links", "A LinkedIn, GitHub or portfolio link", 5,
         bool(profile.linkedin_url or profile.github_url or profile.portfolio_url)),
        ("resume", "Resume uploaded", 15, has_resume),
    ]
    score = sum(weight for _, _, weight, ok in checks if ok)
    return {"percent": score, "missing": [label for _, label, _, ok in checks if not ok]}
