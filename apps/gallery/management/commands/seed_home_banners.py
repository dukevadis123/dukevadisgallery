from django.core.management.base import BaseCommand, CommandError

from apps.gallery.models import Artwork, HomeBanner


class Command(BaseCommand):
    help = "Create up to 16 homepage banners from existing artwork."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=16)

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 16:
            raise CommandError("--limit must be between 1 and 16.")

        artworks = Artwork.objects.filter(main_image__gt="").order_by(
            "-featured",
            "-created_at",
            "pk",
        )[:limit]
        if not artworks:
            raise CommandError("Add artwork with images before seeding homepage banners.")

        created_count = 0
        existing_count = 0
        for order, artwork in enumerate(artworks):
            if HomeBanner.objects.filter(artwork=artwork).exists():
                existing_count += 1
                continue

            HomeBanner.objects.create(
                title=artwork.title,
                eyebrow=artwork.get_category_display(),
                description=artwork.medium or "An original work by Duke Vadis.",
                artwork=artwork,
                cta_label="Discover the artwork",
                sort_order=order,
                is_active=True,
            )
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created_count} banner(s); {existing_count} already existed."
            )
        )
