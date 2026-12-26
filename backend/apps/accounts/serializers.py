from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.common.audit import log_action

from .models import Role
from .services import PUBLIC_ROLES

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "role", "is_email_verified", "date_joined")
        read_only_fields = ("email", "role", "is_email_verified", "date_joined")


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=[(r.value, r.label) for r in Role if r in PUBLIC_ROLES])

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        probe = User(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"])
        try:
            validate_password(attrs["password"], probe)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs


class LoginSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role  # informational only
        return token

    def validate(self, attrs):
        email = (attrs.get(self.username_field) or "").strip()
        canonical = User.objects.filter(email__iexact=email).values_list("email", flat=True).first()
        if canonical:
            attrs[self.username_field] = canonical  # make login case-insensitive
        data = super().validate(attrs)  # raises 401 for bad credentials or inactive users
        if settings.REQUIRE_VERIFIED_EMAIL_FOR_LOGIN and not self.user.is_email_verified:
            raise PermissionDenied(
                {"detail": "Please verify your email before signing in.", "code": "email_not_verified"}
            )
        log_action(self.user, "auth.login", request=self.context.get("request"))
        data["user"] = UserSerializer(self.user).data
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField()


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})
