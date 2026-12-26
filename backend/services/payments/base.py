class PaymentError(Exception):
    pass


class PaymentProvider:
    name = "provider"
    is_mock = False

    def create_order(self, *, amount_minor: int, currency: str, receipt: str) -> dict:
        """Returns {"order_id": str, "client": {...data the browser checkout needs, never secrets...}}."""
        raise NotImplementedError

    def verify_payment(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        raise NotImplementedError

    def verify_webhook(self, *, body: bytes, signature: str) -> bool:
        raise NotImplementedError

    def parse_webhook(self, body: bytes):
        """Returns (event, order_id, payment_id) or None when the event is irrelevant."""
        raise NotImplementedError
