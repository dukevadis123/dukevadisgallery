from decimal import Decimal

import stripe
from django.conf import settings
from django.urls import reverse

stripe.api_key = settings.STRIPE_SECRET_KEY


def create_checkout_session(cart, request):
    """Create Stripe checkout session for cart items with shipping & tax"""
    success_url = request.build_absolute_uri(reverse("orders:payment-success")) + "?session_id={CHECKOUT_SESSION_ID}"
    cancel_url = request.build_absolute_uri(reverse("orders:payment-cancelled"))

    line_items = []
    artwork_ids = []

    for item in cart.items.select_related("artwork", "print_option", "frame_option"):
        label = item.artwork.title
        if item.print_option:
            label += f" (Print: {item.get_print_label()})"
        if item.frame_option and item.frame_option.frame_type != "frameless":
            label += f" + {item.get_frame_label()}"
        line_items.append({
            "price_data": {
                "currency": "gbp",
                "product_data": {
                    "name": label,
                    "description": f"{item.artwork.get_category_display()} \u2013 {item.artwork.year_created}",
                    "images": [request.build_absolute_uri(item.artwork.main_image.url)] if item.artwork.main_image else [],
                },
                "unit_amount": int(item.unit_price * Decimal("100")),
            },
            "quantity": item.quantity,
        })
        artwork_ids.append(str(item.artwork.id))

    # Shipping line item
    shipping_method = request.POST.get("shipping_method") or getattr(cart, "shipping_rate_id", None)
    if shipping_method:
        try:
            from .models import ShippingRate
            rate = ShippingRate.objects.get(id=shipping_method, is_active=True)
            line_items.append({
                "price_data": {
                    "currency": "gbp",
                    "product_data": {"name": f"Shipping: {rate.name}"},
                    "unit_amount": int(rate.price * Decimal("100")),
                },
                "quantity": 1,
            })
        except (ShippingRate.DoesNotExist, ValueError):
            pass

    # Tax line item
    if cart.tax_amount > 0:
        line_items.append({
            "price_data": {
                "currency": "gbp",
                "product_data": {"name": "VAT (20%)"},
                "unit_amount": int(cart.tax_amount * Decimal("100")),
            },
            "quantity": 1,
        })

    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=line_items,
        customer_email=request.user.email if request.user.is_authenticated else None,
        shipping_address_collection={"allowed_countries": ["GB", "US", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "CH"]},
        metadata={
            "cart_id": str(cart.id),
            "artwork_ids": ",".join(artwork_ids),
            "shipping_rate_id": str(cart.shipping_rate_id) if cart.shipping_rate_id else "",
            "payment_method": "stripe",
        },
        success_url=success_url,
        cancel_url=cancel_url,
    )
    return session


def verify_webhook_signature(payload, sig_header):
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
        return event
    except (ValueError, stripe.error.SignatureVerificationError):
        return None
