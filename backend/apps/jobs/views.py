from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.common.access import recruiter_company

from .models import Job
from .serializers import JobSerializer


class JobPermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        if user.role == Role.RECRUITER:
            return True
        return user.role == Role.ADMIN and view.action in {"update", "partial_update", "destroy"}


@extend_schema(tags=["jobs"])
class JobViewSet(viewsets.ModelViewSet):
    """Candidates browse open jobs; recruiters manage their own company's jobs; admins manage all."""

    serializer_class = JobSerializer
    permission_classes = [IsAuthenticated, JobPermission]
    lookup_field = "public_id"
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_fields = {"employment_type": ["exact"], "status": ["exact"], "role__public_id": ["exact"]}

    def get_queryset(self):
        user = self.request.user
        qs = Job.objects.select_related("company", "role").prefetch_related("skills")
        if user.role == Role.CANDIDATE:
            qs = qs.filter(status=Job.Status.OPEN, company__is_active=True)
        elif user.role == Role.RECRUITER:
            company = recruiter_company(user)
            qs = qs.filter(company=company) if company else qs.none()
        params = self.request.query_params
        if q := params.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(company__name__icontains=q)
                           | Q(skills__name__icontains=q)).distinct()
        if location := params.get("location"):
            qs = qs.filter(location__icontains=location)
        return qs

    def perform_create(self, serializer):
        company = recruiter_company(self.request.user)
        if company is None:
            raise ValidationError({"detail": "Create your company profile before posting jobs."})
        serializer.save(company=company, posted_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        job = self.get_object()
        if job.applications.exists():
            return Response({"detail": "This job has applications. Close it instead of deleting it."},
                            status=status.HTTP_409_CONFLICT)
        return super().destroy(request, *args, **kwargs)
