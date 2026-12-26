from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsRecruiter

from .models import RecruiterProfile
from .serializers import CompanySerializer, RecruiterProfileSerializer


def get_recruiter_profile(user) -> RecruiterProfile:
    profile, _ = RecruiterProfile.objects.select_related("company").get_or_create(user=user)
    return profile


@extend_schema(tags=["recruiter"])
class RecruiterProfileView(RetrieveUpdateAPIView):
    serializer_class = RecruiterProfileSerializer
    permission_classes = [IsRecruiter]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return get_recruiter_profile(self.request.user)


@extend_schema(tags=["recruiter"])
class RecruiterCompanyView(APIView):
    """The recruiter's company. A recruiter creates one company; admins can reassign recruiters."""

    permission_classes = [IsRecruiter]
    serializer_class = CompanySerializer

    @extend_schema(responses=CompanySerializer)
    def get(self, request):
        company = get_recruiter_profile(request.user).company
        if company is None:
            raise NotFound("No company is linked to your account yet.")
        return Response(CompanySerializer(company).data)

    @extend_schema(request=CompanySerializer, responses={201: CompanySerializer})
    def post(self, request):
        profile = get_recruiter_profile(request.user)
        if profile.company_id:
            return Response({"detail": "Your account already has a company."}, status=status.HTTP_409_CONFLICT)
        serializer = CompanySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company = serializer.save(created_by=request.user)
        profile.company = company
        profile.save(update_fields=["company"])
        return Response(CompanySerializer(company).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=CompanySerializer, responses=CompanySerializer)
    def patch(self, request):
        company = get_recruiter_profile(request.user).company
        if company is None:
            raise NotFound("No company is linked to your account yet.")
        serializer = CompanySerializer(company, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
