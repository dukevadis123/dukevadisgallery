from decimal import Decimal

from django.db import models
from django.conf import settings


class ShippingRate(models.Model):
    name = models.CharField(max_length=100, help_text="e.g. Standard Shipping, Express Delivery")
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    estimated_days = models.CharField(max_length=50, blank=True, help_text="e.g. 3-5 business days")
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "price"]
        verbose_name = "Shipping Rate"
        verbose_name_plural = "Shipping Rates"

    def __str__(self):
        return f"{self.name} — £{self.price}"


class Cart(models.Model):
    """Shopping cart - either session-based (anonymous) or user-based"""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="cart",
    )
    session_key = models.CharField(max_length=40, null=True, blank=True, db_index=True)
    shipping_rate = models.ForeignKey(
        ShippingRate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Cart"
        verbose_name_plural = "Carts"

    def __str__(self):
        user_str = self.user.email if self.user else f"Session: {self.session_key[:10]}"
        return f"Cart #{self.pk} ({user_str})"

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        return sum(item.subtotal for item in self.items.all())

    @property
    def shipping_cost(self):
        return self.shipping_rate.price if self.shipping_rate else Decimal("0")

    @property
    def tax_amount(self):
        """UK VAT 20% on subtotal + shipping"""
        rate = Decimal(str(getattr(settings, "TAX_RATE", "0.20")))
        return (self.subtotal + self.shipping_cost) * rate

    @property
    def total_amount(self):
        return self.subtotal + self.shipping_cost + self.tax_amount

    def clear(self):
        self.items.all().delete()

    def merge_session_cart(self, session_key):
        """Merge anonymous cart items into user cart on login"""
        if not self.user:
            return
        session_cart = Cart.objects.filter(session_key=session_key).first()
        if not session_cart:
            return
        for item in session_cart.items.all():
            existing = self.items.filter(artwork=item.artwork).first()
            if existing:
                existing.quantity += item.quantity
                existing.save()
            else:
                item.cart = self
                item.save()
        session_cart.delete()


class CartItem(models.Model):
    """Item in a shopping cart"""
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.CASCADE)
    print_option = models.ForeignKey(
        "gallery.PrintOption",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cart_items",
    )
    frame_option = models.ForeignKey(
        "gallery.FrameOption",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cart Item"
        verbose_name_plural = "Cart Items"

    def __str__(self):
        parts = [self.artwork.title]
        if self.print_option:
            parts.append(f"[{self.get_print_label()}]")
        if self.frame_option and self.frame_option.frame_type != "frameless":
            parts.append(f"+{self.get_frame_label()}")
        return f"{' '.join(parts)} x{self.quantity}"

    @property
    def unit_price(self):
        price = Decimal("0")
        if self.print_option:
            price = self.print_option.price
        else:
            price = self.artwork.original_price if self.artwork.original_price else self.artwork.price
        if self.frame_option:
            price += self.frame_option.price
        return price

    @property
    def subtotal(self):
        return self.unit_price * self.quantity

    def get_print_label(self):
        if not self.print_option:
            return ""
        return f"{self.print_option.get_size_display()} · {self.print_option.get_material_display()} ({self.print_option.get_finish_display()})"

    def get_frame_label(self):
        if not self.frame_option or self.frame_option.frame_type == "frameless":
            return ""
        return self.frame_option.get_frame_type_display()


class Inquiry(models.Model):
    STATUS_CHOICES = [
        ("new", "New"),
        ("read", "Read"),
        ("replied", "Replied"),
        ("closed", "Closed"),
    ]

    artwork = models.ForeignKey(
        "gallery.Artwork",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inquiries",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inquiries",
    )
    name = models.CharField(max_length=255)
    email = models.EmailField()
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Inquiry"
        verbose_name_plural = "Inquiries"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Inquiry #{self.pk} - {self.name}"


class Order(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("processing", "Processing"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("stripe", "Stripe"),
        ("paypal", "PayPal"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    inquiry = models.OneToOneField(
        Inquiry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default="stripe")
    buyer_name = models.CharField(max_length=255)
    buyer_email = models.EmailField()
    shipping_address = models.TextField(blank=True)

    # Financial breakdown
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    # Payment IDs
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True)
    paypal_order_id = models.CharField(max_length=255, blank=True)

    notes = models.TextField(blank=True)
    tracking_number = models.CharField(max_length=255, blank=True)
    tracking_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Order"
        verbose_name_plural = "Orders"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.pk} - {self.buyer_name}"

    @property
    def items_count(self):
        return self.order_items.count()


class OrderItem(models.Model):
    """Individual item in an order"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="order_items")
    artwork = models.ForeignKey("gallery.Artwork", on_delete=models.SET_NULL, null=True)
    print_option_label = models.CharField(max_length=255, blank=True, help_text="Snapshot of print option details")
    frame_label = models.CharField(max_length=50, blank=True, help_text="Snapshot of frame details")
    artwork_title = models.CharField(max_length=255)
    artwork_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "Order Item"
        verbose_name_plural = "Order Items"

    def __str__(self):
        label = f" [{self.print_option_label}]" if self.print_option_label else ""
        frame = f" +{self.frame_label}" if self.frame_label else ""
        return f"{self.artwork_title}{label}{frame} x{self.quantity}"

    def save(self, *args, **kwargs):
        if self.artwork:
            self.artwork_title = self.artwork.title
        self.subtotal = self.artwork_price * self.quantity
        super().save(*args, **kwargs)