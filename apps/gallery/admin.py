from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Artwork, ArtworkImage, ArtistAward, ArtisticPhilosophy, ArtistTimeline,
    Collection, Exhibition, ExhibitionArtwork, ExhibitionGallery, HomeBanner,
    ExhibitionHistory, FrameOption, PressMention, PrintOption, Publication, StudioPhoto,
)


class ArtworkImageInline(admin.TabularInline):
    model = ArtworkImage
    extra = 1
    fields = ["image", "caption", "order", "thumbnail_preview"]
    readonly_fields = ["thumbnail_preview"]

    def thumbnail_preview(self, obj):
        if obj.pk and obj.image:
            url = obj.thumbnail_url()
            if url:
                return format_html('<img src="{}" width="100" />', url)
        return ""


class PrintOptionInline(admin.TabularInline):
    model = PrintOption
    extra = 1
    fields = ["size", "material", "finish", "price", "stock_quantity", "is_active"]


class FrameOptionInline(admin.TabularInline):
    model = FrameOption
    extra = 1
    fields = ["frame_type", "price"]


@admin.register(Artwork)
class ArtworkAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}
    list_display = [
        "title",
        "category",
        "artwork_type",
        "original_price",
        "has_prints",
        "featured",
        "collector_favorite",
        "museum_grade",
        "availability_status",
        "year_created",
        "thumbnail_preview",
    ]
    list_filter = [
        "category",
        "artwork_type",
        "has_prints",
        "limited_edition",
        "featured",
        "collector_favorite",
        "museum_grade",
        "availability_status",
        "original_status",
    ]
    search_fields = ["title", "description", "medium"]
    readonly_fields = ["created_at", "updated_at", "thumbnail_preview"]
    inlines = [ArtworkImageInline, PrintOptionInline, FrameOptionInline]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "title",
                    "slug",
                    "description",
                    "category",
                    "artwork_type",
                ]
            },
        ),
        (
            "Dimensions & Medium",
            {
                "fields": [
                    "width",
                    "height",
                    "depth",
                    "medium",
                    "year_created",
                ]
            },
        ),
        (
            "Original Masterpiece Pricing",
            {
                "fields": [
                    "original_price",
                    "original_available",
                    "original_status",
                    "price",
                    "is_for_sale",
                    "availability_status",
                ]
            },
        ),
        (
            "Print System & Framing",
            {
                "fields": [
                    "has_prints",
                    "limited_edition",
                    "edition_count",
                    "signed_prints",
                ]
            },
        ),
        (
            "Media",
            {
                "fields": [
                "main_image",
                "thumbnail_preview",
                "featured",
                "collector_favorite",
                "museum_grade",
            ]
            },
        ),
        (
            "Timestamps",
            {
                "fields": [
                    "created_at",
                    "updated_at",
                ]
            },
        ),
    ]

    def thumbnail_preview(self, obj):
        if obj.pk and obj.main_image:
            url = obj.thumbnail_url()
            if url:
                return format_html('<img src="{}" width="150" />', url)
        return ""

    thumbnail_preview.short_description = "Thumbnail"

    actions = ["generate_certificate"]

    def generate_certificate(self, request, queryset):
        from apps.certificates.services import CertificateService
        count = 0
        for artwork in queryset:
            if artwork.original_price:
                CertificateService.create(artwork)
                count += 1
        self.message_user(request, f"{count} certificate(s) generated.")
    generate_certificate.short_description = "Generate certificates for selected artworks"


@admin.register(HomeBanner)
class HomeBannerAdmin(admin.ModelAdmin):
    list_display = ["title", "artwork", "sort_order", "is_active", "image_preview"]
    list_editable = ["sort_order", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["title", "eyebrow", "description", "artwork__title"]
    autocomplete_fields = ["artwork"]
    readonly_fields = ["image_preview", "created_at", "updated_at"]
    fieldsets = [
        ("Banner content", {
            "fields": ["title", "eyebrow", "description", "image", "artwork", "image_preview"],
        }),
        ("Call to action", {"fields": ["cta_label", "cta_url"]}),
        ("Display", {"fields": ["sort_order", "is_active"]}),
        ("Timestamps", {"fields": ["created_at", "updated_at"]}),
    ]

    def image_preview(self, obj):
        image_url = obj.get_image_url() if obj.pk else ""
        if image_url:
            return format_html(
                '<img src="{}" style="max-height:120px;max-width:240px;object-fit:cover;border-radius:8px" />',
                image_url,
            )
        return "No image selected"

    image_preview.short_description = "Preview"


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}
    list_display = ["title", "artwork_count", "featured", "order", "created_at"]
    list_filter = ["featured"]
    search_fields = ["title", "description"]
    filter_horizontal = ["artworks"]
    fieldsets = [
        ("Basic", {"fields": ["title", "slug", "description", "cover_image"]}),
        ("Artworks", {"fields": ["artworks"]}),
        ("Settings", {"fields": ["featured", "order"]}),
    ]

    def artwork_count(self, obj):
        return obj.artworks.count()

    artwork_count.short_description = "Artworks"


@admin.register(ArtisticPhilosophy)
class ArtisticPhilosophyAdmin(admin.ModelAdmin):
    list_display = ["__str__", "is_active", "updated_at"]


@admin.register(ArtistTimeline)
class ArtistTimelineAdmin(admin.ModelAdmin):
    list_display = ["year", "title", "is_featured", "order"]
    list_filter = ["is_featured"]
    search_fields = ["title", "description"]


@admin.register(ExhibitionHistory)
class ExhibitionHistoryAdmin(admin.ModelAdmin):
    list_display = ["title", "venue", "year", "order"]
    search_fields = ["title", "venue"]


@admin.register(ArtistAward)
class ArtistAwardAdmin(admin.ModelAdmin):
    list_display = ["title", "year", "order"]
    search_fields = ["title"]


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ["title", "publisher", "year", "order"]
    search_fields = ["title", "publisher"]


@admin.register(PressMention)
class PressMentionAdmin(admin.ModelAdmin):
    list_display = ["title", "publication_name", "year", "order"]
    search_fields = ["title", "publication_name"]


@admin.register(StudioPhoto)
class StudioPhotoAdmin(admin.ModelAdmin):
    list_display = ["caption", "is_featured", "order"]
    list_filter = ["is_featured"]


@admin.register(PrintOption)
class PrintOptionAdmin(admin.ModelAdmin):
    list_display = ["artwork", "size", "material", "finish", "price", "stock_quantity", "is_active"]
    list_filter = ["size", "material", "finish", "is_active"]
    search_fields = ["artwork__title"]


@admin.register(FrameOption)
class FrameOptionAdmin(admin.ModelAdmin):
    list_display = ["artwork", "frame_type", "price"]
    list_filter = ["frame_type"]
    search_fields = ["artwork__title"]


class ExhibitionArtworkInline(admin.TabularInline):
    model = ExhibitionArtwork
    extra = 1
    fields = ["artwork", "order", "is_featured", "caption"]


class ExhibitionGalleryInline(admin.TabularInline):
    model = ExhibitionGallery
    extra = 1
    fields = ["image", "caption", "order"]


@admin.register(Exhibition)
class ExhibitionAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}
    list_display = [
        "title",
        "venue_city",
        "start_date",
        "end_date",
        "get_status_badge",
        "is_featured",
        "is_active",
    ]
    list_filter = [
        "is_active",
        "is_featured",
        "is_sold_out",
        "venue_city",
        "venue_country",
    ]
    search_fields = ["title", "description", "venue_name", "venue_address"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [ExhibitionArtworkInline, ExhibitionGalleryInline]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "title",
                    "slug",
                    "description",
                    "is_active",
                    "is_featured",
                    "is_sold_out",
                ]
            },
        ),
        (
            "Event Dates",
            {
                "fields": [
                    "start_date",
                    "end_date",
                    "opening_ceremony",
                ]
            },
        ),
        (
            "Venue Information",
            {
                "fields": [
                    "venue_name",
                    "venue_address",
                    "venue_city",
                    "venue_country",
                    "venue_map_url",
                ]
            },
        ),
        (
            "Tickets",
            {
                "fields": [
                    "ticket_price",
                    "ticket_url",
                ]
            },
        ),
        (
            "Organizer",
            {
                "fields": [
                    "organizer_name",
                    "organizer_contact",
                ]
            },
        ),
        (
            "Cover Image",
            {
                "fields": [
                    "cover_image",
                ]
            },
        ),
        (
            "SEO",
            {
                "fields": [
                    "meta_title",
                    "meta_description",
                ]
            },
        ),
        (
            "Timestamps",
            {
                "fields": [
                    "created_at",
                    "updated_at",
                ]
            },
        ),
    ]

    def get_status_badge(self, obj):
        status = obj.get_status()
        colors = {
            "Upcoming": "background-color: #10b981; color: white;",
            "Now On": "background-color: #d4af37; color: black;",
            "Sold Out": "background-color: #ef4444; color: white;",
            "Ended": "background-color: #6b7280; color: white;",
        }
        color = colors.get(status, "")
        return format_html(
            '<span style="{}; padding: 4px 10px; border-radius: 12px; font-size: 12px;">{}</span>',
            color,
            status
        )

    get_status_badge.short_description = "Status"
