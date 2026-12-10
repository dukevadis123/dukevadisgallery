from rest_framework import serializers
from .models import Inquiry, Order


class InquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = Inquiry
        fields = (
            "id", "artwork", "name", "email",
            "message", "status", "created_at",
        )
        read_only_fields = ("id", "status", "created_at")


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = (
            "id", "artwork", "amount", "status", "buyer_name",
            "buyer_email", "shipping_address",
            "notes", "tracking_number", "tracking_url",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "status", "created_at", "updated_at")
