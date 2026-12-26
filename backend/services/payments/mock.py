"""Development-only provider. No money moves. The UI labels it clearly, and production settings refuse it."""
import hashlib
import hmac
import uuid

from django.conf import settings

from .base import PaymentProvider


def _sig(order_id, payment_id):
    return hmac.new(settings.SECRET_KEY.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


class MockProvider(PaymentProvider):
    name = "mock"
    is_mock = True

    def create_order(self, *, amount_minor, currency, receipt):
        order_id = f"mock_order_{uuid.uuid4().hex[:16]}"
        payment_id = f"mock_pay_{uuid.uuid4().hex[:16]}"
        return {"order_id": order_id, "client": {"provider": "mock", "mock": True, "payment_id": payment_id,
                                                  "signature": _sig(order_id, payment_id),
                                                  "notice": "MOCK PAYMENT: no money is charged."}}

    def verify_payment(self, *, order_id, payment_id, signature):
        return payment_id.startswith("mock_pay_") and hmac.compare_digest(_sig(order_id, payment_id), signature or "")

    def verify_webhook(self, *, body, signature):
        return False  # the mock provider has no webhooks

    def parse_webhook(self, body):
        return None
