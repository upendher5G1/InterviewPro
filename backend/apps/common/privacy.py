"""Data-subject endpoints: export my data, delete my account."""
import hashlib

from django.contrib.auth.password_validation import validate_password  # noqa: F401  (kept for symmetry with accounts)
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.common.audit import log_action
from apps.interviews.views import _api_error


@extend_schema(tags=["privacy"], responses={200: dict})
class ExportMyData(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.applications.models import Application
        from apps.communications.models import InterviewSession
        from apps.interviews.models import InterviewAttempt
        from apps.notifications.models import Notification
        u = request.user
        data = {"account": {"id": str(u.public_id), "email": u.email, "role": u.role, "joined": u.date_joined,
                            "email_verified": u.is_email_verified}}
        profile = getattr(u, "candidate_profile", None)
        if profile:
            data["profile"] = {"headline": profile.headline, "summary": profile.summary, "phone": profile.phone,
                               "location": profile.location, "years_experience": str(profile.years_experience),
                               "skills": profile.skills, "links": [profile.linkedin_url, profile.github_url,
                                                                    profile.portfolio_url],
                               "education": [{"institution": e.institution, "degree": e.degree} for e in profile.education.all()]
                               if hasattr(profile, "education") else []}
        data["resumes"] = [{"id": str(r.public_id), "file": r.original_name, "uploaded": r.created_at,
                            "is_primary": r.is_primary} for r in u.resumes.all()]
        data["applications"] = [{"job": a.job.title, "company": a.job.company.name, "status": a.status, "applied": a.created_at}
                                for a in Application.objects.filter(candidate=u).select_related("job", "job__company")]
        data["interviews"] = [{"id": str(a.public_id), "role": a.role.name, "status": a.status, "started": a.started_at,
                               "overall_score": float(a.final_evaluation.overall_score) if hasattr(a, "final_evaluation") else None}
                              for a in InterviewAttempt.objects.filter(candidate=u).select_related("role")]
        data["live_sessions"] = [{"id": str(s.public_id), "title": s.title, "start": s.scheduled_start, "status": s.status}
                                 for s in InterviewSession.objects.filter(candidate=u) | InterviewSession.objects.filter(recruiter=u)]
        data["notifications"] = Notification.objects.filter(user=u).count()
        log_action(u, "account.export", u, request)
        response = Response(data)
        response["Content-Disposition"] = 'attachment; filename="my-data.json"'
        response["Cache-Control"] = "private, no-store"
        return response


class DeleteSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
    confirm = serializers.CharField(write_only=True)


@extend_schema(tags=["privacy"], request=DeleteSerializer, responses={200: dict})
class DeleteMyAccount(APIView):
    """Permanently deletes the account and everything it owns (resumes and their files, interviews, answers,
    recordings, notifications). Audit entries are kept but reference only a hash of the e-mail address."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = DeleteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        if s.validated_data["confirm"] != "DELETE":
            raise _api_error(400, "Type DELETE to confirm.", "confirmation_required")
        if not user.check_password(s.validated_data["password"]):
            raise _api_error(400, "Password is incorrect.", "invalid_password")
        if user.role == Role.ADMIN and not User.objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=user.pk).exists():
            raise _api_error(409, "You are the only administrator. Promote another administrator first.", "last_admin")
        digest = hashlib.sha256(user.email.lower().encode()).hexdigest()[:16]
        log_action(None, "account.deleted", None, request, user=str(user.public_id), email_sha256=digest, role=user.role)
        user.delete()
        return Response({"deleted": True})
