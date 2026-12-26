from channels.db import database_sync_to_async

from apps.notifications.consumers import TicketConsumer

from . import services
from .models import AttemptRound, InterviewAttempt


class InterviewEventsConsumer(TicketConsumer):
    """Server-to-client events for one interview attempt (AI messages, round results) plus a timer sync request.
    The REST API stays the source of truth; this socket only delivers live updates."""

    def get_scope_name(self):
        return f"attempt:{self.scope['url_route']['kwargs']['attempt_id']}"

    async def connect(self):
        if not await self.authenticate():
            return await self.reject()
        attempt_id = self.scope["url_route"]["kwargs"]["attempt_id"]
        if not await database_sync_to_async(
                InterviewAttempt.objects.filter(public_id=attempt_id, candidate=self.user).exists)():
            return await self.reject(4403)
        self.group = f"attempt_{attempt_id}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if getattr(self, "group", None):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    @database_sync_to_async
    def _time_sync(self):
        from django.utils import timezone
        ar = (AttemptRound.objects.filter(attempt__public_id=self.scope["url_route"]["kwargs"]["attempt_id"],
                                          state=AttemptRound.State.IN_PROGRESS).first())
        q = services.current_question(ar) if ar else None
        return {"type": "time_sync", "server_time": timezone.now().isoformat(),
                "question": str(q.public_id) if q else None,
                "seconds_remaining": services.seconds_remaining(q) if q else None}

    async def receive_json(self, content, **kwargs):
        kind = content.get("type")
        if kind == "ping":
            await self.send_json({"type": "pong"})
        elif kind == "time_sync":
            await self.send_json(await self._time_sync())

    async def interview_event(self, event):
        await self.send_json(event["payload"])
