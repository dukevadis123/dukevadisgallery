from urllib.parse import urljoin

from django.conf import settings


def build_meta(request, title=None, description=None, image_url=None, page_type="website"):
    site_url = settings.SITE_URL if hasattr(settings, "SITE_URL") else request.build_absolute_uri("/")
    path = request.get_full_path()
    canonical = urljoin(site_url, path)

    defaults = {
        "title": title or "DukeVadis Gallery",
        "description": description or "A curated collection of exceptional artworks by Duke Vadis — where art meets vision.",
        "image_url": image_url,
        "page_type": page_type,
        "canonical": canonical,
        "site_name": "DukeVadis Gallery",
        "twitter_handle": "@DukeVadis",
    }
    return defaults


def artwork_json_ld(artwork, request):
    site_url = settings.SITE_URL if hasattr(settings, "SITE_URL") else request.build_absolute_uri("/")
    return {
        "@context": "https://schema.org",
        "@type": "VisualArtwork",
        "name": artwork.title,
        "description": artwork.description[:300] if artwork.description else "",
        "url": urljoin(site_url, artwork.get_absolute_url()),
        "image": urljoin(site_url, artwork.main_image.url) if artwork.main_image else "",
        "creator": {
            "@type": "Person",
            "name": "Duke Vadis",
        },
        "dateCreated": str(artwork.year_created),
        "artMedium": artwork.medium or "",
        "artform": artwork.get_artwork_type_display(),
        "artworkSurface": "canvas",
        "width": f"{artwork.width} cm",
        "height": f"{artwork.height} cm",
        "genre": artwork.get_category_display(),
        "offers": {
            "@type": "Offer",
            "price": str(artwork.price),
            "priceCurrency": "EUR",
            "availability": "https://schema.org/InStock" if artwork.availability_status == "available" else "https://schema.org/SoldOut",
        },
    }
