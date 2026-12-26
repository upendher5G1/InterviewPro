from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.permissions import IsRecruiter
from apps.applications.models import Application
from apps.applications.serializers import candidate_summary
from apps.candidates.models import CandidateProfile
from apps.candidates.serializers import CandidateProfileSerializer
from apps.common.access import recruiter_company, recruiter_has_relationship
from apps.common.audit import log_action


def visible_candidate_profiles(recruiter):
    """Applicants to the recruiter's company, plus candidates who opted in to be discoverable."""
    company = recruiter_company(recruiter)
    applicant_ids = Application.objects.filter(job__company=company).values("candidate") if company else []
    return CandidateProfile.objects.filter(Q(is_discoverable=True) | Q(user__in=applicant_ids)).select_related("user")


@extend_schema(tags=["recruiter"])
class RecruiterCandidateListView(ListAPIView):
    permission_classes = [IsRecruiter]

    def get_serializer_class(self):  # pragma: no cover - docs only
        return CandidateProfileSerializer

    def list(self, request, *args, **kwargs):
        qs = visible_candidate_profiles(request.user)
        params = request.query_params
        if q := params.get("q"):
            qs = qs.filter(Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
                           | Q(user__email__icontains=q) | Q(headline__icontains=q))
        if location := params.get("location"):
            qs = qs.filter(location__icontains=location)
        if min_exp := params.get("min_experience"):
            try:
                qs = qs.filter(years_experience__gte=float(min_exp))
            except ValueError:
                pass
        skill = (params.get("skill") or "").strip().lower()
        results = [p for p in qs.order_by("-updated_at")[:500]
                   if not skill or any(skill == s.lower() for s in p.skills)]
        page = self.paginate_queryset(results)
        return self.get_paginated_response([{**candidate_summary(p.user), "discoverable": p.is_discoverable}
                                            for p in page])


@extend_schema(tags=["recruiter"])
class RecruiterCandidateDetailView(RetrieveAPIView):
    permission_classes = [IsRecruiter]
    serializer_class = CandidateProfileSerializer

    def retrieve(self, request, public_id=None, *args, **kwargs):
        profile = visible_candidate_profiles(request.user).filter(user__public_id=public_id).first()
        if profile is None:
            raise NotFound()
        log_action(request.user, "recruiter.candidate_viewed", profile.user, request=request)
        data = CandidateProfileSerializer(profile).data
        data.pop("completeness", None)
        return Response({
            "candidate": candidate_summary(profile.user),
            "profile": data,
            "can_view_resume": recruiter_has_relationship(request.user, profile.user),
        })
