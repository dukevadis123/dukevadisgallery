from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse


def send_order_status_email(order):
    """Send order status change notification to the buyer"""
    subject_map = {
        "confirmed": "Order Confirmed – DukeVadis Gallery",
        "processing": "Your Order is Being Processed – DukeVadis Gallery",
        "shipped": "Your Order Has Shipped! – DukeVadis Gallery",
        "delivered": "Order Delivered – DukeVadis Gallery",
        "cancelled": "Order Cancelled – DukeVadis Gallery",
    }

    subject = subject_map.get(order.status, f"Order Update – {order.get_status_display()}")

    items_html = "".join(
        f"<tr><td style='padding:8px 12px;border-bottom:1px solid #eee'>{oi.artwork_title}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #eee;text-align:center'>{oi.quantity}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #eee;text-align:right'>&pound;{oi.subtotal}</td></tr>"
        for oi in order.order_items.all()
    )

    track_url = settings.BASE_URL.rstrip("/") + reverse("orders:order-track") + f"?order_id={order.pk}&email={order.buyer_email}"

    html_message = f"""
    <div style="max-width:600px;margin:0 auto;font-family:'Inter',Arial,sans-serif;background:#0f0f12;color:#fff;padding:40px;border-radius:16px;">
      <div style="text-align:center;margin-bottom:32px;">
        <h1 style="color:#d4af37;font-size:24px;font-weight:700;letter-spacing:2px;margin:0;">DUKEVADIS</h1>
        <p style="color:#888;font-size:13px;margin:8px 0 0;">Gallery</p>
      </div>
      <div style="text-align:center;margin-bottom:32px;">
        <div style="width:64px;height:64px;border-radius:50%;background:rgba(212,175,55,0.1);margin:0 auto 16px;display:flex;align-items:center;justify-content:center;">
          <span style="font-size:28px;">{'&#9989;' if order.status == 'delivered' else '&#128230;' if order.status == 'shipped' else '&#128179;'}</span>
        </div>
        <h2 style="color:#fff;font-size:20px;margin:0 0 8px;">{subject}</h2>
        <p style="color:#aaa;font-size:14px;margin:0;">Order #{order.pk}</p>
      </div>
      <table style="width:100%;border-collapse:collapse;margin-bottom:24px;background:rgba(255,255,255,0.03);border-radius:12px;overflow:hidden;">
        <thead>
          <tr style="background:rgba(212,175,55,0.08);">
            <th style="padding:10px 12px;text-align:left;color:#d4af37;font-size:12px;text-transform:uppercase;letter-spacing:1px;">Item</th>
            <th style="padding:10px 12px;text-align:center;color:#d4af37;font-size:12px;text-transform:uppercase;letter-spacing:1px;">Qty</th>
            <th style="padding:10px 12px;text-align:right;color:#d4af37;font-size:12px;text-transform:uppercase;letter-spacing:1px;">Total</th>
          </tr>
        </thead>
        <tbody>
          {items_html}
        </tbody>
        <tfoot>
          <tr><td colspan="2" style="padding:10px 12px;text-align:right;color:#888;font-size:13px;">Subtotal</td><td style="padding:10px 12px;text-align:right;color:#fff;">&pound;{order.subtotal}</td></tr>
          <tr><td colspan="2" style="padding:10px 12px;text-align:right;color:#888;font-size:13px;">Shipping</td><td style="padding:10px 12px;text-align:right;color:#fff;">&pound;{order.shipping_cost}</td></tr>
          <tr><td colspan="2" style="padding:10px 12px;text-align:right;color:#888;font-size:13px;">VAT (20%)</td><td style="padding:10px 12px;text-align:right;color:#fff;">&pound;{order.tax_amount}</td></tr>
          <tr style="border-top:2px solid #d4af37;"><td colspan="2" style="padding:10px 12px;text-align:right;color:#d4af37;font-weight:700;font-size:15px;">Total</td><td style="padding:10px 12px;text-align:right;color:#d4af37;font-weight:700;font-size:15px;">&pound;{order.amount}</td></tr>
        </tfoot>
      </table>
      <div style="text-align:center;margin:24px 0;">
        <a href="{track_url}" style="display:inline-block;background:#d4af37;color:#000;padding:12px 32px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;">Track Your Order</a>
      </div>
      <p style="color:#666;font-size:12px;text-align:center;margin-top:32px;">DukeVadis Gallery &middot; 31 Brent, Tinkers Bridge, Milton Keynes, MK6 3DL, United Kingdom</p>
    </div>
    """

    send_mail(
        subject=subject,
        message=f"Order #{order.pk} status: {order.get_status_display()}\n\nView your order: {track_url}",
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.buyer_email],
        fail_silently=True,
    )
