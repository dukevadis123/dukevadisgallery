import json
import stripe

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import generics, permissions

from apps.gallery.models import Artwork, FrameOption, PrintOption

from .forms import InquiryForm
from .models import Cart, CartItem, Inquiry, Order, OrderItem, ShippingRate
from .payments import create_checkout_session, verify_webhook_signature
from .paypal import capture_paypal_order, create_paypal_order
from .serializers import InquirySerializer, OrderSerializer


def get_or_create_cart(request):
    """Get or create cart for current user/session"""
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        if request.session.session_key and not cart.session_key:
            cart.merge_session_cart(request.session.session_key)
            cart.session_key = request.session.session_key
            cart.save()
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        cart, _ = Cart.objects.get_or_create(session_key=session_key, user=None)
    return cart


class CartView(View):
    """Display shopping cart with shipping selector"""
    template_name = "orders/cart.html"

    def get(self, request):
        cart = get_or_create_cart(request)
        shipping_rates = ShippingRate.objects.filter(is_active=True)
        return render(request, self.template_name, {
            "cart": cart,
            "shipping_rates": shipping_rates,
        })

    def post(self, request):
        cart = get_or_create_cart(request)
        action = request.POST.get("action")

        if action == "set_shipping":
            rate_id = request.POST.get("shipping_rate_id")
            if rate_id:
                try:
                    cart.shipping_rate = ShippingRate.objects.get(id=rate_id, is_active=True)
                    cart.save()
                except (ShippingRate.DoesNotExist, ValueError):
                    pass
            else:
                cart.shipping_rate = None
                cart.save()
        elif action == "update_quantity":
            item_id = request.POST.get("item_id")
            qty = request.POST.get("quantity", "1")
            try:
                item = CartItem.objects.get(id=item_id, cart=cart)
                qty = int(qty)
                if qty > 0:
                    if item.print_option and qty > 1:
                        messages.warning(request, "Only 1 of each print item can be ordered.")
                        qty = 1
                    item.quantity = qty
                    item.save()
                else:
                    item.delete()
            except (CartItem.DoesNotExist, ValueError):
                pass

        return redirect("orders:cart")


class AddToCartView(View):
    """Add artwork or print to cart"""

    def post(self, request, slug):
        artwork = get_object_or_404(Artwork, slug=slug)
        purchase_type = request.POST.get("purchase_type", "original")
        print_option_id = request.POST.get("print_option_id")
        frame_option_id = request.POST.get("frame_option_id")
        quantity = int(request.POST.get("quantity", 1))

        if purchase_type == "print":
            if not artwork.has_prints:
                messages.error(request, "Prints are not available for this artwork.")
                return redirect("gallery:detail", slug=slug)
            print_option = get_object_or_404(PrintOption, id=print_option_id, artwork=artwork, is_active=True)
        else:
            print_option = None

        frame_option = None
        if frame_option_id:
            frame_option = get_object_or_404(FrameOption, id=frame_option_id, artwork=artwork)

        if quantity > 1 and not print_option:
            messages.warning(request, "Only 1 of each original artwork can be added to cart.")
            quantity = 1

        cart = get_or_create_cart(request)

        filters = {"cart": cart, "artwork": artwork, "print_option": print_option, "frame_option": frame_option}
        cart_item, created = CartItem.objects.get_or_create(
            **filters,
            defaults={"quantity": quantity},
        )
        if not created:
            # Update quantity instead of rejecting
            cart_item.quantity = min(cart_item.quantity + quantity, 1) if not print_option else quantity
            cart_item.save()

        if print_option:
            label = f"{artwork.title} ({print_option.get_size_display()} Print)"
        else:
            label = artwork.title
        if frame_option and frame_option.frame_type != "frameless":
            label += f" + {frame_option.get_frame_type_display()}"

        if not created:
            messages.info(request, f"{label} quantity updated in your cart!")
        else:
            messages.success(request, f"{label} added to your cart!")

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "total_items": cart.total_items,
                "message": f"{label} added to cart",
            })

        return redirect("orders:cart")


class RemoveFromCartView(View):
    """Remove artwork/print from cart"""

    def post(self, request, slug):
        artwork = get_object_or_404(Artwork, slug=slug)
        cart = get_or_create_cart(request)
        print_option_id = request.POST.get("print_option_id")

        filters = {"cart": cart, "artwork": artwork}
        if print_option_id:
            filters["print_option_id"] = print_option_id

        items = CartItem.objects.filter(**filters)
        deleted_count = items.count()
        items.delete()

        if deleted_count:
            messages.success(request, "Item removed from cart")

        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({
                "success": True,
                "total_items": cart.total_items,
                "total_amount": str(cart.total_amount),
            })

        return redirect("orders:cart")


class ClearCartView(View):
    """Clear all items from cart"""

    def post(self, request):
        cart = get_or_create_cart(request)
        cart.clear()
        messages.success(request, "Your cart has been cleared")
        return redirect("orders:cart")


class CartCheckoutView(View):
    """Elegant checkout page with order summary"""
    template_name = "orders/checkout.html"

    def get(self, request):
        cart = get_or_create_cart(request)
        if cart.items.count() == 0:
            messages.warning(request, "Your cart is empty")
            return redirect("orders:cart")

        shipping_rates = ShippingRate.objects.filter(is_active=True)
        return render(request, self.template_name, {
            "cart": cart,
            "shipping_rates": shipping_rates,
            "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
            "paypal_client_id": settings.PAYPAL_CLIENT_ID,
            "stripe_enabled": bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_PUBLISHABLE_KEY),
            "stripe_mode": getattr(settings, "STRIPE_MODE", "test"),
        })


# ---- Stripe ----

class StripeCheckoutView(View):
    def post(self, request):
        if not settings.STRIPE_SECRET_KEY or not settings.STRIPE_PUBLISHABLE_KEY:
            messages.error(request, "Stripe is not configured. Please contact the gallery.")
            return redirect("orders:checkout")
        cart = get_or_create_cart(request)
        if cart.items.count() == 0:
            messages.error(request, "Your cart is empty")
            return redirect("orders:cart")

        # Save shipping selection from checkout form
        shipping_rate_id = request.POST.get("shipping_rate_id")
        if shipping_rate_id:
            try:
                cart.shipping_rate = ShippingRate.objects.get(id=shipping_rate_id, is_active=True)
                cart.save()
            except (ShippingRate.DoesNotExist, ValueError):
                pass
        else:
            cart.shipping_rate = None
            cart.save(update_fields=["shipping_rate"])

        try:
            session = create_checkout_session(cart, request)
        except (stripe.error.StripeError, ValueError) as exc:
            messages.error(request, f"Stripe could not start checkout: {exc}")
            return redirect("orders:checkout")
        return redirect(session.url, status=303)


class StripeSuccessView(View):
    template_name = "orders/payment_success.html"

    def get(self, request):
        session_id = request.GET.get("session_id")
        if not session_id:
            messages.error(request, "Invalid session")
            return redirect("gallery:list")

        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY

        try:
            session = stripe.checkout.Session.retrieve(session_id)
        except (stripe.error.StripeError, ValueError):
            messages.error(request, "Could not verify payment session")
            return redirect("gallery:list")

        if session.payment_status != "paid":
            messages.warning(request, "Payment has not been completed yet")
            return redirect("orders:cart")

        cart = get_or_create_cart(request)

        order, created = Order.objects.get_or_create(
            stripe_payment_intent_id=session.payment_intent,
            defaults={
                "amount": cart.total_amount,
                "subtotal": cart.subtotal,
                "shipping_cost": cart.shipping_cost,
                "tax_amount": cart.tax_amount,
                "payment_method": "stripe",
                "buyer_name": session.customer_details.name or "Stripe Buyer",
                "buyer_email": session.customer_details.email or "",
                "shipping_address": (
                    session.shipping_details.address.line1 + ", " +
                    session.shipping_details.address.city
                    if session.shipping_details else ""
                ),
                "status": "confirmed",
            },
        )

        if request.user.is_authenticated:
            order.user = request.user
            order.save(update_fields=["user"])

        if created:
            self._create_order_items(order, cart)
            cart.clear()

        # Auto-generate certificates of authenticity for original artworks
        if created:
            self._generate_certificates(order)

        return render(request, self.template_name, {"order": order})

    def _generate_certificates(self, order):
        try:
            from apps.certificates.services import CertificateService
            CertificateService.generate_for_order(order)
        except Exception:
            pass

    def _create_order_items(self, order, cart):
        for item in cart.items.select_related("artwork", "print_option", "frame_option"):
            print_label = item.get_print_label() if item.print_option else ""
            frame_label = item.get_frame_label() if item.frame_option else ""
            OrderItem.objects.create(
                order=order,
                artwork=item.artwork,
                print_option_label=print_label,
                frame_label=frame_label,
                artwork_title=item.artwork.title,
                artwork_price=item.unit_price,
                quantity=item.quantity,
                subtotal=item.subtotal,
            )
            if item.print_option:
                po = item.print_option
                po.stock_quantity = max(po.stock_quantity - item.quantity, 0)
                po.save()
            else:
                item.artwork.availability_status = "sold"
                item.artwork.save()


class StripeCancelView(View):
    template_name = "orders/payment_cancelled.html"

    def get(self, request):
        cart = get_or_create_cart(request)
        return render(request, self.template_name, {"cart": cart})


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    def post(self, request):
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")

        event = verify_webhook_signature(payload, sig_header)
        if event is None:
            return JsonResponse({"error": "Invalid signature"}, status=400)

        if event["type"] == "checkout.session.completed":
            session = event["data"]["object"]
            intent_id = session.get("payment_intent")
            if session.get("payment_status") != "paid":
                return JsonResponse({"status": "received"}, status=200)

            order = Order.objects.filter(stripe_payment_intent_id=intent_id).first()
            if order:
                order.status = "confirmed"
                order.save(update_fields=["status"])
            else:
                cart_id = (session.get("metadata") or {}).get("cart_id")
                cart = Cart.objects.filter(pk=cart_id).first() if cart_id else None
                if cart and cart.items.exists():
                    customer = session.get("customer_details") or {}
                    shipping = session.get("shipping_details") or {}
                    address = shipping.get("address") or {}
                    address_parts = [
                        address.get("line1"),
                        address.get("line2"),
                        address.get("city"),
                        address.get("postal_code"),
                        address.get("country"),
                    ]
                    order = Order.objects.create(
                        user=cart.user,
                        amount=cart.total_amount,
                        subtotal=cart.subtotal,
                        shipping_cost=cart.shipping_cost,
                        tax_amount=cart.tax_amount,
                        payment_method="stripe",
                        buyer_name=customer.get("name") or "Stripe Buyer",
                        buyer_email=customer.get("email") or "",
                        shipping_address=", ".join(filter(None, address_parts)),
                        status="confirmed",
                        stripe_payment_intent_id=intent_id or "",
                    )
                    for item in cart.items.select_related("artwork", "print_option", "frame_option"):
                        OrderItem.objects.create(
                            order=order,
                            artwork=item.artwork,
                            print_option_label=item.get_print_label() if item.print_option else "",
                            frame_label=item.get_frame_label() if item.frame_option else "",
                            artwork_title=item.artwork.title,
                            artwork_price=item.unit_price,
                            quantity=item.quantity,
                            subtotal=item.subtotal,
                        )
                        if item.print_option:
                            item.print_option.stock_quantity = max(
                                item.print_option.stock_quantity - item.quantity,
                                0,
                            )
                            item.print_option.save(update_fields=["stock_quantity"])
                        else:
                            item.artwork.availability_status = "sold"
                            item.artwork.save(update_fields=["availability_status"])
                    cart.clear()

        return JsonResponse({"status": "received"}, status=200)


# ---- PayPal ----

class PayPalCreateOrderView(View):
    """Create PayPal order and return order ID"""
    def post(self, request):
        cart = get_or_create_cart(request)
        if cart.items.count() == 0:
            return JsonResponse({"error": "Cart is empty"}, status=400)

        # Save shipping selection
        shipping_rate_id = request.POST.get("shipping_rate_id") or request.GET.get("shipping_rate_id")
        if shipping_rate_id:
            try:
                cart.shipping_rate = ShippingRate.objects.get(id=shipping_rate_id, is_active=True)
                cart.save()
            except (ShippingRate.DoesNotExist, ValueError):
                pass

        try:
            paypal_order = create_paypal_order(cart, request)
            return JsonResponse({"id": paypal_order["id"]})
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class PayPalCaptureOrderView(View):
    """Capture an approved PayPal order and create local Order"""

    def post(self, request):
        paypal_order_id = request.POST.get("paypal_order_id")
        if not paypal_order_id:
            return JsonResponse({"error": "Missing paypal_order_id"}, status=400)

        try:
            capture = capture_paypal_order(paypal_order_id)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

        if capture.get("status") != "COMPLETED":
            return JsonResponse({"error": "Payment not completed"}, status=400)

        cart = get_or_create_cart(request)

        pu = capture["purchase_units"][0]
        shipping = pu.get("shipping", {})
        addr = shipping.get("address", {})
        address_parts = [addr.get("address_line_1", ""), addr.get("address_line_2", ""), addr.get("admin_area_2", "")]
        shipping_address = ", ".join(filter(None, address_parts))

        order, created = Order.objects.get_or_create(
            paypal_order_id=paypal_order_id,
            defaults={
                "amount": cart.total_amount,
                "subtotal": cart.subtotal,
                "shipping_cost": cart.shipping_cost,
                "tax_amount": cart.tax_amount,
                "payment_method": "paypal",
                "buyer_name": pu.get("shipping", {}).get("name", {}).get("full_name", "PayPal Buyer"),
                "buyer_email": capture.get("payer", {}).get("email_address", ""),
                "shipping_address": shipping_address,
                "status": "confirmed",
            },
        )

        if created:
            if request.user.is_authenticated:
                order.user = request.user
                order.save(update_fields=["user"])

            for item in cart.items.select_related("artwork", "print_option", "frame_option"):
                print_label = item.get_print_label() if item.print_option else ""
                frame_label = item.get_frame_label() if item.frame_option else ""
                OrderItem.objects.create(
                    order=order,
                    artwork=item.artwork,
                    print_option_label=print_label,
                    frame_label=frame_label,
                    artwork_title=item.artwork.title,
                    artwork_price=item.unit_price,
                    quantity=item.quantity,
                    subtotal=item.subtotal,
                )
                if item.print_option:
                    po = item.print_option
                    po.stock_quantity = max(po.stock_quantity - item.quantity, 0)
                    po.save(update_fields=["stock_quantity"])
                else:
                    item.artwork.availability_status = "sold"
                    item.artwork.save(update_fields=["availability_status"])
            cart.clear()

        cart.clear()

        # Auto-generate certificates of authenticity for original artworks
        try:
            from apps.certificates.services import CertificateService
            CertificateService.generate_for_order(order)
        except Exception:
            pass

        return JsonResponse({
            "success": True,
            "order_id": order.pk,
            "redirect_url": str(reverse("orders:payment-success")) + f"?paypal_order_id={paypal_order_id}",
        })


class PayPalSuccessView(View):
    """PayPal payment success page"""

    def get(self, request):
        paypal_order_id = request.GET.get("paypal_order_id")
        order = None
        if paypal_order_id:
            order = Order.objects.filter(paypal_order_id=paypal_order_id).first()
        return render(request, "orders/payment_success.html", {"order": order})


# ---- Legacy single artwork checkout (kept for compatibility) ----

class LegacyStripeCheckoutView(View):
    def post(self, request, slug):
        artwork = get_object_or_404(Artwork, slug=slug)
        if not artwork.is_for_sale or artwork.availability_status != "available":
            messages.error(request, "This artwork is not available for purchase.")
            return redirect("gallery:detail", slug=slug)

        cart = get_or_create_cart(request)
        cart_item, _ = CartItem.objects.get_or_create(cart=cart, artwork=artwork)

        session = create_checkout_session(cart, request)
        return redirect(session.url, status=303)


# ---- Inquiry views ----

class CreateInquiryView(View):
    template_name = "orders/inquiry_form.html"

    def get(self, request, slug=None):
        artwork = None
        if slug:
            artwork = get_object_or_404(Artwork, slug=slug)
        form = InquiryForm()
        return render(request, self.template_name, {"form": form, "artwork": artwork})

    def post(self, request, slug=None):
        artwork = None
        if slug:
            artwork = get_object_or_404(Artwork, slug=slug)
        form = InquiryForm(request.POST)
        if form.is_valid():
            inquiry = form.save(commit=False)
            if artwork:
                inquiry.artwork = artwork
            if request.user.is_authenticated:
                inquiry.user = request.user
            inquiry.save()
            messages.success(request, "Your inquiry has been submitted. We will contact you soon.")
            return redirect("gallery:list")
        return render(request, self.template_name, {"form": form, "artwork": artwork})


class InquiryHistoryView(LoginRequiredMixin, View):
    template_name = "orders/inquiry_history.html"

    def get(self, request):
        inquiries = Inquiry.objects.filter(user=request.user)
        return render(request, self.template_name, {"inquiries": inquiries})


# ---- Order tracking ----

class OrderHistoryView(LoginRequiredMixin, View):
    template_name = "orders/order_history.html"

    def get(self, request):
        orders = Order.objects.filter(user=request.user)
        return render(request, self.template_name, {"orders": orders})


class OrderTrackView(View):
    template_name = "orders/order_track.html"

    def get(self, request):
        order = None
        order_id = request.GET.get("order_id")
        email = request.GET.get("email")
        if order_id and email:
            try:
                order = Order.objects.get(pk=order_id, buyer_email=email)
            except (Order.DoesNotExist, ValueError):
                messages.error(request, "No order found with that ID and email.")
        return render(request, self.template_name, {"order": order})


# ---- API views -----

class CreateInquiryAPIView(generics.CreateAPIView):
    queryset = Inquiry.objects.all()
    permission_classes = (permissions.AllowAny,)
    serializer_class = InquirySerializer


class OrderListAPIView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)


class CartAPIView(View):
    """API for cart operations"""

    def get(self, request):
        cart = get_or_create_cart(request)
        return JsonResponse({
            "total_items": cart.total_items,
            "total_amount": str(cart.total_amount),
            "items": [
                {
                    "id": item.id,
                    "artwork_id": item.artwork.id,
                    "artwork_title": item.artwork.title,
                    "artwork_slug": item.artwork.slug,
                    "artwork_price": str(item.unit_price),
                    "artwork_image": item.artwork.main_image.url if item.artwork.main_image else "",
                    "print_label": item.get_print_label() if item.print_option else "",
                    "frame_label": item.get_frame_label() if item.frame_option else "",
                    "quantity": item.quantity,
                    "subtotal": str(item.subtotal),
                }
                for item in cart.items.select_related("artwork", "print_option", "frame_option")
            ]
        })
