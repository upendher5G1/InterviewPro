import hashlib
import hmac
import json
from datetime import timedelta

import httpx
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from apps.accounts.models import Role
from apps.common.models import AuditLog, PlatformSetting
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.interviews import services as engine
from apps.interviews.tests import give_resume
from apps.job_roles.models import JobRole
from apps.job_roles.seeding import seed_job_roles
from services.payments import PaymentError, get_payment_provider
from services.payments.razorpay import RazorpayProvider

from . import services
from .models import Payment, Plan, Subscription
from .seeding import seed_plans


class BillingBase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        seed_plans()
        self.user = make_user("buyer@example.com")
        self.c = client_for(self.user)

    def pay_mock(self, plan="pro-monthly", user_client=None):
        c = user_client or self.c
        r = c.post("/api/v1/billing/checkout/", {"plan": plan}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        data = r.json()
        v = c.post("/api/v1/billing/verify/", {"payment": data["payment"]["id"],
                                                "provider_payment_id": data["checkout"]["payment_id"],
                                                "signature": data["checkout"]["signature"]}, format="json")
        return data, v


class MockBillingTests(BillingBase):
    def test_plans_and_seed_idempotent(self):
        self.assertEqual(seed_plans()["plans_created"], 0)
        plans = self.c.get("/api/v1/billing/plans/").json()
        self.assertEqual([p["code"] for p in plans], ["pro-monthly", "pro-yearly"])

    def test_checkout_uses_server_side_price_and_mock_is_labelled(self):
        r = self.c.post("/api/v1/billing/checkout/", {"plan": "pro-monthly", "amount": 1}, format="json").json()
        self.assertEqual(r["payment"]["amount_minor"], 49900)
        self.assertTrue(r["checkout"]["mock"])
        self.assertIn("MOCK", r["checkout"]["notice"])
        self.assertEqual(self.c.post("/api/v1/billing/checkout/", {"plan": "nope"}, format="json").status_code, 400)
        Plan.objects.filter(code="pro-yearly").update(is_active=False)
        self.assertEqual(self.c.post("/api/v1/billing/checkout/", {"plan": "pro-yearly"}, format="json").status_code, 400)

    def test_verify_activates_once_and_extends_on_renewal(self):
        data, v = self.pay_mock()
        self.assertEqual((v.status_code, v.json()["status"]), (200, "PAID"))
        sub = Subscription.objects.get(user=self.user)
        end1 = sub.period_end
        again = self.c.post("/api/v1/billing/verify/", {"payment": data["payment"]["id"],
                                                         "provider_payment_id": data["checkout"]["payment_id"],
                                                         "signature": data["checkout"]["signature"]}, format="json")
        self.assertEqual(again.status_code, 200)
        sub.refresh_from_db()
        self.assertEqual(sub.period_end, end1)  # replay grants nothing
        self.pay_mock()
        sub.refresh_from_db()
        self.assertEqual(Subscription.objects.filter(user=self.user, status="ACTIVE").count(), 1)
        self.assertAlmostEqual((sub.period_end - end1).days, 30, delta=1)

    def test_bad_signature_and_other_users_payment_rejected(self):
        r = self.c.post("/api/v1/billing/checkout/", {"plan": "pro-monthly"}, format="json").json()
        bad = self.c.post("/api/v1/billing/verify/", {"payment": r["payment"]["id"], "provider_payment_id": "mock_pay_x",
                                                       "signature": "0" * 64}, format="json")
        self.assertEqual((bad.status_code, bad.json()["code"]), (400, "invalid_signature"))
        self.assertFalse(Subscription.objects.exists())
        self.assertTrue(AuditLog.objects.filter(action="payment.verify_failed").exists())
        thief = client_for(make_user("thief@example.com"))
        stolen = thief.post("/api/v1/billing/verify/", {"payment": r["payment"]["id"], "provider_payment_id": r["checkout"]["payment_id"],
                                                         "signature": r["checkout"]["signature"]}, format="json")
        self.assertEqual(stolen.status_code, 404)

    def test_only_candidates_can_buy_and_login_required(self):
        rec = client_for(make_user("r@example.com", role=Role.RECRUITER))
        self.assertEqual(rec.post("/api/v1/billing/checkout/", {"plan": "pro-monthly"}, format="json").status_code, 403)
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/v1/billing/plans/").status_code, 401)

    def test_cancel_marks_end_of_period_and_expiry_is_lazy(self):
        self.pay_mock()
        self.assertTrue(self.c.post("/api/v1/billing/subscription/cancel/").json()["cancel_at_period_end"])
        Subscription.objects.update(period_end=timezone.now() - timedelta(seconds=1))
        self.assertIsNone(services.active_subscription(self.user))
        self.assertEqual(Subscription.objects.get().status, "EXPIRED")
        self.assertEqual(self.c.post("/api/v1/billing/subscription/cancel/").status_code, 409)


class EntitlementTests(BillingBase):
    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        engine.ensure_default_template()
        cls.role = JobRole.objects.filter(category__code="IT").first()

    def start(self):
        return self.c.post("/api/v1/interviews/", {"role": str(self.role.public_id)}, format="json")

    def test_free_limit_blocks_then_subscription_unlocks(self):
        give_resume(self.user)
        PlatformSetting.objects.create(key="free_interviews_per_month", value=1)
        first = self.start()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(self.start().status_code, 200)  # resuming the open attempt is not a new interview
        self.c.post(f"/api/v1/interviews/{first.json()['id']}/end/")
        blocked = self.start()
        self.assertEqual((blocked.status_code, blocked.json()["code"]), (402, "plan_limit"))
        self.pay_mock()
        self.assertEqual(self.start().status_code, 201)
        sub = self.c.get("/api/v1/billing/subscription/").json()
        self.assertEqual(sub["entitlements"]["plan"], "pro-monthly")
        self.assertIsNone(sub["entitlements"]["interviews_limit"])

    def test_limited_plan_counts_from_period_start(self):
        Plan.objects.filter(code="pro-monthly").update(interviews_per_period=2)
        self.pay_mock()
        e = services.entitlements(self.user)
        self.assertEqual((e["interviews_limit"], e["interviews_remaining"]), (2, 2))


def rz(transport=None, webhook="whsec"):
    return RazorpayProvider(key_id="rzp_test_x", key_secret="shh", webhook_secret=webhook, transport=transport)


class RazorpayAdapterTests(SimpleTestCase):
    def test_create_order_calls_api_with_basic_auth_and_hides_secret(self):
        seen = {}

        def handler(request):
            seen["auth"], seen["body"] = request.headers["authorization"], json.loads(request.content)
            return httpx.Response(200, json={"id": "order_ABC", "amount": 49900})

        order = rz(httpx.MockTransport(handler)).create_order(amount_minor=49900, currency="INR", receipt="r1")
        self.assertTrue(seen["auth"].startswith("Basic "))
        self.assertEqual(seen["body"], {"amount": 49900, "currency": "INR", "receipt": "r1"})
        self.assertEqual(order["order_id"], "order_ABC")
        self.assertNotIn("shh", json.dumps(order))
        self.assertEqual(order["client"]["key_id"], "rzp_test_x")

    def test_api_errors_are_wrapped(self):
        with self.assertRaises(PaymentError):
            rz(httpx.MockTransport(lambda r: httpx.Response(401))).create_order(amount_minor=1, currency="INR", receipt="r")
        with self.assertRaises(PaymentError):
            RazorpayProvider(key_id="", key_secret="")

    def test_payment_signature(self):
        p = rz()
        good = hmac.new(b"shh", b"order_1|pay_1", hashlib.sha256).hexdigest()
        self.assertTrue(p.verify_payment(order_id="order_1", payment_id="pay_1", signature=good))
        self.assertFalse(p.verify_payment(order_id="order_1", payment_id="pay_2", signature=good))
        self.assertFalse(p.verify_payment(order_id="order_1", payment_id="pay_1", signature=""))

    def test_webhook_signature_and_parsing(self):
        p = rz()
        body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_1"}}}}).encode()
        sig = hmac.new(b"whsec", body, hashlib.sha256).hexdigest()
        self.assertTrue(p.verify_webhook(body=body, signature=sig))
        self.assertFalse(p.verify_webhook(body=body + b" ", signature=sig))
        self.assertFalse(rz(webhook="").verify_webhook(body=body, signature=sig))
        self.assertEqual(p.parse_webhook(body), ("payment.captured", "order_1", "pay_1"))
        self.assertIsNone(p.parse_webhook(b'{"event":"refund.created"}'))
        self.assertIsNone(p.parse_webhook(b"junk"))


@override_settings(PAYMENT_PROVIDER="razorpay", RAZORPAY_KEY_ID="rzp_test_x", RAZORPAY_KEY_SECRET="shh",
                   RAZORPAY_WEBHOOK_SECRET="whsec")
class RazorpayFlowTests(BillingBase):
    def webhook(self, payment, payment_id="pay_9", secret=b"whsec", event="payment.captured"):
        body = json.dumps({"event": event, "payload": {"payment": {"entity": {"id": payment_id, "order_id": payment.provider_order_id}}}}).encode()
        sig = hmac.new(secret, body, hashlib.sha256).hexdigest()
        return self.client.post("/api/v1/billing/webhooks/razorpay/", data=body, content_type="application/json",
                                HTTP_X_RAZORPAY_SIGNATURE=sig)

    def make_payment(self):
        plan = Plan.objects.get(code="pro-monthly")
        return Payment.objects.create(user=self.user, plan=plan, amount_minor=plan.price_minor, currency="INR",
                                      provider="razorpay", provider_order_id="order_77")

    def test_webhook_activates_idempotently_and_rejects_forgeries(self):
        payment = self.make_payment()
        self.assertEqual(self.webhook(payment, secret=b"wrong").status_code, 400)
        self.assertFalse(Subscription.objects.exists())
        self.assertEqual(self.webhook(payment).status_code, 200)
        end = Subscription.objects.get().period_end
        self.assertEqual(self.webhook(payment).status_code, 200)  # Razorpay retries: must not extend again
        self.assertEqual(Subscription.objects.get().period_end, end)
        self.assertEqual(Payment.objects.get().provider_payment_id, "pay_9")
        self.assertEqual(self.webhook(payment, event="refund.created").status_code, 200)

    def test_client_side_verify_with_real_signature(self):
        payment = self.make_payment()
        sig = hmac.new(b"shh", b"order_77|pay_5", hashlib.sha256).hexdigest()
        r = self.c.post("/api/v1/billing/verify/", {"payment": str(payment.public_id), "provider_payment_id": "pay_5",
                                                     "signature": sig}, format="json")
        self.assertEqual((r.status_code, r.json()["status"]), (200, "PAID"))

    def test_mock_signature_not_accepted_by_razorpay(self):
        payment = self.make_payment()
        r = self.c.post("/api/v1/billing/verify/", {"payment": str(payment.public_id), "provider_payment_id": "mock_pay_1",
                                                     "signature": "0" * 64}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_factory(self):
        self.assertEqual(get_payment_provider().name, "razorpay")
