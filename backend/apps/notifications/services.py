import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from .models import Notification

log = logging.getLogger(__name__)


def serialize(n):
    return {"id": str(n.public_id), "kind": n.kind, "title": n.title, "body": n.body, "target_type": n.target_type,
            "target_id": n.target_id, "is_read": n.is_read, "created_at": n.created_at.isoformat()}


def _push(user_pk, payload):
    try:
        async_to_sync(get_channel_layer().group_send)(f"user_{user_pk}", {"type": "notification.push", "payload": payload})
    except Exception:  # a push failure must never break the action that produced the notification
        log.exception("notification push failed")


def notify(user, kind, title, body="", target=None):
    """Creates an in-app notification and pushes it over WebSocket after the transaction commits.
    `target` is a model with a public_id or a {type: id} dict; only the type name and id are stored."""
    target_type, target_id = "", ""
    if isinstance(target, dict) and target:  # {"application": "<public id>"}
        target_type, target_id = next(iter(target.items()))
    elif target is not None:
        target_type, target_id = target.__class__.__name__.lower(), str(getattr(target, "public_id", ""))
    n = Notification.objects.create(user=user, kind=kind[:40], title=title[:200], body=body[:500],
                                    target_type=str(target_type)[:40], target_id=str(target_id)[:40])
    payload = serialize(n)
    transaction.on_commit(lambda: _push(user.pk, payload))
    return n
