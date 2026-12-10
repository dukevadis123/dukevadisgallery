"""
Management command to seed the gallery with sample exhibitions.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.gallery.models import Exhibition


SAMPLE_EXHIBITIONS = [
    {
        "title": "Abstract Horizons",
        "slug": "abstract-horizons",
        "description": "A captivating exploration of abstract art featuring works that push the boundaries of imagination and perception. This exhibition showcases the incredible diversity of abstract expression through various mediums and techniques.",
        "start_date": timezone.now().date() + timedelta(days=7),
        "end_date": timezone.now().date() + timedelta(days=37),
        "venue_name": "DukeVadis Gallery, Milton Keynes",
        "venue_address": "31 Brent, Tinkers Bridge, MK6 3DL",
        "venue_city": "Milton Keynes",
        "is_active": True,
        "is_featured": True,
        "is_sold_out": False,
        "ticket_price": "15.00",
        "organizer_name": "Duke Vadis",
    },
    {
        "title": "Realism Reimagined",
        "slug": "realism-reimagined",
        "description": "An exhibition celebrating the timeless beauty of realistic art in the modern era. Experience hyper-detailed paintings that capture the essence of contemporary life with extraordinary precision and emotional depth.",
        "start_date": timezone.now().date() - timedelta(days=5),
        "end_date": timezone.now().date() + timedelta(days=25),
        "venue_name": "DukeVadis Gallery, Main Hall",
        "venue_address": "31 Brent, Tinkers Bridge, MK6 3DL",
        "venue_city": "Milton Keynes",
        "is_active": True,
        "is_featured": True,
        "is_sold_out": False,
        "ticket_price": "20.00",
        "organizer_name": "Duke Vadis",
    },
    {
        "title": "Digital Dreams",
        "slug": "digital-dreams",
        "description": "Step into the future of art with this cutting-edge exhibition featuring AI-generated and digital artworks. Explore how technology and creativity merge to produce stunning visual experiences.",
        "start_date": timezone.now().date() + timedelta(days=30),
        "end_date": timezone.now().date() + timedelta(days=90),
        "venue_name": "Virtual & Physical Gallery",
        "venue_address": "Online & 31 Brent, Tinkers Bridge, MK6 3DL",
        "venue_city": "Milton Keynes",
        "is_active": True,
        "is_featured": False,
        "is_sold_out": False,
        "ticket_price": "10.00",
        "organizer_name": "Duke Vadis",
    },
]


class Command(BaseCommand):
    help = "Seed the gallery with sample exhibitions"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing exhibitions before seeding",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            self.stdout.write("Clearing existing exhibitions...")
            Exhibition.objects.all().delete()
            self.stdout.write(self.style.SUCCESS("All exhibitions deleted"))

        self.stdout.write(f"Adding {len(SAMPLE_EXHIBITIONS)} sample exhibitions...")

        for exhibition_data in SAMPLE_EXHIBITIONS:
            if Exhibition.objects.filter(slug=exhibition_data["slug"]).exists():
                self.stdout.write(f"  Skipping '{exhibition_data['title']}' (already exists)")
                continue

            exhibition = Exhibition.objects.create(**exhibition_data)
            self.stdout.write(
                self.style.SUCCESS(f"  Created: {exhibition.title} ({exhibition.get_status()})")
            )

        total = Exhibition.objects.count()
        active = Exhibition.objects.filter(is_active=True).count()
        self.stdout.write(self.style.SUCCESS(f"\nDone! Total exhibitions: {total}, Active: {active}"))