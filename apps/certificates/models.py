import uuid
from datetime import date

from django.conf import settings
from django.db import models


def certificate_pdf_path(instance, filename):
    return f"certificates/{instance.serial_number}/certificate.pdf"


def certificate_qr_path(instance, filename):
    return f"certificates/{instance.serial_number}/qr.png"


def certificate_signature_path(instance, filename):
    return f"certificates/{instance.serial_number}/signature.png"


class Certificate(models.Model):
    artwork = models.ForeignKey(
        "gallery.Artwork",
        on_delete=models.CASCADE,
        related_name="certificates",
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="certificates",
        help_text="Order that triggered this certificate",
    )
    serial_number = models.CharField(
        max_length=50, unique=True, editable=False,
        help_text="Unique identifier: DV-{SLUG}-{DATE}-{ID}",
    )
    issued_to_name = models.CharField(
        max_length=255, blank=True,
        help_text="Buyer or collector name",
    )
    issued_date = models.DateField(default=date.today)
    artwork_snapshot = models.JSONField(
        default=dict, blank=True,
        help_text="Artwork details frozen at time of issuance",
    )
    pdf_file = models.FileField(
        upload_to=certificate_pdf_path,
        blank=True,
        help_text="Generated PDF file",
    )
    qr_code_image = models.ImageField(
        upload_to=certificate_qr_path,
        blank=True,
        help_text="QR code for verification",
    )
    is_revoked = models.BooleanField(default=False)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issued_date", "-created_at"]
        verbose_name = "Certificate of Authenticity"
        verbose_name_plural = "Certificates of Authenticity"

    def __str__(self):
        return f"COA {self.serial_number} — {self.artwork.title}"

    @property
    def verification_url(self):
        base = getattr(settings, "BASE_URL", "http://localhost:8000").rstrip("/")
        return f"{base}/certificate/verify/{self.serial_number}/"

    @property
    def is_valid(self):
        return not self.is_revoked

    def revoke(self):
        from django.utils import timezone
        self.is_revoked = True
        self.revoked_at = timezone.now()
        self.save(update_fields=["is_revoked", "revoked_at"])
