from datetime import timezone as dt_tz

from django.conf import settings
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.common.audit import log_action
from apps.common.pagination import StandardPagination
from apps.interviews.services import InterviewError
from apps.interviews.views import _api_error

from . import services
from .models import InterviewSession, Recording, SessionFeedback, SessionNote
from .serializers import (ConsentSerializer, CreateSessionSerializer, FeedbackSerializer, NoteSerializer,
                          RescheduleSerializer, RespondSerializer)


def present(session, user):
    mine_is_host = session.recruiter_id == user.pk
    other = session.candidate if mine_is_host else session.recruiter
    me = session.participants.filter(user=user).first()
    room = getattr(session, "room", None)
    return {
        "id": str(session.public_id), "title": session.title, "description": session.description,
        "scheduled_start": session.scheduled_start, "duration_minutes": session.duration_minutes,
        "status": session.status, "your_role": "RECRUITER" if mine_is_host else "CANDIDATE",
        "other_party": other.email, "your_invitation": me.invitation_status if me else None,
        "can_join_now": services.join_window_open(session) and session.status in ("SCHEDULED", "LIVE"),
        "recording": services.recording_status(room) if room else None,
        "candidate_id": str(session.candidate.public_id) if mine_is_host else None,
    }


def _wrap(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except InterviewError as exc:
        raise _api_error(exc.status, exc.message, exc.code)


class SessionBase(APIView):
    permission_classes = [IsAuthenticated]

    def session(self, request, pk):
        s = services.session_for_participant(request.user, pk)
        if s is None:
            raise NotFound()
        return s

    def host_session(self, request, pk):
        s = self.session(request, pk)
        if s.recruiter_id != request.user.pk:
            raise PermissionDenied()
        return s


@extend_schema(tags=["sessions"])
class SessionListCreate(SessionBase):
    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = InterviewSession.objects.filter(
            recruiter=request.user if request.user.role == Role.RECRUITER else None) if request.user.role == Role.RECRUITER \
            else InterviewSession.objects.filter(candidate=request.user)
        if request.user.role == Role.ADMIN:
            raise PermissionDenied()
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("upcoming") in ("1", "true"):
            qs = qs.filter(status__in=["SCHEDULED", "LIVE"], scheduled_start__gte=timezone.now() - services.JOIN_LATE)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs.select_related("recruiter", "candidate", "room"), request)
        return paginator.get_paginated_response([present(s, request.user) for s in page])

    @extend_schema(request=CreateSessionSerializer, responses={201: dict})
    def post(self, request):
        if request.user.role != Role.RECRUITER:
            raise PermissionDenied()
        s = CreateSessionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        session = _wrap(services.create_session, request.user, d["candidate"], title=d["title"],
                        start=d["scheduled_start"], minutes=d["duration_minutes"], description=d["description"],
                        request=request)
        return Response(present(session, request.user), status=201)


@extend_schema(tags=["sessions"], responses={200: dict})
class SessionDetail(SessionBase):
    def get(self, request, pk):
        return Response(present(self.session(request, pk), request.user))


@extend_schema(tags=["sessions"], request=RespondSerializer, responses={200: dict})
class SessionRespond(SessionBase):
    def post(self, request, pk):
        session = self.session(request, pk)
        s = RespondSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        _wrap(services.respond, request.user, session, s.validated_data["accept"], request)
        return Response(present(session, request.user))


@extend_schema(tags=["sessions"], request=RescheduleSerializer, responses={200: dict})
class SessionReschedule(SessionBase):
    def post(self, request, pk):
        session = self.host_session(request, pk)
        s = RescheduleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        _wrap(services.reschedule, request.user, session, s.validated_data["scheduled_start"],
              s.validated_data.get("duration_minutes"), request)
        return Response(present(session, request.user))


@extend_schema(tags=["sessions"], request=None, responses={200: dict})
class SessionCancel(SessionBase):
    def post(self, request, pk):
        session = self.session(request, pk)
        _wrap(services.cancel, request.user, session, request)
        return Response(present(session, request.user))


@extend_schema(tags=["sessions"], request=None, responses={200: dict})
class SessionJoin(SessionBase):
    """Returns a short-lived WebSocket ticket and ICE servers (with time-limited TURN credentials)."""

    def post(self, request, pk):
        return Response(_wrap(services.join, request.user, self.session(request, pk), request))


@extend_schema(tags=["sessions"], request=None, responses={200: dict})
class SessionEnd(SessionBase):
    def post(self, request, pk):
        session = self.host_session(request, pk)
        _wrap(services.end_session, request.user, session, request)
        return Response(present(session, request.user))


@extend_schema(tags=["sessions"], responses={200: dict})
class SessionMessages(SessionBase):
    def get(self, request, pk):
        session = self.session(request, pk)
        room = session.room
        return Response([{"id": str(m.public_id), "sender": "RECRUITER" if m.sender_id == session.recruiter_id else "CANDIDATE",
                          "text": m.text, "at": m.created_at} for m in room.messages.all()[:500]])


@extend_schema(tags=["sessions"], request=NoteSerializer, responses={200: dict})
class SessionNotes(SessionBase):
    """Private interviewer notes: the candidate cannot read or write them (403)."""

    def get(self, request, pk):
        session = self.host_session(request, pk)
        return Response([{"id": str(n.public_id), "text": n.text, "at": n.created_at} for n in session.notes.all()])

    def post(self, request, pk):
        session = self.host_session(request, pk)
        s = NoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        n = SessionNote.objects.create(session=session, author=request.user, text=s.validated_data["text"])
        return Response({"id": str(n.public_id), "text": n.text, "at": n.created_at}, status=201)


@extend_schema(tags=["sessions"], request=FeedbackSerializer, responses={200: dict})
class SessionFeedbackView(SessionBase):
    def get(self, request, pk):
        session = self.host_session(request, pk)
        fb = SessionFeedback.objects.filter(session=session).first()
        return Response(FeedbackSerializer(fb).data if fb else None)

    def put(self, request, pk):
        session = self.host_session(request, pk)
        s = FeedbackSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        SessionFeedback.objects.update_or_create(session=session, defaults={**s.validated_data, "recruiter": request.user})
        log_action(request.user, "session.feedback", session, request)
        return Response(s.validated_data)


@extend_schema(tags=["sessions"], request=ConsentSerializer, responses={200: dict})
class SessionConsent(SessionBase):
    def get(self, request, pk):
        return Response(services.recording_status(self.session(request, pk).room))

    def post(self, request, pk):
        s = ConsentSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(_wrap(services.set_consent, request.user, self.session(request, pk),
                              s.validated_data["granted"], request))


def _rec(r):
    return {"id": str(r.public_id), "size_bytes": r.size_bytes, "duration_seconds": r.duration_seconds,
            "retention_until": r.retention_until, "created_at": r.created_at}


@extend_schema(tags=["sessions"], responses={200: dict},
               request={"multipart/form-data": {"type": "object", "properties": {
                   "file": {"type": "string", "format": "binary"}, "duration_seconds": {"type": "integer"}}}})
class SessionRecordings(SessionBase):
    parser_classes = [MultiPartParser]

    def get(self, request, pk):
        return Response([_rec(r) for r in self.session(request, pk).room.recordings.all()])

    def post(self, request, pk):
        session = self.session(request, pk)
        upload = request.FILES.get("file")
        if upload is None:
            raise _api_error(400, "Send the recording in the 'file' field.", "invalid_recording")
        try:
            duration = int(request.data.get("duration_seconds") or 0)
        except ValueError:
            duration = 0
        return Response(_rec(_wrap(services.store_recording, request.user, session, upload, duration, request)), status=201)


@extend_schema(tags=["sessions"], responses={200: bytes})
class RecordingItem(SessionBase):
    def recording(self, request, pk, rid):
        session = self.session(request, pk)
        try:
            return session, session.room.recordings.get(public_id=rid)
        except Recording.DoesNotExist:
            raise NotFound()

    def get(self, request, pk, rid):
        session, rec = self.recording(request, pk, rid)
        log_action(request.user, "recording.download", rec, request, session=str(session.public_id))
        response = FileResponse(rec.file.open("rb"), content_type="video/webm", as_attachment=True,
                                filename=f"interview-{str(rec.public_id)[:8]}.webm")
        response["Cache-Control"] = "private, no-store"
        return response

    def delete(self, request, pk, rid):
        session, rec = self.recording(request, pk, rid)
        log_action(request.user, "recording.delete", rec, request, session=str(session.public_id))
        rec.file.delete(save=False)
        rec.delete()
        return Response(status=204)


def _ics_escape(text):
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "")
            .replace("\n", "\\n"))


@extend_schema(tags=["sessions"], responses={200: bytes})
class CalendarExport(SessionBase):
    """One-off .ics download of the caller's upcoming interviews (not a subscription feed: it needs a login)."""

    def get(self, request):
        q = {"recruiter": request.user} if request.user.role == Role.RECRUITER else {"candidate": request.user}
        stamp = timezone.now().astimezone(dt_tz.utc).strftime("%Y%m%dT%H%M%SZ")
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//InterviewPro AI//EN", "CALSCALE:GREGORIAN"]
        for s in InterviewSession.objects.filter(status__in=["SCHEDULED", "LIVE"], **q):
            start = s.scheduled_start.astimezone(dt_tz.utc)
            lines += ["BEGIN:VEVENT", f"UID:{s.public_id}@interviewpro", f"DTSTAMP:{stamp}",
                      f"DTSTART:{start:%Y%m%dT%H%M%SZ}", f"DTEND:{services.end_time(s).astimezone(dt_tz.utc):%Y%m%dT%H%M%SZ}",
                      f"SUMMARY:{_ics_escape(s.title)}",
                      f"DESCRIPTION:{_ics_escape('Join: ' + settings.FRONTEND_URL.rstrip('/') + '/sessions/' + str(s.public_id))}",
                      "END:VEVENT"]
        lines.append("END:VCALENDAR")
        response = HttpResponse("\r\n".join(lines) + "\r\n", content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="interviews.ics"'
        return response
