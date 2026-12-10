from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.gallery.models import Artwork


class StaticViewSitemap(Sitemap):
    priority = 0.8
    changefreq = "weekly"

    def items(self):
        return ["home", "profile", "contact", "gallery:list"]

    def location(self, item):
        return reverse(item)


class ArtworkSitemap(Sitemap):
    priority = 0.9
    changefreq = "monthly"

    def items(self):
        return Artwork.objects.filter(availability_status__in=["available", "reserved"])

    def lastmod(self, obj):
        return obj.updated_at
