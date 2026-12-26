from django.db.models import Count, Q
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsCandidate
from apps.applications.models import Application
from apps.common.access import recruiter_company, recruiter_has_relationship
from apps.common.audit import log_action
from apps.common.pagination import StandardPagination
from apps.interviews import services as engine
from apps.interviews.models import AttemptRound, CandidateAnswer, InterviewAttempt
from apps.interviews.views import _api_error
from apps.jobs.models import Job

from . import overrides, pdf, reports
from .models import RoundEvaluation


class ReviewerMixin:
    """Recruiters (for candidates they have a real relationship with) and administrators."""
    permission_classes = [IsAuthenticated]

    def check_reviewer(self, request):
        if request.user.role not in (Role.RECRUITER, Role.ADMIN):
            raise PermissionDenied()

    def attempt_for_reviewer(self, request, pk):
        self.check_reviewer(request)
        try:
            attempt = InterviewAttempt.objects.select_related("candidate", "role").get(public_id=pk)
        except InterviewAttempt.DoesNotExist:
            raise NotFound()
        if request.user.role == Role.RECRUITER and not recruiter_has_relationship(request.user, attempt.candidate):
            raise NotFound()  # no relationship: indistinguishable from "does not exist"
        return attempt


def _pdf_response(report, attempt):
    response = HttpResponse(pdf.render_report_pdf(report), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="interview-report-{str(attempt.public_id)[:8]}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


def _own_attempt(request, pk):
    try:
        return InterviewAttempt.objects.select_related("candidate", "role").get(public_id=pk, candidate=request.user)
    except InterviewAttempt.DoesNotExist:
        raise NotFound()


@extend_schema(tags=["reports"], responses={200: dict})
class CandidateReport(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request, pk):
        return Response(reports.build_report(_own_attempt(request, pk)))


@extend_schema(tags=["reports"], responses={200: bytes})
class CandidateReportPDF(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request, pk):
        attempt = _own_attempt(request, pk)
        return _pdf_response(reports.build_report(attempt), attempt)


@extend_schema(tags=["recruiter-interviews"], responses={200: dict})
class RecruiterInterviewList(ReviewerMixin, APIView):
    def get(self, request):
        self.check_reviewer(request)
        qs = InterviewAttempt.objects.select_related("candidate", "role", "final_evaluation")
        if request.user.role == Role.RECRUITER:
            company = recruiter_company(request.user)
            if company is None:
                return Response({"count": 0, "next": None, "previous": None, "results": []})
            applicants = Application.objects.filter(job__company=company).values("candidate")
            qs = qs.filter(candidate__in=applicants)
        for param, field in (("status", "status"), ("role", "role__public_id")):
            if request.query_params.get(param):
                try:
                    qs = qs.filter(**{field: request.query_params[param]})
                except Exception:
                    raise _api_error(400, f"Invalid {param}.", "invalid_filter")
        job = request.query_params.get("job")
        if job:
            qs = qs.filter(candidate__applications__job__public_id=job)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs.order_by("-started_at"), request)
        results = []
        for a in page:
            states = engine.round_states(a)
            final = getattr(a, "final_evaluation", None)
            results.append({"id": str(a.public_id), "candidate": a.candidate.email, "role": a.role.name,
                            "status": a.status, "started_at": a.started_at, "completed_at": a.completed_at,
                            "overall_score": float(final.overall_score) if final else None,
                            "rounds": [{"round_number": s["round_number"], "state": s["state"],
                                        "best_score": s["best_score"]} for s in states]})
        return paginator.get_paginated_response(results)


@extend_schema(tags=["recruiter-interviews"], responses={200: dict})
class RecruiterReport(ReviewerMixin, APIView):
    def get(self, request, pk):
        attempt = self.attempt_for_reviewer(request, pk)
        log_action(request.user, "report.view", attempt, request)
        return Response(reports.build_report(attempt, for_recruiter=True))


@extend_schema(tags=["recruiter-interviews"], responses={200: bytes})
class RecruiterReportPDF(ReviewerMixin, APIView):
    def get(self, request, pk):
        attempt = self.attempt_for_reviewer(request, pk)
        log_action(request.user, "report.download", attempt, request)
        return _pdf_response(reports.build_report(attempt, for_recruiter=True), attempt)


class OverrideSerializer(serializers.Serializer):
    score = serializers.FloatField(min_value=0, max_value=100)
    reason = serializers.CharField(max_length=500)


@extend_schema(tags=["recruiter-interviews"], responses={200: dict})
class AnswerOverride(ReviewerMixin, APIView):
    """POST sets a reviewer score for one answer; DELETE removes it. Both are audited."""

    def answer_for_reviewer(self, request, pk):
        self.check_reviewer(request)
        try:
            answer = CandidateAnswer.objects.select_related(
                "attempt_question__attempt_round__attempt__candidate").get(public_id=pk)
        except CandidateAnswer.DoesNotExist:
            raise NotFound()
        candidate = answer.attempt_question.attempt_round.attempt.candidate
        if request.user.role == Role.RECRUITER and not recruiter_has_relationship(request.user, candidate):
            raise NotFound()
        return answer

    @extend_schema(request=OverrideSerializer)
    def post(self, request, pk):
        answer = self.answer_for_reviewer(request, pk)
        s = OverrideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            return Response(overrides.apply_override(answer, request.user, s.validated_data["score"],
                                                     s.validated_data["reason"], request))
        except engine.InterviewError as exc:
            raise _api_error(exc.status, exc.message, exc.code)

    @extend_schema(request=None)
    def delete(self, request, pk):
        answer = self.answer_for_reviewer(request, pk)
        if answer.override_score is None:
            raise _api_error(409, "There is no override to remove.", "no_override")
        try:
            return Response(overrides.apply_override(answer, request.user, None, "", request, clear=True))
        except engine.InterviewError as exc:
            raise _api_error(exc.status, exc.message, exc.code)


@extend_schema(tags=["candidates"], responses={200: dict})
class CandidateDashboard(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):
        from apps.candidates.services import get_or_create_profile, profile_completeness
        from apps.interviews import presenters
        from apps.resumes.services import usable_primary_resume
        user = request.user
        completeness = profile_completeness(get_or_create_profile(user))
        resume = usable_primary_resume(user)
        apps_by_status = dict(Application.objects.filter(candidate=user).values_list("status").annotate(n=Count("id")))
        attempts = InterviewAttempt.objects.filter(candidate=user).select_related("role", "role__category")
        active = [presenters.attempt_detail(a) for a in attempts.filter(status="IN_PROGRESS")]
        evals = (RoundEvaluation.objects.filter(attempt_round__attempt__candidate=user)
                 .select_related("attempt_round__attempt__role").order_by("-created_at"))
        recent = [{"role": e.attempt_round.attempt.role.name, "round_number": e.attempt_round.round_number,
                   "title": e.attempt_round.title, "score": float(e.score), "passed": e.passed, "date": e.created_at}
                  for e in evals[:5]]
        topics = []
        for e in evals[:10]:
            topics += e.recommended_topics
        steps = []
        if resume is None:
            steps.append("Upload your resume. It is required before you can start an interview.")
        if completeness["percent"] < 80:
            steps.append("Complete your profile: " + ", ".join(completeness["missing"][:3]) + ".")
        if resume is not None and not active:
            steps.append("Start an interview for the role you are preparing for.")
        for a in active:
            nxt = next((r for r in a["rounds"] if r["state"] in ("IN_PROGRESS", "AVAILABLE", "FAILED")), None)
            if nxt:
                verb = {"IN_PROGRESS": "Continue", "AVAILABLE": "Start", "FAILED": "Retry"}[nxt["state"]]
                steps.append(f"{verb} round {nxt['round_number']} ({nxt['title']}) for {a['role']['name']}.")
        return Response({
            "profile": completeness,
            "resume": {"ready_for_interviews": resume is not None,
                       "count": user.resumes.count()},
            "applications": {"total": sum(apps_by_status.values()), "by_status": apps_by_status},
            "interviews": {"active": active, "total_attempts": attempts.count(),
                           "completed": attempts.filter(status="COMPLETED").count(),
                           "rounds_passed": AttemptRound.objects.filter(attempt__candidate=user, state="PASSED").count()},
            "recent_results": recent, "weak_topics": list(dict.fromkeys(topics))[:8], "next_steps": steps,
        })


@extend_schema(tags=["recruiter"], responses={200: dict})
class RecruiterDashboard(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != Role.RECRUITER:
            raise PermissionDenied()
        company = recruiter_company(request.user)
        if company is None:
            return Response({"company": None, "next_steps": ["Create your company profile to start posting jobs."]})
        jobs = Job.objects.filter(company=company)
        apps_qs = Application.objects.filter(job__company=company)
        applicants = apps_qs.values("candidate")
        recent_apps = apps_qs.select_related("candidate", "job").order_by("-created_at")[:5]
        interviews = InterviewAttempt.objects.filter(candidate__in=applicants)
        completed = (interviews.filter(status="COMPLETED").select_related("candidate", "role", "final_evaluation")
                     .order_by("-completed_at")[:5])
        return Response({
            "company": {"id": str(company.public_id), "name": company.name},
            "jobs": dict(jobs.values_list("status").annotate(n=Count("id"))),
            "applications": {"total": apps_qs.count(), "by_status": dict(apps_qs.values_list("status").annotate(n=Count("id")))},
            "interviews": {"in_progress": interviews.filter(status="IN_PROGRESS").count(),
                           "completed": interviews.filter(status="COMPLETED").count()},
            "recent_applications": [{"id": str(a.public_id), "candidate": a.candidate.email, "job": a.job.title,
                                     "status": a.status, "applied_at": a.created_at} for a in recent_apps],
            "recent_completed_interviews": [{"id": str(a.public_id), "candidate": a.candidate.email, "role": a.role.name,
                                             "overall_score": float(a.final_evaluation.overall_score)
                                             if hasattr(a, "final_evaluation") else None,
                                             "completed_at": a.completed_at} for a in completed],
        })
