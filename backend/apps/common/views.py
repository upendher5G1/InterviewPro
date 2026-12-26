import redis
from django.conf import settings
from django.db import connection
from django.http import JsonResponse


def health(request):
    checks = {}

    try:
        connection.ensure_connection()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"

    # Tests use in-memory cache/channel layers and must not require Redis.
    # In normal dev/production settings this remains enabled by default.
    if getattr(settings, "HEALTH_CHECK_REDIS", True):
        try:
            redis.Redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=2,
            ).ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "error"
    else:
        checks["redis"] = "skipped"

    healthy = all(status in ("ok", "skipped") for status in checks.values())

    return JsonResponse(
        {
            "status": "ok" if healthy else "degraded",
            "checks": checks,
        },
        status=200 if healthy else 503,
    )
