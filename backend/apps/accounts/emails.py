import logging
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def _frontend_link(path: str, **params) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}?{urlencode(params)}"


def _send(to: str, subject: str, body: str) -> bool:
    """Send an email. Failures are logged, never raised, so a mail outage cannot break an API call."""
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to)
        return False


def send_verification_email(user, token: str) -> bool:
    link = _frontend_link("/verify-email", token=token)
    hours = settings.EMAIL_VERIFICATION_MAX_AGE // 3600
    body = (
        f"Hi {user.first_name or 'there'},\n\n"
        f"Confirm your email address for InterviewPro AI:\n{link}\n\n"
        f"This link expires in {hours} hours. If you did not create an account, ignore this email.\n"
    )
    return _send(user.email, "Verify your InterviewPro AI email", body)


def send_password_reset_email(user, uid: str, token: str) -> bool:
    link = _frontend_link("/reset-password", uid=uid, token=token)
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60
    body = (
        f"Hi {user.first_name or 'there'},\n\n"
        f"Reset your InterviewPro AI password:\n{link}\n\n"
        f"This link expires in {minutes} minutes and works once. "
        "If you did not request a reset, ignore this email.\n"
    )
    return _send(user.email, "Reset your InterviewPro AI password", body)
