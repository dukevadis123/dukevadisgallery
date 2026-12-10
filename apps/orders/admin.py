from django.contrib import admin
from .models import Cart, CartItem, Inquiry, Order, OrderItem, ShippingRate


@admin.register(ShippingRate)
class ShippingRateAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "estimated_days", "is_active", "order")
    list_editable = ("order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("pk", "user", "session_key", "total_items", "subtotal", "shipping_rate", "total_amount", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__email", "session_key")


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("pk", "cart", "artwork", "print_option", "quantity", "unit_price", "subtotal", "added_at")
    list_filter = ("added_at",)
    search_fields = ("artwork__title",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1
    readonly_fields = ("artwork_title", "artwork_price", "subtotal")


class OrderInline(admin.StackedInline):
    model = Order
    extra = 0
    readonly_fields = ("subtotal", "shipping_cost", "tax_amount", "amount", "created_at")
    can_delete = False


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ("pk", "name", "email", "artwork", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("name", "email", "message")
    inlines = [OrderInline]
    readonly_fields = ("created_at",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("pk", "buyer_name", "amount", "status", "payment_method", "items_count", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("buyer_name", "buyer_email", "stripe_payment_intent_id", "paypal_order_id")
    readonly_fields = ("subtotal", "shipping_cost", "tax_amount", "amount", "created_at")
    fieldsets = [
        ("Customer", {"fields": ["user", "buyer_name", "buyer_email", "shipping_address"]}),
        ("Financial", {"fields": ["subtotal", "shipping_cost", "tax_amount", "amount", "payment_method"]}),
        ("Payment IDs", {"fields": ["stripe_payment_intent_id", "paypal_order_id"]}),
        ("Fulfillment", {"fields": ["status", "tracking_number", "tracking_url", "notes"]}),
        ("Audit", {"fields": ["created_at"]}),
    ]
    inlines = [OrderItemInline]