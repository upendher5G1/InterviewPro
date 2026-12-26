"""Payment providers behind one interface. "mock" never moves money and is refused in production settings."""
from django.conf import settings

from .base import PaymentError, PaymentProvider


def get_payment_provider(transport=None) -> PaymentProvider:
    if settings.PAYMENT_PROVIDER == "mock":
        from .mock import MockProvider
        return MockProvider()
    if settings.PAYMENT_PROVIDER == "razorpay":
        from .razorpay import RazorpayProvider
        return RazorpayProvider(key_id=settings.RAZORPAY_KEY_ID, key_secret=settings.RAZORPAY_KEY_SECRET,
                                webhook_secret=settings.RAZORPAY_WEBHOOK_SECRET, transport=transport)
    raise PaymentError(f"Unknown PAYMENT_PROVIDER '{settings.PAYMENT_PROVIDER}'.")


__all__ = ["get_payment_provider", "PaymentError", "PaymentProvider"]
