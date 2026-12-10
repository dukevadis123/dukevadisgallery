from django.contrib import admin, messages
from django.utils.html import format_html

from .models import Certificate
from .services import CertificateService


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = [
        "serial_number", "artwork_title", "issued_to_name",
        "issued_date", "is_valid_badge", "download_link",
    ]
    list_filter = ["is_revoked", "issued_date"]
    search_fields = ["serial_number", "artwork__title", "issued_to_name"]
    readonly_fields = [
        "serial_number", "artwork", "order", "artwork_snapshot",
        "pdf_file", "qr_code_image", "is_revoked", "revoked_at",
        "created_at", "updated_at",
    ]
    actions = ["revoke_certificates"]

    fieldsets = [
        ("Identification", {
            "fields": ["serial_number", "artwork", "order"],
        }),
        ("Issuance", {
            "fields": ["issued_to_name", "issued_date"],
        }),
        ("Files", {
            "fields": ["pdf_file", "qr_code_image"],
        }),
        ("Artwork Snapshot", {
            "classes": ["collapse"],
            "fields": ["artwork_snapshot"],
        }),
        ("Status", {
            "fields": ["is_revoked", "revoked_at"],
        }),
        ("Timestamps", {
            "classes": ["collapse"],
            "fields": ["created_at", "updated_at"],
        }),
    ]

    def artwork_title(self, obj):
        return obj.artwork.title
    artwork_title.short_description = "Artwork"

    def is_valid_badge(self, obj):
        if obj.is_revoked:
            return format_html(
                '<span style="background:#ef4444;color:white;padding:3px 8px;border-radius:4px;font-size:11px;">REVOKED</span>'
            )
        return format_html(
            '<span style="background:#10b981;color:white;padding:3px 8px;border-radius:4px;font-size:11px;">VALID</span>'
        )
    is_valid_badge.short_description = "Status"

    def download_link(self, obj):
        if obj.pk and obj.pdf_file:
            url = obj.pdf_file.url
            return format_html(
                '<a href="{}" target="_blank" style="color:#d4af37;">Download PDF</a>', url
            )
        if obj.pk:
            return format_html(
                '<a href="/certificate/{}/download/" style="color:#d4af37;">Download PDF</a>', obj.pk
            )
        return "—"
    download_link.short_description = "PDF"

    def revoke_certificates(self, request, queryset):
        for cert in queryset:
            if not cert.is_revoked:
                cert.revoke()
        self.message_user(request, f"{queryset.count()} certificate(s) revoked.", messages.WARNING)
    revoke_certificates.short_description = "Revoke selected certificates"

    actions = ["generate_certificate", "revoke_certificates"]

    def generate_certificate(self, request, queryset):
        count = 0
        for cert in queryset:
            if cert.pk:
                count += 1
                continue
        # This action is meant to be used from Artwork admin; handle via custom admin action
        self.message_user(request, "Use 'Generate Certificate' from the Artwork admin.", messages.INFO)
    generate_certificate.short_description = "Generate certificate (from Artwork admin)"
