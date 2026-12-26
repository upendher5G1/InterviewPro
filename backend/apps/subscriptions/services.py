from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.common.audit import get_setting, log_action
from apps.interviews.services import InterviewError
from services.payments import PaymentError, get_payment_provider

from .models import Payment, Plan, Subscription

DEFAULT_FREE_INTERVIEWS = 3


def active_subscription(user):
    sub = Subscription.objects.filter(user=user, status="ACTIVE").select_related("plan").first()
    if sub and sub.period_end <= timezone.now():
        sub.status = "EXPIRED"
        sub.save(update_fields=["status", "updated_at"])
        return None
    return sub


def _period_start(user, sub):
    if sub:
        return sub.period_start
    now = timezone.now()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def entitlements(user):
    from apps.interviews.models import InterviewAttempt
    sub = active_subscription(user)
    limit = sub.plan.interviews_per_period if sub else int(get_setting("free_interviews_per_month", DEFAULT_FREE_INTERVIEWS))
    if sub and sub.plan.interviews_per_period is None:
        limit = None
    start = _period_start(user, sub)
    used = InterviewAttempt.objects.filter(candidate=user, started_at__gte=start).count()
    return {"plan": sub.plan.code if sub else "free", "interviews_limit": limit, "interviews_used": used,
            "interviews_remaining": None if limit is None else max(0, limit - used),
            "period_start": start, "period_end": sub.period_end if sub else None}


def can_start_interview(user):
    """Hook used by the interview engine. Returns (allowed, reason)."""
    e = entitlements(user)
    if e["interviews_limit"] is not None and e["interviews_used"] >= e["interviews_limit"]:
        return False, (f"You have used all {e['interviews_limit']} interviews included in your "
                       f"{'plan' if e['plan'] != 'free' else 'free plan'} for this period. Upgrade to continue.")
    return True, ""


@transaction.atomic
def checkout(user, plan, request=None):
    if not plan.is_active:
        raise InterviewError("This plan is not available.", 400, "plan_inactive")
    provider = get_payment_provider()
    payment = Payment(user=user, plan=plan, amount_minor=plan.price_minor, currency=plan.currency,
                      provider=provider.name, provider_order_id="pending")
    payment.save()  # need the id for the receipt
    try:
        order = provider.create_order(amount_minor=plan.price_minor, currency=plan.currency,
                                      receipt=str(payment.public_id))
    except PaymentError as exc:
        raise InterviewError(f"Payment provider error: {exc}", 502, "payment_provider_error")
    payment.provider_order_id = order["order_id"]
    payment.save(update_fields=["provider_order_id", "updated_at"])
    log_action(user, "payment.checkout", payment, request, plan=plan.code)
    return payment, order["client"]


def _activate(payment):
    """Idempotent: a PAID payment never grants time twice."""
    now = timezone.now()
    plan = payment.plan
    sub = Subscription.objects.select_for_update().filter(user=payment.user, status="ACTIVE").first()
    if sub and sub.period_end > now:  # renew / extend from the end of the current period
        sub.plan = plan
        sub.period_end = sub.period_end + timedelta(days=plan.period_days)
        sub.cancel_at_period_end = False
        sub.save(update_fields=["plan", "period_end", "cancel_at_period_end", "updated_at"])
    else:
        if sub:
            sub.status = "EXPIRED"
            sub.save(update_fields=["status", "updated_at"])
        sub = Subscription.objects.create(user=payment.user, plan=plan, period_start=now,
                                          period_end=now + timedelta(days=plan.period_days))
    return sub


@transaction.atomic
def mark_paid(payment_id, provider_payment_id, request=None):
    payment = Payment.objects.select_for_update().select_related("plan", "user").get(pk=payment_id)
    if payment.status == Payment.Status.PAID:
        return payment, False
    payment.status, payment.provider_payment_id, payment.paid_at = "PAID", provider_payment_id, timezone.now()
    payment.save(update_fields=["status", "provider_payment_id", "paid_at", "updated_at"])
    _activate(payment)
    log_action(payment.user, "payment.paid", payment, request, plan=payment.plan.code, amount=payment.amount_minor)
    try:
        from apps.notifications.services import notify
        notify(payment.user, "billing.activated", f"{payment.plan.name} is active",
               "Thanks! Your subscription is now active.", payment)
    except Exception:
        pass
    return payment, True


def verify_and_activate(user, payment, provider_payment_id, signature, request=None):
    if payment.user_id != user.pk:
        raise InterviewError("Not found.", 404, "not_found")
    provider = get_payment_provider()
    if payment.provider != provider.name:
        raise InterviewError("This payment belongs to a different provider.", 409, "provider_mismatch")
    if payment.status == Payment.Status.PAID:
        return payment
    if not provider.verify_payment(order_id=payment.provider_order_id, payment_id=provider_payment_id,
                                   signature=signature):
        log_action(user, "payment.verify_failed", payment, request)
        raise InterviewError("Payment signature is invalid.", 400, "invalid_signature")
    return mark_paid(payment.pk, provider_payment_id, request)[0]


def handle_webhook(body: bytes, signature: str):
    """Returns True when the webhook was authentic (whether or not it changed anything)."""
    provider = get_payment_provider()
    if not provider.verify_webhook(body=body, signature=signature):
        return False
    parsed = provider.parse_webhook(body)
    if parsed:
        _, order_id, payment_id = parsed
        payment = Payment.objects.filter(provider_order_id=order_id, provider=provider.name).first()
        if payment:
            mark_paid(payment.pk, payment_id)
    return True


def cancel_subscription(user, request=None):
    sub = active_subscription(user)
    if sub is None:
        raise InterviewError("You have no active subscription.", 409, "no_subscription")
    sub.cancel_at_period_end = True
    sub.save(update_fields=["cancel_at_period_end", "updated_at"])
    log_action(user, "subscription.cancel", sub, request)
    return sub
