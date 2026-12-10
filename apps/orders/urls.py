from django.urls import path
from . import views

app_name = "orders"

urlpatterns = [
    # Cart
    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/add/<slug:slug>/", views.AddToCartView.as_view(), name="add-to-cart"),
    path("cart/remove/<slug:slug>/", views.RemoveFromCartView.as_view(), name="remove-from-cart"),
    path("cart/clear/", views.ClearCartView.as_view(), name="clear-cart"),
    path("cart/checkout/", views.CartCheckoutView.as_view(), name="checkout"),
    path("cart/api/", views.CartAPIView.as_view(), name="cart-api"),

    # Stripe
    path("stripe/checkout/", views.StripeCheckoutView.as_view(), name="stripe-checkout"),
    path("payment/success/", views.StripeSuccessView.as_view(), name="payment-success"),
    path("payment/cancelled/", views.StripeCancelView.as_view(), name="payment-cancelled"),
    path("webhook/stripe/", views.StripeWebhookView.as_view(), name="stripe-webhook"),

    # PayPal
    path("paypal/create-order/", views.PayPalCreateOrderView.as_view(), name="paypal-create-order"),
    path("paypal/capture-order/", views.PayPalCaptureOrderView.as_view(), name="paypal-capture-order"),
    path("payment/paypal-success/", views.PayPalSuccessView.as_view(), name="paypal-success"),

    # Legacy (single artwork)
    path("buy/<slug:slug>/", views.LegacyStripeCheckoutView.as_view(), name="checkout-legacy"),

    # Inquiry
    path("inquiry/<slug:slug>/", views.CreateInquiryView.as_view(), name="inquiry"),
    path("inquiry/", views.CreateInquiryView.as_view(), name="inquiry-general"),
    path("history/", views.InquiryHistoryView.as_view(), name="history"),

    # Orders
    path("orders/", views.OrderHistoryView.as_view(), name="order-history"),
    path("track/", views.OrderTrackView.as_view(), name="order-track"),

    # API
    path("api/inquiries/", views.CreateInquiryAPIView.as_view(), name="api-inquiry"),
    path("api/orders/", views.OrderListAPIView.as_view(), name="api-orders"),
]
