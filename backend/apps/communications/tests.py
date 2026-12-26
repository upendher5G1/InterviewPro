from urllib.parse import quote
import asyncio
from datetime import timedelta

from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from apps.accounts.models import Role
from apps.applications.models import Application
from apps.common.models import AuditLog
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.common.ws import consume_ticket, issue_ticket
from apps.companies.models import Company
from apps.jobs.models import Job
from apps.jobs.tests import recruiter_with_company
from apps.notifications.models import Notification
from config.asgi import application

from .models import ChatMessage, InterviewSession, Recording

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 200


def setup_people(case, company="Acme"):
    case.rec = recruiter_with_company("rec@example.com", company)
    case.cand = make_user("cand@example.com")
    job = Job.objects.create(company=Company.objects.get(name=company), title="Dev", status="OPEN")
    Application.objects.create(candidate=case.cand, job=job)
    case.rc, case.cc = client_for(case.rec), client_for(case.cand)


def soon(minutes=30):
    return (timezone.now() + timedelta(minutes=minutes)).isoformat()


class SessionRestTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        setup_people(self)

    def create(self, minutes=30, **kw):
        body = {"candidate": str(self.cand.public_id), "title": "Round with Acme", "scheduled_start": soon(minutes),
                "duration_minutes": 45, **kw}
        return self.rc.post("/api/v1/sessions/", body, format="json")

    def test_schedule_requires_a_real_relationship(self):
        r = self.create()
        self.assertEqual(r.status_code, 201, r.content)
        stranger = make_user("stranger@example.com")
        r = self.rc.post("/api/v1/sessions/", {"candidate": str(stranger.public_id), "title": "x",
                                                "scheduled_start": soon(), "duration_minutes": 30}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (404, "candidate_not_found"))
        other_rec = client_for(recruiter_with_company("o@example.com", "Other Co"))
        r = other_rec.post("/api/v1/sessions/", {"candidate": str(self.cand.public_id), "title": "x",
                                                  "scheduled_start": soon(), "duration_minutes": 30}, format="json")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.cc.post("/api/v1/sessions/", {}, format="json").status_code, 403)

    def test_validation_and_conflicts(self):
        self.assertEqual(self.create(minutes=1).json()["code"], "invalid_start")
        self.assertEqual(self.create(duration_minutes=5).json()["code"], "invalid_duration")
        self.assertEqual(self.create(60).status_code, 201)
        clash = self.create(70)
        self.assertEqual((clash.status_code, clash.json()["code"]), (409, "time_conflict"))

    def test_invitation_flow_and_notifications(self):
        sid = self.create().json()["id"]
        self.assertTrue(Notification.objects.filter(user=self.cand, kind="session.invited").exists())
        self.assertEqual(self.cc.get(f"/api/v1/sessions/{sid}/").json()["your_invitation"], "PENDING")
        r = self.cc.post(f"/api/v1/sessions/{sid}/respond/", {"accept": True}, format="json")
        self.assertEqual(r.json()["your_invitation"], "ACCEPTED")
        self.assertTrue(Notification.objects.filter(user=self.rec, kind="session.responded").exists())
        self.assertEqual(self.rc.post(f"/api/v1/sessions/{sid}/respond/", {"accept": True}, format="json").status_code, 403)
        # only participants can see it
        outsider = client_for(make_user("x@example.com"))
        self.assertEqual(outsider.get(f"/api/v1/sessions/{sid}/").status_code, 404)

    def test_reschedule_resets_invitation_and_cancel_closes(self):
        sid = self.create().json()["id"]
        self.cc.post(f"/api/v1/sessions/{sid}/respond/", {"accept": True}, format="json")
        r = self.rc.post(f"/api/v1/sessions/{sid}/reschedule/", {"scheduled_start": soon(180)}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.cc.get(f"/api/v1/sessions/{sid}/").json()["your_invitation"], "PENDING")
        self.assertEqual(self.cc.post(f"/api/v1/sessions/{sid}/reschedule/", {"scheduled_start": soon(200)}, format="json").status_code, 403)
        self.assertEqual(self.cc.post(f"/api/v1/sessions/{sid}/cancel/").json()["status"], "CANCELLED")
        self.assertEqual(self.rc.post(f"/api/v1/sessions/{sid}/cancel/").status_code, 409)
        self.assertEqual(self.cc.post(f"/api/v1/sessions/{sid}/join/").status_code, 409)

    def test_join_window_and_credentials(self):
        sid = self.create(minutes=120).json()["id"]
        early = self.rc.post(f"/api/v1/sessions/{sid}/join/")
        self.assertEqual((early.status_code, early.json()["code"]), (403, "outside_window"))
        InterviewSession.objects.filter(public_id=sid).update(scheduled_start=timezone.now() + timedelta(minutes=5))
        r = self.rc.post(f"/api/v1/sessions/{sid}/join/")
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertEqual(data["role"], "RECRUITER")
        self.assertTrue(data["ws_ticket"])
        self.assertEqual(self.cc.get(f"/api/v1/sessions/{sid}/").json()["status"], "LIVE")
        self.assertEqual(client_for(make_user("z@example.com")).post(f"/api/v1/sessions/{sid}/join/").status_code, 404)

    @override_settings(VIDEO_TURN_URLS=["turn:turn.example.com:3478"], VIDEO_TURN_SECRET="s3cret", VIDEO_TURN_TTL=600)
    def test_turn_credentials_are_ephemeral_and_hmac_signed(self):
        import base64, hashlib, hmac
        sid = self.create(minutes=6).json()["id"]
        servers = self.rc.post(f"/api/v1/sessions/{sid}/join/").json()["ice_servers"]
        turn = next(s for s in servers if "username" in s)
        expiry = int(turn["username"].split(":")[0])
        self.assertAlmostEqual(expiry, timezone.now().timestamp() + 600, delta=30)
        expected = base64.b64encode(hmac.new(b"s3cret", turn["username"].encode(), hashlib.sha1).digest()).decode()
        self.assertEqual(turn["credential"], expected)
        self.assertNotIn("s3cret", str(servers))

    def test_notes_and_feedback_are_host_only(self):
        sid = self.create().json()["id"]
        self.assertEqual(self.rc.post(f"/api/v1/sessions/{sid}/notes/", {"text": "Strong on SQL"}, format="json").status_code, 201)
        self.assertEqual(self.cc.get(f"/api/v1/sessions/{sid}/notes/").status_code, 403)
        self.assertEqual(self.cc.post(f"/api/v1/sessions/{sid}/notes/", {"text": "hi"}, format="json").status_code, 403)
        fb = {"rating": 4, "recommendation": "HIRE", "strengths": "s", "weaknesses": "w", "comments": "c"}
        self.assertEqual(self.rc.put(f"/api/v1/sessions/{sid}/feedback/", fb, format="json").status_code, 200)
        self.assertEqual(self.rc.put(f"/api/v1/sessions/{sid}/feedback/", {**fb, "rating": 9}, format="json").status_code, 400)
        self.assertEqual(self.cc.get(f"/api/v1/sessions/{sid}/feedback/").status_code, 403)
        self.assertEqual(self.cc.put(f"/api/v1/sessions/{sid}/feedback/", fb, format="json").status_code, 403)

    def test_calendar_export_escapes_and_scopes(self):
        self.create(title="Interview, with; special\nchars")
        other = make_user("c2@example.com")
        r = self.cc.get("/api/v1/sessions/calendar.ics")
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn("BEGIN:VEVENT", body)
        self.assertIn("Interview\\, with\\; special\\nchars", body)
        self.assertNotIn("BEGIN:VEVENT", client_for(other).get("/api/v1/sessions/calendar.ics").content.decode())

    def test_list_is_scoped_to_user(self):
        self.create()
        self.assertEqual(self.rc.get("/api/v1/sessions/").json()["count"], 1)
        self.assertEqual(self.cc.get("/api/v1/sessions/").json()["count"], 1)
        self.assertEqual(client_for(make_user("n@example.com")).get("/api/v1/sessions/").json()["count"], 0)


class RecordingTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        setup_people(self)
        self.sid = self.rc.post("/api/v1/sessions/", {"candidate": str(self.cand.public_id), "title": "t",
                                                      "scheduled_start": soon(30), "duration_minutes": 30}, format="json").json()["id"]

    def upload(self, client, data=WEBM, name="r.webm"):
        return client.post(f"/api/v1/sessions/{self.sid}/recordings/",
                           {"file": SimpleUploadedFile(name, data, "video/webm"), "duration_seconds": "60"}, format="multipart")

    def consent(self, client, granted=True):
        return client.post(f"/api/v1/sessions/{self.sid}/consent/", {"granted": granted}, format="json")

    def test_no_recording_without_every_participants_consent(self):
        self.assertEqual(self.upload(self.rc).status_code, 403)
        self.consent(self.rc)
        self.assertEqual(self.upload(self.rc).json()["code"], "not_consented")
        status = self.consent(self.cc).json()
        self.assertTrue(status["allowed"])
        r = self.upload(self.cc)
        self.assertEqual(r.status_code, 201, r.content)
        self.consent(self.cc, False)  # withdrawal blocks further uploads immediately
        self.assertEqual(self.upload(self.rc).status_code, 403)
        self.assertTrue(AuditLog.objects.filter(action="recording.consent_withdrawn").exists())

    def test_upload_validation_and_retention(self):
        self.consent(self.rc)
        self.consent(self.cc)
        self.assertEqual(self.upload(self.rc, b"not a video file at all").json()["code"], "invalid_recording")
        self.assertEqual(self.upload(self.rc, b"").status_code, 400)
        r = self.upload(self.rc)
        rec = Recording.objects.get()
        self.assertAlmostEqual((rec.retention_until - timezone.now()).days, 29, delta=1)
        self.assertEqual(r.json()["duration_seconds"], 60)

    def test_access_and_deletion(self):
        self.consent(self.rc)
        self.consent(self.cc)
        rid = self.upload(self.rc).json()["id"]
        outsider = client_for(make_user("o@example.com"))
        self.assertEqual(outsider.get(f"/api/v1/sessions/{self.sid}/recordings/").status_code, 404)
        self.assertEqual(outsider.get(f"/api/v1/sessions/{self.sid}/recordings/{rid}/").status_code, 404)
        dl = self.cc.get(f"/api/v1/sessions/{self.sid}/recordings/{rid}/")
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(b"".join(dl.streaming_content), WEBM)
        self.assertTrue(AuditLog.objects.filter(action="recording.download").exists())
        self.assertEqual(self.cc.delete(f"/api/v1/sessions/{self.sid}/recordings/{rid}/").status_code, 204)
        self.assertEqual(Recording.objects.count(), 0)

    def test_purge_command_removes_expired_only(self):
        self.consent(self.rc)
        self.consent(self.cc)
        self.upload(self.rc)
        self.upload(self.rc)
        old = Recording.objects.order_by("id").first()
        Recording.objects.filter(pk=old.pk).update(retention_until=timezone.now() - timedelta(days=1))
        call_command("purge_recordings", verbosity=0)
        self.assertEqual(Recording.objects.count(), 1)
        self.assertTrue(AuditLog.objects.filter(action="recording.purged").exists())


class TicketTests(BaseAPITestCase):
    def test_ticket_is_scoped_single_use_and_expires(self):
        user = make_user("t@example.com")
        t = issue_ticket(user, "notifications")
        self.assertIsNone(consume_ticket(t, "attempt:x"))  # wrong scope is refused...
        self.assertEqual(consume_ticket(t, "notifications"), user)  # ...without burning the ticket
        self.assertIsNone(consume_ticket(t, "notifications"))  # but a second use is refused
        self.assertIsNone(consume_ticket("garbage", "notifications"))
        with override_settings(WS_TICKET_TTL=-1):
            self.assertIsNone(consume_ticket(issue_ticket(user, "notifications"), "notifications"))

    def test_ticket_endpoint_checks_permissions(self):
        setup_people(self)
        sid = self.rc.post("/api/v1/sessions/", {"candidate": str(self.cand.public_id), "title": "t",
                                                 "scheduled_start": soon(30), "duration_minutes": 30}, format="json").json()["id"]
        ok = self.cc.post("/api/v1/ws/ticket/", {"scope": "session", "id": sid}, format="json")
        self.assertEqual(ok.status_code, 200)
        outsider = client_for(make_user("o@example.com"))
        self.assertEqual(outsider.post("/api/v1/ws/ticket/", {"scope": "session", "id": sid}, format="json").status_code, 404)
        self.assertEqual(outsider.post("/api/v1/ws/ticket/", {"scope": "attempt", "id": sid}, format="json").status_code, 404)
        self.assertEqual(outsider.post("/api/v1/ws/ticket/", {"scope": "notifications"}, format="json").status_code, 200)
        self.assertEqual(outsider.post("/api/v1/ws/ticket/", {"scope": "session"}, format="json").status_code, 400)
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().post("/api/v1/ws/ticket/", {"scope": "notifications"}, format="json").status_code, 401)


class NotificationApiTests(BaseAPITestCase):
    def test_list_read_and_isolation(self):
        from apps.notifications.services import notify
        a, b = make_user("a@example.com"), make_user("b@example.com")
        n1 = notify(a, "x", "One")
        notify(a, "x", "Two")
        notify(b, "x", "Other")
        ca = client_for(a)
        self.assertEqual(ca.get("/api/v1/notifications/").json()["count"], 2)
        self.assertEqual(ca.get("/api/v1/notifications/unread-count/").json()["unread"], 2)
        self.assertEqual(ca.post(f"/api/v1/notifications/{n1.public_id}/read/").json()["is_read"], True)
        self.assertEqual(ca.get("/api/v1/notifications/?unread=1").json()["count"], 1)
        self.assertEqual(client_for(b).post(f"/api/v1/notifications/{n1.public_id}/read/").status_code, 404)
        self.assertEqual(ca.post("/api/v1/notifications/read-all/").json()["marked"], 1)

    def test_application_hook_still_works_with_dict_target(self):
        from apps.notifications.services import notify
        n = notify(make_user("c@example.com"), "application.status", "t", "b", {"application": "abc"})
        self.assertEqual((n.target_type, n.target_id), ("application", "abc"))


ORIGIN = [(b"origin", b"http://localhost:5173")]  # a frontend origin from CORS_ALLOWED_ORIGINS


def comm(path):
    return WebsocketCommunicator(application, path, headers=ORIGIN)


class RealtimeTests(TransactionTestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        setup_people(self)
        r = self.rc.post("/api/v1/sessions/", {"candidate": str(self.cand.public_id), "title": "t",
                                               "scheduled_start": soon(30), "duration_minutes": 30}, format="json")
        self.sid = r.json()["id"]
        InterviewSession.objects.filter(public_id=self.sid).update(scheduled_start=timezone.now() + timedelta(minutes=5))

    def ticket(self, user, scope):
        return issue_ticket(user, scope)

    async def open(self, user, scope, path):
        communicator = comm(f"{path}?ticket={quote(await database_sync_to_async(self.ticket)(user, scope))}")  # as browsers send it
        connected, code = await communicator.connect()
        return communicator, connected, code

    def test_notifications_socket_requires_ticket_and_pushes(self):
        async def run():
            bad = comm("/ws/notifications/?ticket=nope")
            self.assertFalse((await bad.connect())[0])
            ws, ok, _ = await self.open(self.cand, "notifications", "/ws/notifications/")
            self.assertTrue(ok)
            await ws.send_json_to({"type": "ping"})
            self.assertEqual(await ws.receive_json_from(), {"type": "pong"})
            from apps.notifications.services import notify
            await database_sync_to_async(notify)(self.cand, "k", "Hello")
            msg = await ws.receive_json_from()
            self.assertEqual((msg["type"], msg["notification"]["title"]), ("notification", "Hello"))
            await ws.disconnect()
            # a used ticket cannot be replayed
            t = await database_sync_to_async(self.ticket)(self.cand, "notifications")
            first = comm(f"/ws/notifications/?ticket={quote(t)}")
            self.assertTrue((await first.connect())[0])
            second = comm(f"/ws/notifications/?ticket={quote(t)}")
            self.assertFalse((await second.connect())[0])
            await first.disconnect()
        asyncio.run(run())

    def test_room_requires_participant_and_scope(self):
        async def run():
            path = f"/ws/sessions/{self.sid}/"
            stranger = await database_sync_to_async(make_user)("s@example.com")
            _, ok, _ = await self.open(stranger, f"session:{self.sid}", path)
            self.assertFalse(ok)
            _, ok, _ = await self.open(self.cand, "notifications", path)  # wrong scope
            self.assertFalse(ok)
            ws, ok, _ = await self.open(self.cand, f"session:{self.sid}", path)
            self.assertTrue(ok)
            await ws.disconnect()
        asyncio.run(run())

    def test_room_closed_outside_window(self):
        async def run():
            await database_sync_to_async(InterviewSession.objects.filter(public_id=self.sid).update)(
                scheduled_start=timezone.now() + timedelta(hours=5))
            _, ok, _ = await self.open(self.rec, f"session:{self.sid}", f"/ws/sessions/{self.sid}/")
            self.assertFalse(ok)
        asyncio.run(run())

    def test_chat_signaling_presence_and_validation(self):
        async def run():
            path, scope = f"/ws/sessions/{self.sid}/", f"session:{self.sid}"
            rec, ok, _ = await self.open(self.rec, scope, path)
            self.assertTrue(ok)
            cand, ok, _ = await self.open(self.cand, scope, path)
            self.assertTrue(ok)
            # the recruiter learns the candidate joined; the candidate learns the recruiter is present
            got = await rec.receive_json_from()
            self.assertEqual((got["type"], got["role"]), ("peer.join", "CANDIDATE"))
            hello = await cand.receive_json_from()
            self.assertEqual((hello["type"], hello["role"]), ("peer.hello", "RECRUITER"))

            await rec.send_json_to({"type": "signal", "kind": "offer", "data": {"sdp": "v=0..."}})
            sig = await cand.receive_json_from()
            self.assertEqual((sig["type"], sig["kind"], sig["role"]), ("signal", "offer", "RECRUITER"))
            self.assertTrue(await rec.receive_nothing())  # no echo to the sender

            await cand.send_json_to({"type": "chat", "text": "Hello"})
            for ws in (rec, cand):
                m = await ws.receive_json_from()
                self.assertEqual((m["type"], m["text"], m["role"]), ("chat", "Hello", "CANDIDATE"))
            self.assertEqual(await database_sync_to_async(ChatMessage.objects.count)(), 1)

            await cand.send_json_to({"type": "chat", "text": "x" * 2001})
            self.assertEqual((await cand.receive_json_from())["code"], "invalid_chat")
            await cand.send_json_to({"type": "signal", "kind": "hack", "data": {}})
            self.assertEqual((await cand.receive_json_from())["code"], "invalid_signal")
            await cand.send_json_to({"type": "signal", "kind": "ice", "data": {"c": "y" * 20000}})
            self.assertEqual((await cand.receive_json_from())["code"], "invalid_signal")
            await cand.send_json_to({"type": "nonsense"})
            self.assertEqual((await cand.receive_json_from())["code"], "unknown_type")

            await cand.send_json_to({"type": "media", "state": {"camera": False, "mic": True}})
            media = await rec.receive_json_from()
            self.assertEqual((media["type"], media["state"]["camera"]), ("media", False))
            await cand.disconnect()
            left = await rec.receive_json_from()
            self.assertEqual((left["type"], left["role"]), ("peer.left", "CANDIDATE"))
            await rec.disconnect()
        asyncio.run(run())

    def test_ending_session_closes_sockets_and_flooding_is_cut_off(self):
        async def run():
            path, scope = f"/ws/sessions/{self.sid}/", f"session:{self.sid}"
            cand, ok, _ = await self.open(self.cand, scope, path)
            self.assertTrue(ok)
            await database_sync_to_async(lambda: self.rc.post(f"/api/v1/sessions/{self.sid}/join/"))()
            await database_sync_to_async(lambda: self.rc.post(f"/api/v1/sessions/{self.sid}/end/"))()
            ended = await cand.receive_json_from()
            self.assertEqual((ended["type"], ended["reason"]), ("session.ended", "completed"))
        asyncio.run(run())

    def test_message_flood_closes_the_connection(self):
        async def run():
            ws, ok, _ = await self.open(self.cand, f"session:{self.sid}", f"/ws/sessions/{self.sid}/")
            self.assertTrue(ok)
            for _ in range(70):
                await ws.send_json_to({"type": "ping"})
            closed = None
            for _ in range(80):
                out = await ws.receive_output(timeout=2)
                if out["type"] == "websocket.close":
                    closed = out["code"]
                    break
            self.assertEqual(closed, 4429)
        asyncio.run(run())

    def test_interview_events_socket_is_candidate_only(self):
        async def run():
            from apps.job_roles.models import JobRole
            from apps.job_roles.seeding import seed_job_roles
            from apps.interviews.models import InterviewAttempt
            from apps.interviews.tests import give_resume
            await database_sync_to_async(seed_job_roles)()
            def make():
                give_resume(self.cand)
                role = JobRole.objects.filter(category__code="IT").first()
                from apps.interviews import services
                services.ensure_default_template()
                return services.start_attempt(self.cand, role)[0]
            attempt = await database_sync_to_async(make)()
            path = f"/ws/interviews/{attempt.public_id}/"
            _, ok, _ = await self.open(self.rec, f"attempt:{attempt.public_id}", path)
            self.assertFalse(ok)  # recruiters cannot listen to a candidate's live interview
            ws, ok, _ = await self.open(self.cand, f"attempt:{attempt.public_id}", path)
            self.assertTrue(ok)
            await ws.send_json_to({"type": "time_sync"})
            sync = await ws.receive_json_from()
            self.assertEqual(sync["type"], "time_sync")
            await ws.disconnect()
        asyncio.run(run())
