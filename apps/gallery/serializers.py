from rest_framework import serializers

from .models import Artwork, ArtworkImage, PrintOption


class ArtworkImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtworkImage
        fields = ["id", "image", "thumbnail_url", "caption", "order"]


class PrintOptionSerializer(serializers.ModelSerializer):
    size_display = serializers.CharField(source="get_size_display", read_only=True)
    material_display = serializers.CharField(source="get_material_display", read_only=True)
    finish_display = serializers.CharField(source="get_finish_display", read_only=True)

    class Meta:
        model = PrintOption
        fields = [
            "id",
            "size",
            "size_display",
            "material",
            "material_display",
            "finish",
            "finish_display",
            "price",
            "stock_quantity",
            "is_active",
        ]


class ArtworkListSerializer(serializers.ModelSerializer):
    display_price = serializers.SerializerMethodField()
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    original_is_sold = serializers.BooleanField(read_only=True)
    has_prints_available = serializers.BooleanField(read_only=True)
    scarcity_message = serializers.SerializerMethodField()

    class Meta:
        model = Artwork
        fields = [
            "id",
            "title",
            "slug",
            "category",
            "category_display",
            "artwork_type",
            "price",
            "original_price",
            "display_price",
            "has_prints",
            "has_prints_available",
            "original_is_sold",
            "is_for_sale",
            "medium",
            "year_created",
            "thumbnail_url",
            "availability_status",
            "featured",
            "collector_favorite",
            "museum_grade",
            "scarcity_message",
            "created_at",
        ]

    def get_scarcity_message(self, obj):
        return obj.get_scarcity_message()

    def get_display_price(self, obj):
        return obj.get_display_price()


class ArtworkDetailSerializer(serializers.ModelSerializer):
    additional_images = ArtworkImageSerializer(many=True, read_only=True)
    print_options = PrintOptionSerializer(many=True, read_only=True)
    display_price = serializers.SerializerMethodField()
    price_range = serializers.SerializerMethodField()
    has_original_available = serializers.BooleanField(read_only=True)
    original_is_sold = serializers.BooleanField(read_only=True)
    has_prints_available = serializers.BooleanField(read_only=True)
    scarcity_message = serializers.SerializerMethodField()

    class Meta:
        model = Artwork
        fields = "__all__"

    def get_scarcity_message(self, obj):
        return obj.get_scarcity_message()

    def get_display_price(self, obj):
        return obj.get_display_price()

    def get_price_range(self, obj):
        low, high = obj.get_price_range()
        if low is None:
            return None
        return {"min": low, "max": high}
