"""Razorpay adapter written against the public REST API and signature scheme. NOT exercised against a live Razorpay
account in this repo: test with Razorpay test-mode keys before going live."""
import hashlib
import hmac
import json

import httpx

from .base import PaymentError, PaymentProvider


class RazorpayProvider(PaymentProvider):
    name = "razorpay"

    def __init__(self, *, key_id, key_secret, webhook_secret="", timeout=20, transport=None):
        if not key_id or not key_secret:
            raise PaymentError("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET must be set.")
        self.key_id, self.key_secret, self.webhook_secret = key_id, key_secret, webhook_secret
        self.timeout, self.transport = timeout, transport

    def create_order(self, *, amount_minor, currency, receipt):
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport, auth=(self.key_id, self.key_secret)) as c:
                r = c.post("https://api.razorpay.com/v1/orders",
                           json={"amount": amount_minor, "currency": currency, "receipt": receipt[:40]})
        except httpx.HTTPError as exc:
            raise PaymentError(f"Could not reach Razorpay: {type(exc).__name__}") from exc
        if r.status_code >= 400:
            raise PaymentError(f"Razorpay returned HTTP {r.status_code}.")
        try:
            order_id = r.json()["id"]
        except (KeyError, ValueError, TypeError) as exc:
            raise PaymentError("Unexpected response from Razorpay.") from exc
        return {"order_id": order_id, "client": {"provider": "razorpay", "key_id": self.key_id, "order_id": order_id,  # key_id is public
                                                  "amount": amount_minor, "currency": currency}}

    def verify_payment(self, *, order_id, payment_id, signature):
        expected = hmac.new(self.key_secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature or "")

    def verify_webhook(self, *, body, signature):
        if not self.webhook_secret:
            return False
        expected = hmac.new(self.webhook_secret.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature or "")

    def parse_webhook(self, body):
        try:
            data = json.loads(body)
            event = data["event"]
            if event not in ("payment.captured", "order.paid"):
                return None
            entity = data["payload"]["payment"]["entity"]
            return event, entity["order_id"], entity["id"]
        except (KeyError, ValueError, TypeError):
            return None
