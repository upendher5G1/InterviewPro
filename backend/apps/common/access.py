"""Object-level access rules shared across apps."""
from django.apps import apps


def recruiter_company(user):
    # Always query: a related object cached on the user instance can be stale within a process.
    RecruiterProfile = apps.get_model("companies", "RecruiterProfile")
    profile = RecruiterProfile.objects.select_related("company").filter(user=user).first()
    return profile.company if profile else None


def recruiter_has_relationship(recruiter, candidate) -> bool:
    """A recruiter may see a candidate's private data only through a real relationship:
    the candidate applied to one of the recruiter's company jobs, or a live session links them."""
    Application = apps.get_model("applications", "Application")
    company = recruiter_company(recruiter)
    if company and Application.objects.filter(candidate=candidate, job__company=company).exists():
        return True
    Session = apps.get_model("communications", "InterviewSession")
    return Session.objects.filter(recruiter=recruiter, candidate=candidate).exists()
