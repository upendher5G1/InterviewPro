from django.conf import settings

from .models import AuditLog, PlatformSetting


def client_ip(request):
    if request is None:
        return None
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            return forwarded.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def log_action(actor, action, target=None, request=None, **metadata):
    """Append an audit entry. Never raises: auditing must not break the action being audited."""
    try:
        target_id = ""
        if target is not None:
            target_id = str(getattr(target, "public_id", None) or getattr(target, "pk", ""))
        AuditLog.objects.create(
            actor=actor if getattr(actor, "pk", None) else None,
            actor_email=getattr(actor, "email", "") or "",
            action=action,
            target_type=type(target).__name__ if target is not None else "",
            target_id=target_id,
            metadata=metadata,
            ip_address=client_ip(request),
        )
    except Exception:  # pragma: no cover
        import logging
        logging.getLogger(__name__).exception("audit log write failed for %s", action)


def get_setting(key, default=None):
    row = PlatformSetting.objects.filter(key=key).first()
    return row.value if row else default
