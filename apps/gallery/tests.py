import re

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import HomeBanner


class HomeBannerTests(TestCase):
    def test_banner_requires_an_image_or_artwork(self):
        banner = HomeBanner(title="Image-less banner")

        with self.assertRaises(ValidationError):
            banner.full_clean()

    def test_homepage_shows_only_the_first_sixteen_active_banners(self):
        for index in range(17):
            HomeBanner.objects.create(
                title=f"Active banner {index:02}",
                sort_order=index,
            )
        HomeBanner.objects.create(
            title="Inactive banner",
            sort_order=0,
            is_active=False,
        )

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active banner 15")
        self.assertNotContains(response, "Active banner 16")
        self.assertNotContains(response, "Inactive banner")
        dots = re.findall(rb"<button\b[^>]*\bdata-carousel-dot(?:\s|>)", response.content)
        self.assertEqual(len(dots), 16)

    def test_homepage_falls_back_to_the_default_hero_without_banners(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Where art meets vision.")

    def test_homepage_carousel_is_rendered_before_the_navigation(self):
        HomeBanner.objects.create(title="Top banner")

        response = self.client.get("/")

        carousel_position = response.content.index(b'data-art-carousel')
        navigation_position = response.content.index(b'id="navbar"')
        self.assertLess(carousel_position, navigation_position)
