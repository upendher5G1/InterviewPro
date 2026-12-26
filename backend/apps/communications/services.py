"""Human-to-human interview sessions: scheduling, join credentials, consent-gated recording."""
import base64
import hashlib
import hmac
import time
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Role
from apps.applications.models import Application
from apps.common.access import recruiter_company
from apps.common.audit import log_action
from apps.common.ws import issue_ticket
from apps.interviews.services import InterviewError

from .models import (InterviewParticipant, InterviewSession, Recording, RecordingConsent, VideoParticipant,
                     VideoRoom)

JOIN_EARLY = timedelta(minutes=10)
JOIN_LATE = timedelta(minutes=60)  # after the scheduled end
MIN_DURATION, MAX_DURATION = 15, 180


def _notify(user, kind, title, body, target):
    from apps.notifications.services import notify
    notify(user, kind, title, body, target)


def session_for_participant(user, public_id):
    return (InterviewSession.objects.filter(public_id=public_id).filter(Q(recruiter=user) | Q(candidate=user))
            .select_related("recruiter", "candidate").first())


def publish(session, payload):
    def send():
        try:
            async_to_sync(get_channel_layer().group_send)(f"session_{session.public_id}",
                                                          {"type": "session.event", "payload": payload})
        except Exception:
            pass
    transaction.on_commit(send)


def end_time(session):
    return session.scheduled_start + timedelta(minutes=session.duration_minutes)


def join_window_open(session, now=None):
    now = now or timezone.now()
    return session.scheduled_start - JOIN_EARLY <= now <= end_time(session) + JOIN_LATE


def _overlaps(user_field, user, start, minutes, exclude=None):
    end = start + timedelta(minutes=minutes)
    qs = InterviewSession.objects.filter(**{user_field: user}, status__in=["SCHEDULED", "LIVE"],
                                         scheduled_start__lt=end)
    if exclude:
        qs = qs.exclude(pk=exclude.pk)
    return any(end_time(s) > start for s in qs)


@transaction.atomic
def create_session(recruiter, candidate, *, title, start, minutes, description="", request=None):
    company = recruiter_company(recruiter)
    if company is None:
        raise InterviewError("Create your company profile first.", 400, "no_company")
    application = (Application.objects.filter(candidate=candidate, job__company=company)
                   .exclude(status__in=["REJECTED", "WITHDRAWN"]).order_by("-created_at").first())
    if application is None:  # no relationship: the same answer as an unknown candidate
        raise InterviewError("Candidate not found among your applicants.", 404, "candidate_not_found")
    if not MIN_DURATION <= minutes <= MAX_DURATION:
        raise InterviewError(f"Duration must be {MIN_DURATION}-{MAX_DURATION} minutes.", 400, "invalid_duration")
    if start <= timezone.now() + timedelta(minutes=5):
        raise InterviewError("Schedule the interview at least 5 minutes from now.", 400, "invalid_start")
    if _overlaps("recruiter", recruiter, start, minutes) or _overlaps("candidate", candidate, start, minutes):
        raise InterviewError("One of the participants already has an interview at that time.", 409, "time_conflict")
    session = InterviewSession.objects.create(recruiter=recruiter, candidate=candidate, application=application,
                                              title=title, scheduled_start=start, duration_minutes=minutes,
                                              description=description)
    InterviewParticipant.objects.create(session=session, user=recruiter, role="RECRUITER", invitation_status="ACCEPTED",
                                        responded_at=timezone.now())
    InterviewParticipant.objects.create(session=session, user=candidate, role="CANDIDATE")
    VideoRoom.objects.create(session=session)
    log_action(recruiter, "session.create", session, request, candidate=str(candidate.public_id))
    _notify(candidate, "session.invited", "Interview invitation",
            f"{company.name} invited you to '{title}' on {start:%d %b %Y %H:%M} UTC.", session)
    return session


@transaction.atomic
def respond(user, session, accept, request=None):
    if session.candidate_id != user.pk:
        raise InterviewError("Only the invited candidate can respond.", 403, "forbidden")
    if session.status != "SCHEDULED":
        raise InterviewError("This interview can no longer be responded to.", 409, "not_scheduled")
    row = session.participants.get(user=user)
    row.invitation_status = "ACCEPTED" if accept else "DECLINED"
    row.responded_at = timezone.now()
    row.save(update_fields=["invitation_status", "responded_at", "updated_at"])
    _notify(session.recruiter, "session.responded", "Invitation " + ("accepted" if accept else "declined"),
            f"{user.email} {'accepted' if accept else 'declined'} '{session.title}'.", session)
    log_action(user, "session.accept" if accept else "session.decline", session, request)
    return row


@transaction.atomic
def reschedule(user, session, start, minutes=None, request=None):
    if session.recruiter_id != user.pk:
        raise InterviewError("Only the host can reschedule.", 403, "forbidden")
    if session.status != "SCHEDULED":
        raise InterviewError("Only scheduled interviews can be rescheduled.", 409, "not_scheduled")
    minutes = minutes or session.duration_minutes
    if not MIN_DURATION <= minutes <= MAX_DURATION:
        raise InterviewError("Invalid duration.", 400, "invalid_duration")
    if start <= timezone.now() + timedelta(minutes=5):
        raise InterviewError("Schedule the interview at least 5 minutes from now.", 400, "invalid_start")
    if (_overlaps("recruiter", session.recruiter, start, minutes, session)
            or _overlaps("candidate", session.candidate, start, minutes, session)):
        raise InterviewError("One of the participants already has an interview at that time.", 409, "time_conflict")
    session.scheduled_start, session.duration_minutes = start, minutes
    session.save(update_fields=["scheduled_start", "duration_minutes", "updated_at"])
    session.participants.filter(role="CANDIDATE").update(invitation_status="PENDING", responded_at=None)
    log_action(user, "session.reschedule", session, request)
    _notify(session.candidate, "session.rescheduled", "Interview rescheduled",
            f"'{session.title}' moved to {start:%d %b %Y %H:%M} UTC. Please confirm.", session)
    return session


@transaction.atomic
def cancel(user, session, request=None):
    if user.pk not in (session.recruiter_id, session.candidate_id):
        raise InterviewError("Not found.", 404, "not_found")
    if session.status not in ("SCHEDULED", "LIVE"):
        raise InterviewError("This interview is already closed.", 409, "not_open")
    session.status = "CANCELLED"
    session.save(update_fields=["status", "updated_at"])
    VideoRoom.objects.filter(session=session).update(status="ENDED", ended_at=timezone.now())
    other = session.candidate if user.pk == session.recruiter_id else session.recruiter
    _notify(other, "session.cancelled", "Interview cancelled", f"'{session.title}' was cancelled.", session)
    publish(session, {"type": "session.ended", "reason": "cancelled"})
    log_action(user, "session.cancel", session, request)
    return session


def ice_servers(user):
    servers = [{"urls": settings.VIDEO_STUN_URLS}] if settings.VIDEO_STUN_URLS else []
    if settings.VIDEO_TURN_URLS and settings.VIDEO_TURN_SECRET:
        # coturn "use-auth-secret" REST scheme: time-limited username, HMAC-SHA1 credential. No static TURN password.
        username = f"{int(time.time()) + settings.VIDEO_TURN_TTL}:{user.public_id}"
        credential = base64.b64encode(hmac.new(settings.VIDEO_TURN_SECRET.encode(), username.encode(),
                                               hashlib.sha1).digest()).decode()
        servers.append({"urls": settings.VIDEO_TURN_URLS, "username": username, "credential": credential})
    return servers


@transaction.atomic
def join(user, session, request=None):
    if user.pk not in (session.recruiter_id, session.candidate_id):
        raise InterviewError("Not found.", 404, "not_found")
    if session.status in ("CANCELLED", "COMPLETED", "NO_SHOW"):
        raise InterviewError("This interview is closed.", 409, "closed")
    if session.participants.filter(user=user, invitation_status="DECLINED").exists():
        raise InterviewError("You declined this invitation.", 409, "declined")
    if not join_window_open(session):
        raise InterviewError("The room opens 10 minutes before the start time.", 403, "outside_window")
    room = VideoRoom.objects.select_for_update().get(session=session)
    now = timezone.now()
    if room.status == "WAITING":
        room.status, room.started_at = "ACTIVE", now
        room.save(update_fields=["status", "started_at", "updated_at"])
    if session.status == "SCHEDULED":
        session.status = "LIVE"
        session.save(update_fields=["status", "updated_at"])
    vp, _ = VideoParticipant.objects.get_or_create(room=room, user=user)
    vp.joined_at, vp.left_at = now, None
    vp.save(update_fields=["joined_at", "left_at", "updated_at"])
    log_action(user, "session.join", session, request)
    return {"room_id": str(room.public_id), "ws_ticket": issue_ticket(user, f"session:{session.public_id}"),
            "ws_ticket_expires_in": settings.WS_TICKET_TTL, "ice_servers": ice_servers(user),
            "role": "RECRUITER" if user.pk == session.recruiter_id else "CANDIDATE",
            "recording": recording_status(room)}


@transaction.atomic
def end_session(user, session, request=None):
    if session.recruiter_id != user.pk:
        raise InterviewError("Only the host can end the interview.", 403, "forbidden")
    if session.status not in ("LIVE", "SCHEDULED"):
        raise InterviewError("This interview is already closed.", 409, "not_open")
    session.status = "COMPLETED"
    session.save(update_fields=["status", "updated_at"])
    VideoRoom.objects.filter(session=session).update(status="ENDED", ended_at=timezone.now())
    publish(session, {"type": "session.ended", "reason": "completed"})
    log_action(user, "session.end", session, request)
    return session


# ---------------------------------------------------------------- recording
def recording_status(room):
    rows = {c.user_id: c for c in room.consents.all()}
    session = room.session
    people = {"recruiter": session.recruiter_id, "candidate": session.candidate_id}
    consent = {name: bool(rows.get(uid) and rows[uid].granted) for name, uid in people.items()}
    return {"consent": consent, "allowed": all(consent.values()),
            "retention_days": settings.RECORDING_RETENTION_DAYS}


@transaction.atomic
def set_consent(user, session, granted, request=None):
    if user.pk not in (session.recruiter_id, session.candidate_id):
        raise InterviewError("Not found.", 404, "not_found")
    if session.status in ("CANCELLED", "COMPLETED", "NO_SHOW"):
        raise InterviewError("This interview is closed.", 409, "closed")
    room = VideoRoom.objects.get(session=session)
    row, _ = RecordingConsent.objects.get_or_create(room=room, user=user)
    row.granted, row.decided_at = bool(granted), timezone.now()
    row.save(update_fields=["granted", "decided_at", "updated_at"])
    status = recording_status(room)
    publish(session, {"type": "recording.consent", "recording": status})
    log_action(user, "recording.consent_granted" if granted else "recording.consent_withdrawn", session, request)
    return status


MAX_DURATION_SECONDS = 4 * 3600


@transaction.atomic
def store_recording(user, session, upload, duration_seconds, request=None):
    if user.pk not in (session.recruiter_id, session.candidate_id):
        raise InterviewError("Not found.", 404, "not_found")
    room = VideoRoom.objects.get(session=session)
    if not recording_status(room)["allowed"]:  # every participant must currently consent
        raise InterviewError("Recording requires current consent from every participant.", 403, "not_consented")
    if upload.size == 0 or upload.size > settings.RECORDING_MAX_BYTES:
        raise InterviewError("Recording is empty or too large.", 400, "invalid_recording")
    head = upload.read(12)
    upload.seek(0)
    if not (head.startswith(b"\x1a\x45\xdf\xa3") or head[4:8] == b"ftyp"):  # WebM (EBML) or MP4
        raise InterviewError("Unsupported recording format. Upload WebM or MP4.", 400, "invalid_recording")
    rec = Recording.objects.create(
        room=room, uploaded_by=user, file=upload, size_bytes=upload.size,
        duration_seconds=max(0, min(int(duration_seconds or 0), MAX_DURATION_SECONDS)),
        retention_until=timezone.now() + timedelta(days=settings.RECORDING_RETENTION_DAYS))
    log_action(user, "recording.upload", rec, request, session=str(session.public_id))
    return rec
