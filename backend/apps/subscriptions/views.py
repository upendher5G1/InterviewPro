from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCandidate
from apps.interviews.services import InterviewError
from apps.interviews.views import _api_error

from . import services
from .models import Payment, Plan


def plan_data(p):
    return {"id": str(p.public_id), "code": p.code, "name": p.name, "description": p.description,
            "price_minor": p.price_minor, "currency": p.currency, "period_days": p.period_days,
            "interviews_per_period": p.interviews_per_period}


def payment_data(p):
    return {"id": str(p.public_id), "plan": p.plan.code, "amount_minor": p.amount_minor, "currency": p.currency,
            "status": p.status, "provider": p.provider, "created_at": p.created_at, "paid_at": p.paid_at}


def _wrap(func, *a, **kw):
    try:
        return func(*a, **kw)
    except InterviewError as exc:
        raise _api_error(exc.status, exc.message, exc.code)


@extend_schema(tags=["billing"], responses={200: dict})
class Plans(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([plan_data(p) for p in Plan.objects.filter(is_active=True)])


@extend_schema(tags=["billing"], responses={200: dict})
class MySubscription(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):
        sub = services.active_subscription(request.user)
        return Response({"entitlements": services.entitlements(request.user),
                         "subscription": None if sub is None else {
                             "plan": plan_data(sub.plan), "status": sub.status, "period_end": sub.period_end,
                             "cancel_at_period_end": sub.cancel_at_period_end}})


class CheckoutSerializer(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(is_active=True))


@extend_schema(tags=["billing"], request=CheckoutSerializer, responses={201: dict})
class Checkout(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def post(self, request):
        s = CheckoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment, client = _wrap(services.checkout, request.user, s.validated_data["plan"], request)
        return Response({"payment": payment_data(payment), "checkout": client}, status=201)


class VerifySerializer(serializers.Serializer):
    payment = serializers.UUIDField()
    provider_payment_id = serializers.CharField(max_length=100)
    signature = serializers.CharField(max_length=200)


@extend_schema(tags=["billing"], request=VerifySerializer, responses={200: dict})
class VerifyPayment(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def post(self, request):
        s = VerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            payment = Payment.objects.select_related("plan").get(public_id=s.validated_data["payment"], user=request.user)
        except Payment.DoesNotExist:
            raise NotFound()
        payment = _wrap(services.verify_and_activate, request.user, payment, s.validated_data["provider_payment_id"],
                        s.validated_data["signature"], request)
        return Response(payment_data(payment))


@extend_schema(tags=["billing"], request=None, responses={200: dict})
class CancelSubscription(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def post(self, request):
        sub = _wrap(services.cancel_subscription, request.user, request)
        return Response({"cancel_at_period_end": sub.cancel_at_period_end, "period_end": sub.period_end})


@extend_schema(tags=["billing"], responses={200: dict})
class PaymentHistory(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):
        return Response([payment_data(p) for p in Payment.objects.filter(user=request.user).select_related("plan")[:50]])


@extend_schema(tags=["billing"], request=None, responses={200: dict})
class RazorpayWebhook(APIView):
    """Authenticated by HMAC signature over the raw body, not by a login."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature", "")
        if not services.handle_webhook(request.body, signature):
            return Response({"detail": "invalid signature"}, status=400)
        return Response({"status": "ok"})
