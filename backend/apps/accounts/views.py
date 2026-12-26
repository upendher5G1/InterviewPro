from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.common.audit import log_action

from . import services
from .permissions import IsAdminRole, IsCandidate, IsRecruiter
from .serializers import (
    ChangePasswordSerializer,
    EmailSerializer,
    LoginSerializer,
    LogoutSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)

TAG = ["auth"]


class PublicAuthView(GenericAPIView):
    """Unauthenticated endpoint: ignores any Authorization header and is rate limited."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class EmailThrottledView(PublicAuthView):
    throttle_scope = "auth_email"


def _service_error(exc: services.AuthServiceError) -> ValidationError:
    return ValidationError({exc.field: exc.detail})


class RegisterView(PublicAuthView):
    serializer_class = RegisterSerializer

    @extend_schema(tags=TAG, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = services.register_user(**serializer.validated_data)
        except services.AuthServiceError as exc:
            raise _service_error(exc) from exc
        log_action(user, "auth.register", user, request=request, role=user.role)
        return Response(
            {"detail": "Account created. Check your email to verify your address.", "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=TAG)
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


@extend_schema(tags=TAG)
class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LogoutView(PublicAuthView):
    """Authenticated by possession of the refresh token, so logout still works after the access token expires."""

    serializer_class = LogoutSerializer

    @extend_schema(tags=TAG, responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError as exc:
            raise ValidationError({"refresh": "Token is invalid or already revoked."}) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifyEmailView(PublicAuthView):
    serializer_class = VerifyEmailSerializer

    @extend_schema(tags=TAG, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.verify_email(serializer.validated_data["token"])
        except services.AuthServiceError as exc:
            raise _service_error(exc) from exc
        return Response({"detail": "Email verified. You can now sign in."})


class ResendVerificationView(EmailThrottledView):
    serializer_class = EmailSerializer

    @extend_schema(tags=TAG, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.resend_verification(serializer.validated_data["email"])
        return Response({"detail": "If that account needs verification, an email has been sent."})


class ForgotPasswordView(EmailThrottledView):
    serializer_class = EmailSerializer

    @extend_schema(tags=TAG, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(serializer.validated_data["email"])
        return Response({"detail": "If an account exists for that email, a reset link has been sent."})


class ResetPasswordView(PublicAuthView):
    serializer_class = ResetPasswordSerializer

    @extend_schema(tags=TAG, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.reset_password(**serializer.validated_data)
        except services.AuthServiceError as exc:
            raise _service_error(exc) from exc
        return Response({"detail": "Password updated. You can now sign in."})


class ChangePasswordView(GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(tags=TAG, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            tokens = services.change_password(user=request.user, **serializer.validated_data)
        except services.AuthServiceError as exc:
            raise _service_error(exc) from exc
        log_action(request.user, "auth.password_changed", request=request)
        return Response({"detail": "Password changed. Other sessions were signed out.", **tokens})


@extend_schema(tags=TAG)
class MeView(RetrieveUpdateAPIView):
    """Current user. Only first_name and last_name are writable; role and email cannot be changed here."""

    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


def _access_probe(permission, area):
    """Role-gated endpoint used to verify RBAC end to end. Replaced by real module endpoints in later phases."""

    class Probe(APIView):
        permission_classes = [permission]

        @extend_schema(tags=["auth"], responses={200: OpenApiTypes.OBJECT}, operation_id=f"auth_access_{area}")
        def get(self, request):
            return Response({"access": "granted", "area": area, "role": request.user.role})

    Probe.__name__ = f"{area.title()}AccessView"
    return Probe


CandidateAccessView = _access_probe(IsCandidate, "candidate")
RecruiterAccessView = _access_probe(IsRecruiter, "recruiter")
AdminAccessView = _access_probe(IsAdminRole, "admin")
