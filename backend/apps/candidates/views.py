from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.generics import RetrieveUpdateAPIView

from apps.accounts.permissions import IsCandidate

from .models import Education, WorkExperience
from .serializers import CandidateProfileSerializer, EducationSerializer, WorkExperienceSerializer
from .services import get_or_create_profile


@extend_schema(tags=["candidates"])
class CandidateProfileView(RetrieveUpdateAPIView):
    serializer_class = CandidateProfileSerializer
    permission_classes = [IsCandidate]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return get_or_create_profile(self.request.user)


class _OwnedByProfile(viewsets.ModelViewSet):
    permission_classes = [IsCandidate]
    lookup_field = "public_id"
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    pagination_class = None

    def get_queryset(self):
        # Scoping the queryset to the caller's profile is the object-level access control: other users' rows 404.
        return self.model.objects.filter(profile=get_or_create_profile(self.request.user))

    def perform_create(self, serializer):
        serializer.save(profile=get_or_create_profile(self.request.user))


@extend_schema(tags=["candidates"])
class EducationViewSet(_OwnedByProfile):
    model = Education
    serializer_class = EducationSerializer


@extend_schema(tags=["candidates"])
class ExperienceViewSet(_OwnedByProfile):
    model = WorkExperience
    serializer_class = WorkExperienceSerializer
