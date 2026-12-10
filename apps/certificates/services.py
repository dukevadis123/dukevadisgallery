import hashlib
import io
import os
import random
import string
from datetime import date

from django.conf import settings
from django.core.files.base import ContentFile
from django.urls import reverse

from .models import Certificate


def _generate_serial_number(artwork):
    slug_part = artwork.slug[:8].upper() if artwork.slug else "ART"
    date_part = date.today().strftime("%Y%m%d")
    rand_part = "".join(random.choices(string.digits, k=4))
    serial = f"DV-{slug_part}-{date_part}-{rand_part}"

    while Certificate.objects.filter(serial_number=serial).exists():
        rand_part = "".join(random.choices(string.digits, k=4))
        serial = f"DV-{slug_part}-{date_part}-{rand_part}"

    return serial


def _build_artwork_snapshot(artwork):
    return {
        "title": artwork.title,
        "slug": artwork.slug,
        "description": artwork.description or "",
        "category": artwork.get_category_display(),
        "artwork_type": artwork.get_artwork_type_display(),
        "medium": artwork.medium or "",
        "year_created": artwork.year_created,
        "width_cm": float(artwork.width),
        "height_cm": float(artwork.height),
        "depth_cm": float(artwork.depth) if artwork.depth else None,
        "original_price": float(artwork.original_price) if artwork.original_price else None,
        "edition": artwork.edition_count if artwork.limited_edition else None,
        "signed": artwork.signed_prints,
    }


def _generate_qr_code(verification_url):
    import qrcode
    from PIL import Image

    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(verification_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#d4af37", back_color="#08080a").convert("RGB")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return ContentFile(buffer.read(), name="qr.png")


def _generate_pdf(certificate):
    from .pdf import build_certificate_pdf
    return build_certificate_pdf(certificate)


class CertificateService:

    @staticmethod
    def create(artwork, order=None, issued_to_name=""):
        serial = _generate_serial_number(artwork)
        snapshot = _build_artwork_snapshot(artwork)

        certificate = Certificate.objects.create(
            artwork=artwork,
            order=order,
            serial_number=serial,
            issued_to_name=issued_to_name,
            artwork_snapshot=snapshot,
        )

        qr_content = _generate_qr_code(certificate.verification_url)
        certificate.qr_code_image.save("qr.png", qr_content, save=False)

        pdf_content = _generate_pdf(certificate)
        certificate.pdf_file.save("certificate.pdf", pdf_content, save=False)

        certificate.save(update_fields=["qr_code_image", "pdf_file"])

        return certificate

    @staticmethod
    def verify(serial_number):
        try:
            cert = Certificate.objects.get(serial_number=serial_number)
            return {
                "valid": cert.is_valid,
                "serial_number": cert.serial_number,
                "artwork_title": cert.artwork.title,
                "artwork_slug": cert.artwork.slug,
                "issued_to": cert.issued_to_name,
                "issued_date": cert.issued_date.isoformat(),
                "revoked": cert.is_revoked,
                "revoked_at": cert.revoked_at.isoformat() if cert.revoked_at else None,
                "snapshot": cert.artwork_snapshot,
            }
        except Certificate.DoesNotExist:
            return {
                "valid": False,
                "serial_number": serial_number,
                "error": "Certificate not found",
            }

    @staticmethod
    def revoke(serial_number):
        try:
            cert = Certificate.objects.get(serial_number=serial_number)
            cert.revoke()
            return {"success": True, "serial_number": serial_number}
        except Certificate.DoesNotExist:
            return {"success": False, "error": "Certificate not found"}

    @staticmethod
    def generate_for_order(order):
        """Generate certificates for all original artworks in an order."""
        certificates = []
        for item in order.order_items.all():
            if item.artwork and item.artwork.original_price:
                cert = CertificateService.create(
                    artwork=item.artwork,
                    order=order,
                    issued_to_name=order.buyer_name,
                )
                certificates.append(cert)
        return certificates
