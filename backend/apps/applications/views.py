from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions import IsCandidate
from apps.common.access import recruiter_company
from apps.common.audit import log_action

from .models import Application
from .serializers import ApplicationSerializer, RecruiterApplicationUpdateSerializer


@extend_schema(tags=["applications"])
class ApplicationViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                         mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = ApplicationSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "public_id"
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = {"status": ["exact"], "job__public_id": ["exact"]}

    def get_queryset(self):
        user = self.request.user
        qs = Application.objects.select_related("job", "job__company", "candidate", "resume")
        if user.role == Role.CANDIDATE:
            return qs.filter(candidate=user)
        if user.role == Role.RECRUITER:
            company = recruiter_company(user)
            qs = qs.filter(job__company=company) if company else qs.none()
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(candidate__email__icontains=q) | Q(candidate__first_name__icontains=q)
                           | Q(candidate__last_name__icontains=q))
        return qs

    def get_permissions(self):
        if self.action == "create" or self.action == "withdraw":
            return [IsCandidate()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.validated_data["job"]
        if Application.objects.filter(candidate=request.user, job=job).exists():
            return Response({"detail": "You have already applied to this job."}, status=status.HTTP_409_CONFLICT)
        resume = request.user.resumes.filter(is_primary=True).first()
        application = serializer.save(candidate=request.user, resume=resume)
        log_action(request.user, "application.created", application, request=request)
        self._notify_recruiters(application)
        return Response(self.get_serializer(application).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        if request.user.role != Role.RECRUITER:
            return Response({"detail": "Only recruiters can update applications."}, status=status.HTTP_403_FORBIDDEN)
        application = self.get_object()  # scoped to the recruiter's company: other companies get 404
        data = RecruiterApplicationUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        self._apply_update(application, data.validated_data, request)
        return Response(self.get_serializer(application).data)

    def _apply_update(self, application, data, request):
        if application.status == Application.Status.WITHDRAWN:
            raise ValidationError({"detail": "The candidate withdrew this application."})
        changed = False
        if "recruiter_notes" in data:
            application.recruiter_notes = data["recruiter_notes"]
        new_status = data.get("status")
        if new_status and new_status != application.status:
            application.status = new_status
            application.status_changed_at = timezone.now()
            changed = True
        application.save()
        if changed:
            log_action(request.user, f"application.{new_status.lower()}", application, request=request)
            self._notify_candidate(application)

    def _transition(self, request, new_status):
        if request.user.role != Role.RECRUITER:
            return Response({"detail": "Only recruiters can do this."}, status=status.HTTP_403_FORBIDDEN)
        application = self.get_object()
        self._apply_update(application, {"status": new_status}, request)
        return Response(self.get_serializer(application).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def shortlist(self, request, public_id=None):
        return self._transition(request, Application.Status.SHORTLISTED)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def reject(self, request, public_id=None):
        return self._transition(request, Application.Status.REJECTED)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def withdraw(self, request, public_id=None):
        application = self.get_object()
        if application.status in (Application.Status.REJECTED, Application.Status.WITHDRAWN):
            raise ValidationError({"detail": "This application can no longer be withdrawn."})
        application.status = Application.Status.WITHDRAWN
        application.status_changed_at = timezone.now()
        application.save()
        return Response(self.get_serializer(application).data)

    # Notification hooks are filled in by the notifications module (imported lazily to avoid a hard dependency).
    def _notify_candidate(self, application):
        try:
            from apps.notifications.services import notify
        except ImportError:  # pragma: no cover
            return
        label = {"SHORTLISTED": "shortlisted", "REJECTED": "not progressed", "APPLIED": "moved back to applied"}
        notify(application.candidate, "application.status", f"Application update: {application.job.title}",
               f"Your application for {application.job.title} at {application.job.company.name} was "
               f"{label.get(application.status, application.status.lower())}.", {"application": str(application.public_id)})

    def _notify_recruiters(self, application):
        try:
            from apps.notifications.services import notify
        except ImportError:  # pragma: no cover
            return
        poster = application.job.posted_by
        if poster:
            notify(poster, "application.new", f"New application: {application.job.title}",
                   f"{application.candidate.email} applied.", {"application": str(application.public_id)})
