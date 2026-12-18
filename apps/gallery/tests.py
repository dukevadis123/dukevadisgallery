import re
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.contrib.auth import get_user_model

from django.utils import timezone

from .models import Exhibition, HomeBanner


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


class UpcomingProjectsTests(TestCase):
    def setUp(self):
        today = timezone.now().date()
        self.upcoming = Exhibition.objects.create(
            title="Future Collection",
            start_date=today + timedelta(days=14),
            end_date=today + timedelta(days=21),
            venue_name="Gallery One",
            venue_address="1 Art Street",
        )
        self.ongoing = Exhibition.objects.create(
            title="Current Installation",
            start_date=today - timedelta(days=2),
            end_date=today,
            venue_name="Gallery Two",
            venue_address="2 Art Street",
        )
        self.past = Exhibition.objects.create(
            title="Past Exhibition",
            start_date=today - timedelta(days=30),
            end_date=today - timedelta(days=1),
            venue_name="Gallery Three",
            venue_address="3 Art Street",
        )
        self.inactive = Exhibition.objects.create(
            title="Hidden Project",
            start_date=today + timedelta(days=7),
            end_date=today + timedelta(days=10),
            venue_name="Gallery Four",
            venue_address="4 Art Street",
            is_active=False,
        )

    def test_upcoming_projects_page_excludes_past_and_inactive_projects(self):
        response = self.client.get("/gallery/upcoming-projects/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Future Collection")
        self.assertContains(response, "Current Installation")
        self.assertNotContains(response, "Past Exhibition")
        self.assertNotContains(response, "Hidden Project")


class SocialLinksTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.profile = User.objects.create_user(
            email="artist@example.com",
            full_name="Test Artist",
            password="test-password",
            role="admin",
            youtube_url="https://youtube.com/@testartist",
            rumble_url="https://rumble.com/c/testartist",
            x_url="https://x.com/testartist",
            instagram_url="https://instagram.com/testartist",
            facebook_url="https://facebook.com/testartist",
        )

    def test_social_links_are_rendered_in_footer_and_profile(self):
        response = self.client.get("/")
        self.assertContains(response, "https://youtube.com/@testartist")
        self.assertContains(response, "https://rumble.com/c/testartist")
        self.assertContains(response, "https://x.com/testartist")
        self.assertContains(response, "https://instagram.com/testartist")
        self.assertContains(response, "https://facebook.com/testartist")

        response = self.client.get("/profile/")
        self.assertContains(response, "YouTube")
        self.assertContains(response, "Rumble")
        self.assertContains(response, "Facebook")
