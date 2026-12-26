from urllib.parse import parse_qs

from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async

from apps.common.ws import consume_ticket


class TicketConsumer(AsyncJsonWebsocketConsumer):
    """Base: authenticates with a single-use ?ticket= bound to `scope`. Unauthenticated sockets are closed (4401)."""
    user = None

    def get_scope_name(self):
        raise NotImplementedError

    async def authenticate(self):
        # parse_qs decodes percent-escapes: browsers send the ":" in a signed ticket as %3A.
        ticket = (parse_qs(self.scope["query_string"].decode()).get("ticket") or [""])[0]
        self.user = await database_sync_to_async(consume_ticket)(ticket, self.get_scope_name()) if ticket else None
        return self.user is not None

    async def reject(self, code=4401):
        await self.close(code=code)


class NotificationConsumer(TicketConsumer):
    def get_scope_name(self):
        return "notifications"

    async def connect(self):
        if not await self.authenticate():
            return await self.reject()
        self.group = f"user_{self.user.pk}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if getattr(self, "group", None):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def notification_push(self, event):
        await self.send_json({"type": "notification", "notification": event["payload"]})
