import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.gallery.models import (
    Artwork,
    ArtworkImage,
    Collection,
    Exhibition,
    ExhibitionGallery,
    HomeBanner,
)
from apps.gallery.image_utils import resolve_media_name
from django.conf import settings


def resolve_fixture_media_name(value):
    return resolve_media_name(value, settings.MEDIA_ROOT)


class Command(BaseCommand):
    help = "Restore the original Duke Vadis artwork catalog and gallery metadata."

    def handle(self, *args, **options):
        fixture_path = (
            Path(__file__).resolve().parents[2] / "fixtures" / "original_gallery.json"
        )
        with fixture_path.open("r", encoding="utf-8") as fixture_file:
            fixture = json.load(fixture_file)

        profile = fixture.get("artist_profile")
        if profile:
            User = get_user_model()
            user, _ = User.objects.update_or_create(
                email=profile["email"],
                defaults={
                    "full_name": profile["full_name"],
                    "role": "admin",
                    "is_staff": True,
                    "is_active": True,
                    "profile_picture": resolve_fixture_media_name(profile["profile_picture"]),
                    "bio": profile["bio"],
                    "phone": profile["phone"],
                    "website": profile["website"],
                    "location": profile["location"],
                    "instagram_handle": profile["instagram_handle"],
                    "youtube_url": profile.get("youtube_url", ""),
                    "rumble_url": profile.get("rumble_url", ""),
                    "x_url": profile.get("x_url", ""),
                    "instagram_url": profile.get("instagram_url", ""),
                    "facebook_url": profile.get("facebook_url", ""),
                    "years_experience": profile["years_experience"],
                    "specialty": profile["specialty"],
                },
            )

        artwork_fields = [
            "title", "description", "category", "artwork_type",
            "width", "height", "depth", "price", "is_for_sale", "medium",
            "year_created", "featured", "availability_status", "views",
            "edition_count", "has_prints", "limited_edition",
            "original_available", "original_price", "original_status",
            "signed_prints", "collector_favorite", "museum_grade",
        ]

        artwork_by_slug = {}
        for item in fixture["artworks"]:
            values = {field: item[field] for field in artwork_fields}
            values["main_image"] = resolve_fixture_media_name(item["main_image"])
            artwork, _ = Artwork.objects.update_or_create(
                slug=item["slug"],
                defaults=values,
            )
            artwork_by_slug[item["slug"]] = artwork

        for item in fixture["collections"]:
            values = {
                field: item[field]
                for field in ("title", "description", "featured", "order")
            }
            if item.get("cover_image"):
                values["cover_image"] = resolve_fixture_media_name(item["cover_image"])
            collection, _ = Collection.objects.update_or_create(
                slug=item["slug"],
                defaults=values,
            )
            collection.artworks.set(
                [
                    artwork_by_slug[slug]
                    for slug in item["artwork_slugs"]
                    if slug in artwork_by_slug
                ]
            )

        for item in fixture["exhibitions"]:
            fields = [
                "title", "start_date", "end_date", "opening_ceremony",
                "venue_name", "venue_address", "venue_city", "venue_country",
                "venue_map_url", "is_active", "is_featured", "is_sold_out",
                "ticket_price", "ticket_url", "organizer_name",
                "organizer_contact", "meta_title", "meta_description",
                "description",
            ]
            values = {field: item[field] for field in fields}
            if item.get("cover_image"):
                values["cover_image"] = resolve_fixture_media_name(item["cover_image"])
            exhibition, _ = Exhibition.objects.update_or_create(
                slug=item["slug"],
                defaults=values,
            )
            ExhibitionGallery.objects.filter(exhibition=exhibition).delete()
            for gallery_item in item.get("gallery_images", []):
                ExhibitionGallery.objects.create(
                    exhibition=exhibition,
                    image=resolve_fixture_media_name(gallery_item["image"]),
                    caption=gallery_item["caption"],
                    order=gallery_item["order"],
                )

        for item in fixture.get("additional_images", []):
            artwork = artwork_by_slug.get(item["artwork_slug"])
            if not artwork:
                continue
            ArtworkImage.objects.update_or_create(
                artwork=artwork,
                order=item["order"],
                defaults={
                    "image": resolve_fixture_media_name(item["image"]),
                    "caption": item["caption"],
                },
            )

        HomeBanner.objects.all().delete()
        for item in fixture["home_banners"]:
            artwork = artwork_by_slug.get(item["artwork_slug"])
            HomeBanner.objects.create(
                title=item["title"],
                eyebrow=item["eyebrow"] or "",
                description=item["description"] or "",
                artwork=artwork,
                cta_label=item["cta_label"] or "Discover the artwork",
                cta_url=item["cta_url"] or "",
                sort_order=item["sort_order"],
                is_active=item["is_active"],
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Restored {len(artwork_by_slug)} artworks, "
                f"{len(fixture['collections'])} collections, "
                f"{len(fixture['exhibitions'])} exhibitions, and "
                f"{len(fixture['home_banners'])} homepage banners."
            )
        )
