import json
from decimal import Decimal

import requests
from django.conf import settings


def _get_access_token():
    """Get PayPal OAuth 2.0 access token"""
    resp = requests.post(
        settings.PAYPAL_API_BASE + "/v1/oauth2/token",
        headers={"Accept": "application/json", "Accept-Language": "en_US"},
        data={"grant_type": "client_credentials"},
        auth=(settings.PAYPAL_CLIENT_ID, settings.PAYPAL_CLIENT_SECRET),
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def create_paypal_order(cart, request):
    """Create a PayPal order from cart contents"""
    access_token = _get_access_token()
    items = []

    for item in cart.items.select_related("artwork", "print_option", "frame_option"):
        label = item.artwork.title
        if item.print_option:
            label += f" (Print: {item.get_print_label()})"
        if item.frame_option and item.frame_option.frame_type != "frameless":
            label += f" + {item.get_frame_label()}"
        items.append({
            "name": label[:127],
            "description": f"{item.artwork.get_category_display()} - {item.artwork.year_created}",
            "quantity": str(item.quantity),
            "unit_amount": {"currency_code": "GBP", "value": f"{item.unit_price:.2f}"},
        })

    # Shipping
    shipping_cost = Decimal("0")
    if cart.shipping_rate:
        shipping_cost = cart.shipping_rate.price
        items.append({
            "name": f"Shipping: {cart.shipping_rate.name}",
            "description": cart.shipping_rate.description or cart.shipping_rate.estimated_days,
            "quantity": "1",
            "unit_amount": {"currency_code": "GBP", "value": f"{shipping_cost:.2f}"},
        })

    # Tax
    tax_amount = cart.tax_amount
    if tax_amount > 0:
        items.append({
            "name": "VAT (20%)",
            "quantity": "1",
            "unit_amount": {"currency_code": "GBP", "value": f"{tax_amount:.2f}"},
        })

    total = cart.subtotal + shipping_cost + tax_amount

    order_data = {
        "intent": "CAPTURE",
        "purchase_units": [{
            "reference_id": str(cart.id),
            "description": f"DukeVadis Gallery Order (Cart #{cart.id})",
            "amount": {
                "currency_code": "GBP",
                "value": f"{total:.2f}",
                "breakdown": {
                    "item_total": {"currency_code": "GBP", "value": f"{cart.subtotal:.2f}"},
                    "shipping": {"currency_code": "GBP", "value": f"{shipping_cost:.2f}"},
                    "tax_total": {"currency_code": "GBP", "value": f"{tax_amount:.2f}"},
                },
            },
            "items": items,
        }],
        "application_context": {
            "brand_name": "DukeVadis Gallery",
            "shipping_preference": "GET_FROM_FILE",
            "user_action": "PAY_NOW",
            "return_url": request.build_absolute_uri("/orders/payment/paypal-success/"),
            "cancel_url": request.build_absolute_uri("/orders/payment/cancelled/"),
        },
    }

    resp = requests.post(
        settings.PAYPAL_API_BASE + "/v2/checkout/orders",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
        data=json.dumps(order_data),
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def capture_paypal_order(order_id):
    """Capture an approved PayPal order"""
    access_token = _get_access_token()
    resp = requests.post(
        settings.PAYPAL_API_BASE + f"/v2/checkout/orders/{order_id}/capture",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()
