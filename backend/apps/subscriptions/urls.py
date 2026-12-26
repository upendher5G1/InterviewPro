from django.urls import path

from . import views

urlpatterns = [
    path("plans/", views.Plans.as_view(), name="billing-plans"),
    path("subscription/", views.MySubscription.as_view(), name="billing-subscription"),
    path("subscription/cancel/", views.CancelSubscription.as_view(), name="billing-cancel"),
    path("checkout/", views.Checkout.as_view(), name="billing-checkout"),
    path("verify/", views.VerifyPayment.as_view(), name="billing-verify"),
    path("payments/", views.PaymentHistory.as_view(), name="billing-payments"),
    path("webhooks/razorpay/", views.RazorpayWebhook.as_view(), name="billing-webhook-razorpay"),
]
