from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.certificates.services import CertificateService


class Command(BaseCommand):
    help = "Generate certificates for artworks that don't have one"

    def add_arguments(self, parser):
        parser.add_argument("--artwork", type=int, help="Generate for a specific artwork ID")
        parser.add_argument("--order", type=int, help="Generate for a specific order ID")
        parser.add_argument("--missing", action="store_true", help="Generate for artworks missing certificates")

    def handle(self, *args, **options):
        from apps.gallery.models import Artwork
        from apps.orders.models import Order

        count = 0

        if options.get("artwork"):
            artwork = Artwork.objects.filter(pk=options["artwork"]).first()
            if artwork:
                CertificateService.create(artwork)
                count = 1
                self.stdout.write(self.style.SUCCESS(f"Certificate generated for {artwork.title}"))

        elif options.get("order"):
            order = Order.objects.filter(pk=options["order"]).first()
            if order:
                certs = CertificateService.generate_for_order(order)
                count = len(certs)
                self.stdout.write(self.style.SUCCESS(f"{count} certificate(s) generated for order #{order.pk}"))

        elif options.get("missing"):
            artworks = Artwork.objects.filter(
                Q(original_price__isnull=False) & ~Q(certificates__isnull=False)
            )
            for artwork in artworks:
                CertificateService.create(artwork)
                count += 1
                self.stdout.write(f"  Generated for {artwork.title}")
            self.stdout.write(self.style.SUCCESS(f"Generated {count} certificate(s) for artworks without one"))

        else:
            self.stdout.write(self.style.WARNING("Use --artwork, --order, or --missing flag"))
