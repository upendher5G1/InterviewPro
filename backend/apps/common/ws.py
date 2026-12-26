"""Short-lived, single-use tickets for opening WebSockets.

Browsers cannot set an Authorization header on a WebSocket, and putting the long-lived JWT in the URL would leak it
into logs. Instead the client calls an authenticated HTTP endpoint, receives a ticket bound to one purpose (scope),
valid for WS_TICKET_TTL seconds and usable once, and passes that in the query string."""
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache

SALT = "interviewpro.ws-ticket"


def issue_ticket(user, scope: str) -> str:
    return signing.dumps({"uid": str(user.public_id), "scope": scope, "jti": uuid.uuid4().hex}, salt=SALT)


def consume_ticket(token: str, scope: str):
    """Returns the user, or None for a bad, expired, reused or wrong-scope ticket."""
    try:
        data = signing.loads(token, salt=SALT, max_age=settings.WS_TICKET_TTL)
    except signing.BadSignature:
        return None
    if data.get("scope") != scope:
        return None
    if not cache.add(f"ws-jti:{data['jti']}", 1, settings.WS_TICKET_TTL * 2):  # already used
        return None
    return get_user_model().objects.filter(public_id=data["uid"], is_active=True).first()
