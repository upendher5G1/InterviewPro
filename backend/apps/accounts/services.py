"""Authentication business logic. Views and serializers stay thin and call into here."""
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from . import emails
from .models import Role

logger = logging.getLogger(__name__)
User = get_user_model()

VERIFY_SALT = "accounts.email-verification"
PUBLIC_ROLES = {Role.CANDIDATE, Role.RECRUITER}  # ADMIN is never self-registered


class AuthServiceError(Exception):
    def __init__(self, detail, field="detail"):
        super().__init__(str(detail))
        self.detail = detail
        self.field = field


def issue_tokens(user) -> dict:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role  # informational only; permissions always read the database
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


def revoke_all_refresh_tokens(user) -> None:
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def _check_password_strength(password, user=None):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise AuthServiceError(list(exc.messages), field="new_password") from exc


# ---- registration and email verification -------------------------------------------------

def make_verification_token(user) -> str:
    return signing.dumps({"u": str(user.public_id)}, salt=VERIFY_SALT)


def send_verification(user) -> bool:
    return emails.send_verification_email(user, make_verification_token(user))


def register_user(*, email, password, role, first_name="", last_name=""):
    if role not in PUBLIC_ROLES:
        raise AuthServiceError("Invalid role for self-registration.", field="role")
    email = email.strip().lower()
    with transaction.atomic():
        user = User.objects.create_user(
            email=email, password=password, role=role,
            first_name=first_name.strip(), last_name=last_name.strip(),
        )
    send_verification(user)
    return user


def verify_email(token: str):
    try:
        data = signing.loads(token, salt=VERIFY_SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
    except signing.SignatureExpired as exc:
        raise AuthServiceError("This verification link has expired. Request a new one.", field="token") from exc
    except signing.BadSignature as exc:
        raise AuthServiceError("This verification link is invalid.", field="token") from exc
    user = User.objects.filter(public_id=data.get("u")).first()
    if user is None:
        raise AuthServiceError("This verification link is invalid.", field="token")
    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
    return user


def resend_verification(email: str) -> None:
    """Silent for unknown or already-verified addresses, so it cannot be used to probe accounts."""
    user = User.objects.filter(email__iexact=email.strip(), is_active=True).first()
    if user and not user.is_email_verified:
        send_verification(user)


# ---- password flows ----------------------------------------------------------------------

def request_password_reset(email: str) -> None:
    """Silent for unknown addresses (no account enumeration)."""
    user = User.objects.filter(email__iexact=email.strip(), is_active=True).first()
    if user and user.has_usable_password():
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        emails.send_password_reset_email(user, uid, default_token_generator.make_token(user))


def reset_password(*, uid: str, token: str, new_password: str) -> None:
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not default_token_generator.check_token(user, token):
        raise AuthServiceError("This reset link is invalid or has expired.", field="token")
    _check_password_strength(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_all_refresh_tokens(user)


def change_password(*, user, old_password: str, new_password: str) -> dict:
    if not user.check_password(old_password):
        raise AuthServiceError("Current password is incorrect.", field="old_password")
    _check_password_strength(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_all_refresh_tokens(user)  # sign out every other session
    return issue_tokens(user)  # keep this one signed in
