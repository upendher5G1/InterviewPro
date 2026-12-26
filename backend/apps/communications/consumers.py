"""Live interview room: chat, presence and WebRTC signaling relay.

The server never touches media. It relays small signaling messages (SDP offers/answers, ICE candidates) between the
two authorised participants and stores chat. Authorisation happens once at connect time from a single-use ticket and
is re-checked against the database (participant, session still open, join window)."""
import time

from channels.db import database_sync_to_async
from django.utils import timezone

from apps.notifications.consumers import TicketConsumer

from . import services
from .models import ChatMessage, InterviewSession, VideoParticipant

MAX_SIGNAL_BYTES = 16 * 1024
MAX_CHAT = 2000
RATE_WINDOW, RATE_MAX = 10.0, 60  # messages per window per connection
SIGNAL_KINDS = {"offer", "answer", "ice", "restart"}


class SessionRoomConsumer(TicketConsumer):
    def get_scope_name(self):
        return f"session:{self.scope['url_route']['kwargs']['session_id']}"

    @database_sync_to_async
    def _load(self):
        session = services.session_for_participant(self.user, self.scope["url_route"]["kwargs"]["session_id"])
        if session is None or session.status not in ("SCHEDULED", "LIVE") or not services.join_window_open(session):
            return None
        return session

    async def connect(self):
        if not await self.authenticate():
            return await self.reject()
        self.session = await self._load()
        if self.session is None:
            return await self.reject(4403)
        self.role = "RECRUITER" if self.user.pk == self.session.recruiter_id else "CANDIDATE"
        self.group = f"session_{self.session.public_id}"
        self.stamps = []
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self._broadcast({"type": "peer.join", "role": self.role})

    async def disconnect(self, code):
        if getattr(self, "group", None):
            await self._broadcast({"type": "peer.left", "role": self.role})
            await self.channel_layer.group_discard(self.group, self.channel_name)
            await self._mark_left()

    @database_sync_to_async
    def _mark_left(self):
        VideoParticipant.objects.filter(room__session=self.session, user=self.user).update(left_at=timezone.now())

    async def _broadcast(self, payload):
        await self.channel_layer.group_send(self.group, {"type": "session.event", "payload": {**payload, "_from": self.channel_name}})

    def _rate_ok(self):
        now = time.monotonic()
        self.stamps = [t for t in self.stamps if now - t < RATE_WINDOW]
        self.stamps.append(now)
        return len(self.stamps) <= RATE_MAX

    @database_sync_to_async
    def _save_chat(self, text):
        room = self.session.room
        return ChatMessage.objects.create(room=room, sender=self.user, text=text)

    @database_sync_to_async
    def _save_media(self, media):
        VideoParticipant.objects.filter(room__session=self.session, user=self.user).update(
            camera_on=bool(media.get("camera", True)), mic_on=bool(media.get("mic", True)),
            screen_sharing=bool(media.get("screen", False)))

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            return
        if not self._rate_ok():
            return await self.close(code=4429)
        kind = content.get("type")
        if kind == "ping":
            return await self.send_json({"type": "pong"})
        if kind == "chat":
            text = content.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHAT:
                return await self.send_json({"type": "error", "code": "invalid_chat"})
            msg = await self._save_chat(text.strip())
            return await self._broadcast({"type": "chat", "id": str(msg.public_id), "role": self.role,
                                          "text": msg.text, "at": msg.created_at.isoformat()})
        if kind == "signal":
            data = content.get("data")
            if content.get("kind") not in SIGNAL_KINDS or not isinstance(data, dict) or len(str(data)) > MAX_SIGNAL_BYTES:
                return await self.send_json({"type": "error", "code": "invalid_signal"})
            return await self._broadcast({"type": "signal", "kind": content["kind"], "data": data, "role": self.role})
        if kind == "media":
            media = content.get("state") if isinstance(content.get("state"), dict) else {}
            await self._save_media(media)
            return await self._broadcast({"type": "media", "role": self.role,
                                          "state": {k: bool(media.get(k)) for k in ("camera", "mic", "screen")}})
        await self.send_json({"type": "error", "code": "unknown_type"})

    async def session_event(self, event):
        payload = dict(event["payload"])
        sender = payload.pop("_from", None)
        kind = payload.get("type")
        if kind in ("signal", "media", "peer.left", "chat") and sender == self.channel_name and kind != "chat":
            return  # do not echo signaling/presence back to its sender (chat is echoed so the sender sees it confirmed)
        if kind == "peer.join":
            if sender == self.channel_name:
                return
            # tell the newcomer we are here, so a late joiner learns who is present
            await self.channel_layer.send(sender, {"type": "session.event",
                                                   "payload": {"type": "peer.hello", "role": self.role, "_from": self.channel_name}})
        await self.send_json(payload)
        if kind == "session.ended":
            await self.close(code=1000)
