from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from .managers import UserManager


def artist_profile_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    email_prefix = instance.email.split('@')[0] if hasattr(instance, 'email') else 'artist'
    return f"artists/{email_prefix}/profile.{ext}"


class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ("admin", "Admin (Artist)"),
        ("viewer", "Viewer"),
    ]

    email = models.EmailField(unique=True, max_length=255)
    full_name = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="viewer")
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Artist profile fields
    profile_picture = models.ImageField(
        upload_to=artist_profile_image_path,
        blank=True,
        null=True,
        help_text="Artist profile picture"
    )
    bio = models.TextField(
        blank=True,
        help_text="Artist biography"
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text="Contact phone number"
    )
    website = models.URLField(
        blank=True,
        help_text="Personal website URL"
    )
    location = models.CharField(
        max_length=255,
        blank=True,
        help_text="City, Country"
    )
    instagram_handle = models.CharField(
        max_length=50,
        blank=True,
        help_text="Instagram username (without @)"
    )
    youtube_url = models.URLField(
        blank=True,
        help_text="Full YouTube channel URL"
    )
    rumble_url = models.URLField(
        blank=True,
        help_text="Full Rumble channel URL"
    )
    x_url = models.URLField(
        blank=True,
        help_text="Full X profile URL"
    )
    instagram_url = models.URLField(
        blank=True,
        help_text="Full Instagram profile URL"
    )
    facebook_url = models.URLField(
        blank=True,
        help_text="Full Facebook profile or page URL"
    )
    years_experience = models.PositiveIntegerField(
        default=0,
        help_text="Years of experience as an artist"
    )
    specialty = models.CharField(
        max_length=100,
        blank=True,
        help_text="Primary art specialty"
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        if self.role == "admin":
            self.is_staff = True
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.email.split("@")[0]
