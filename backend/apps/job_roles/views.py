from drf_spectacular.utils import extend_schema
from rest_framework import viewsets

from .models import JobRole
from .serializers import JobRoleSerializer


@extend_schema(tags=["job-roles"])
class JobRoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Roles candidates can pick. Only active roles are listed; administrators manage them under /admin/."""

    serializer_class = JobRoleSerializer
    lookup_field = "public_id"
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    pagination_class = None
    filterset_fields = {"category__code": ["exact"]}

    def get_queryset(self):
        return (JobRole.objects.filter(is_active=True).select_related("category").prefetch_related("skills"))
