import re

from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import Role
from apps.accounts.permissions import IsCandidate
from apps.applications.models import Application
from apps.common.access import recruiter_company
from apps.common.audit import log_action

from .models import Resume
from .serializers import ResumeSerializer, ResumeUploadSerializer
from .services import ResumeError, create_resume


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._ -]", "_", name)[:120] or "resume"


@extend_schema(tags=["resumes"])
class ResumeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Candidates manage their own resumes. Recruiters can open (never list) resumes of candidates who applied
    to their company or are linked through a live session. Administrators can read all."""

    serializer_class = ResumeSerializer
    lookup_field = "public_id"
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    parser_classes = [MultiPartParser, FormParser]
    pagination_class = None
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def get_permissions(self):
        if self.action in {"create", "list", "destroy", "set_primary"}:
            return [IsCandidate()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = Resume.objects.select_related("candidate")
        if user.role == Role.CANDIDATE:
            return qs.filter(candidate=user)
        if user.role == Role.RECRUITER:
            company = recruiter_company(user)
            related = Q(candidate__sessions_attended__recruiter=user)
            if company:
                related |= Q(candidate__applications__job__company=company)
            return qs.filter(related).distinct()
        return qs

    @extend_schema(request={"multipart/form-data": ResumeUploadSerializer}, responses={201: ResumeSerializer})
    def create(self, request, *args, **kwargs):
        upload = ResumeUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        try:
            resume = create_resume(request.user, upload.validated_data["file"])
        except ResumeError as exc:
            return Response({"detail": exc.message}, status=exc.status)
        log_action(request.user, "resume.uploaded", resume, request=request, status=resume.status)
        return Response(ResumeSerializer(resume).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        was_primary = instance.is_primary
        candidate = instance.candidate
        with transaction.atomic():
            instance.delete()
            if was_primary:
                nxt = candidate.resumes.order_by("-created_at").first()
                if nxt:
                    nxt.is_primary = True
                    nxt.save(update_fields=["is_primary"])
        log_action(candidate, "resume.deleted", None, resume=str(instance.public_id))

    @extend_schema(request=None, responses=ResumeSerializer)
    @action(detail=True, methods=["post"], url_path="set-primary")
    def set_primary(self, request, public_id=None):
        resume = self.get_object()
        with transaction.atomic():
            request.user.resumes.exclude(pk=resume.pk).update(is_primary=False)
            resume.is_primary = True
            resume.save(update_fields=["is_primary"])
        return Response(ResumeSerializer(resume).data)

    @extend_schema(responses={200: {"type": "object", "properties": {"text": {"type": "string"}}}})
    @action(detail=True, methods=["get"])
    def preview(self, request, public_id=None):
        resume = self.get_object()
        self._audit_view(request, resume, "preview")
        return Response({"id": str(resume.public_id), "name": resume.original_name, "text": resume.extracted_text})

    @extend_schema(responses={200: {"type": "string", "format": "binary"}})
    @action(detail=True, methods=["get"])
    def download(self, request, public_id=None):
        resume = self.get_object()
        self._audit_view(request, resume, "download")
        try:
            handle = resume.file.open("rb")
        except FileNotFoundError as exc:
            raise NotFound("The stored file is missing.") from exc
        response = FileResponse(handle, as_attachment=True, filename=_safe_filename(resume.original_name),
                                content_type=resume.content_type)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response

    @staticmethod
    def _audit_view(request, resume, kind):
        if request.user != resume.candidate:
            log_action(request.user, f"resume.{kind}", resume, request=request, candidate=resume.candidate.email)
