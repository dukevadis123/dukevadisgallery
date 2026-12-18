import os
from io import BytesIO

from django_ckeditor_5.fields import CKEditor5Field
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from PIL import Image as PILImage


class CategoryChoices(models.TextChoices):
    ABSTRACT = "abstract", "Abstract"
    REALISM = "realism", "Realism"
    IMPRESSIONISM = "impressionism", "Impressionism"
    MODERN_ART = "modern_art", "Modern Art"
    SCULPTURE = "sculpture", "Sculpture"
    ARCHITECTURE = "architecture", "Architecture"
    TATTOO = "tattoo", "Tattoo"


class ArtworkTypeChoices(models.TextChoices):
    PAINTING = "painting", "Painting"
    SCULPTURE = "sculpture", "Sculpture"
    DIGITAL = "digital", "Digital"
    INSTALLATION = "installation", "Installation"


class AvailabilityStatus(models.TextChoices):
    AVAILABLE = "available", "Available"
    SOLD = "sold", "Sold"
    RESERVED = "reserved", "Reserved"


class PrintSizeChoices(models.TextChoices):
    SMALL = "small", "Small"
    MEDIUM = "medium", "Medium"
    LARGE = "large", "Large"
    XL = "xl", "XL"


class PrintMaterialChoices(models.TextChoices):
    CANVAS = "canvas", "Canvas"
    FINE_ART_PAPER = "fine_art_paper", "Fine Art Paper"
    METAL = "metal", "Metal"
    ACRYLIC = "acrylic", "Acrylic"


class PrintFinishChoices(models.TextChoices):
    MATTE = "matte", "Matte"
    GLOSSY = "glossy", "Glossy"


class FrameChoices(models.TextChoices):
    FRAMELESS = "frameless", "Frameless"
    BLACK = "black", "Black Frame"
    GOLD = "gold", "Gold Frame"
    WHITE = "white", "White Frame"


def artwork_main_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    name = slugify(instance.title)[:50]
    return f"artworks/{name}/main.{ext}"


def artwork_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    name = slugify(instance.artwork.title)[:50]
    return f"artworks/{name}/additional/{instance.pk}.{ext}"


class Artwork(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = CKEditor5Field(blank=True, config_name="default")
    category = models.CharField(max_length=20, choices=CategoryChoices.choices)
    artwork_type = models.CharField(max_length=20, choices=ArtworkTypeChoices.choices)
    width = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="Width (cm)")
    height = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="Height (cm)")
    depth = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True, verbose_name="Depth (cm)")
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Base Price")
    is_for_sale = models.BooleanField(default=True)

    # Original masterpiece fields
    original_price = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, verbose_name="Original Price")
    original_available = models.BooleanField(default=True, verbose_name="Original Available for Sale")
    original_status = models.CharField(max_length=20, choices=AvailabilityStatus.choices, default=AvailabilityStatus.AVAILABLE, verbose_name="Original Status")

    # Print system
    has_prints = models.BooleanField(default=False, verbose_name="Has Prints")
    limited_edition = models.BooleanField(default=False, verbose_name="Limited Edition")
    edition_count = models.PositiveIntegerField(blank=True, null=True, verbose_name="Edition Count")
    signed_prints = models.BooleanField(default=False, verbose_name="Signed Prints")

    medium = models.CharField(max_length=100, blank=True, help_text="e.g. Oil, acrylic, marble")
    year_created = models.IntegerField()
    main_image = models.ImageField(upload_to=artwork_main_image_path)
    featured = models.BooleanField(default=False)

    # Luxury badges
    collector_favorite = models.BooleanField(default=False, verbose_name="Collector Favorite")
    museum_grade = models.BooleanField(default=False, verbose_name="Museum Grade")

    availability_status = models.CharField(max_length=20, choices=AvailabilityStatus.choices, default=AvailabilityStatus.AVAILABLE)
    views = models.PositiveIntegerField(default=0, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Artwork"
        verbose_name_plural = "Artworks"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("gallery:detail", kwargs={"slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            slug = base
            counter = 1
            while Artwork.objects.filter(slug=slug).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)
        if self.main_image:
            self._optimize_and_generate_thumbnail()

    def _optimize_and_generate_thumbnail(self):
        try:
            img = PILImage.open(self.main_image.path)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            max_dim = 2000
            if img.width > max_dim or img.height > max_dim:
                img.thumbnail((max_dim, max_dim))
                buffer = BytesIO()
                img.save(buffer, format="WEBP", quality=90)
                buffer.seek(0)
                webp_name = f"{os.path.splitext(self.main_image.name)[0]}.webp"
                self.main_image.save(webp_name, ContentFile(buffer.read()), save=True)
        except Exception:
            pass
        self._generate_thumbnail()

    def _generate_thumbnail(self):
        try:
            img = PILImage.open(self.main_image.path)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.thumbnail((400, 400))
            thumb_path = self._thumbnail_path()
            os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
            img.save(thumb_path, "WEBP", quality=85)
        except Exception:
            pass

    def _thumbnail_path(self):
        base, _ = os.path.splitext(self.main_image.path)
        return f"{base}_thumb.webp"

    def thumbnail_url(self):
        if not self.main_image:
            return ""
        if "cloudinary" in self.main_image.storage.__class__.__module__.lower():
            return self.main_image.url
        base, ext = os.path.splitext(self.main_image.url)
        thumb_url = f"{base}_thumb.webp"
        thumb_name = f"{os.path.splitext(self.main_image.name)[0]}_thumb.webp"
        if self.main_image.storage.exists(thumb_name):
            return thumb_url
        return self.main_image.url

    # ---- Pricing Logic ----

    def has_original_available(self):
        return self.original_available and self.original_status == "available"

    def get_cheapest_print(self):
        return self.print_options.filter(is_active=True).order_by("price").first()

    def get_display_price(self):
        if self.has_original_available() and self.original_price:
            return self.original_price
        print_opt = self.get_cheapest_print()
        if print_opt:
            return print_opt.price
        return self.price

    def get_price_range(self):
        if not self.pk:
            return None, None
        prices = list(self.print_options.filter(is_active=True).values_list("price", flat=True))
        if self.has_original_available() and self.original_price:
            prices.append(self.original_price)
        if not prices:
            return None, None
        return min(prices), max(prices)

    # ---- Smart Pricing Display ----

    def original_is_sold(self):
        return self.original_status == "sold"

    def has_prints_available(self):
        return self.has_prints and self.print_options.filter(is_active=True).exists()

    def get_lowest_print_stock(self):
        stocks = list(
            self.print_options.filter(is_active=True)
            .values_list("stock_quantity", flat=True)
        )
        if not stocks:
            return None
        return min(stocks)

    def get_scarcity_message(self):
        if not self.limited_edition:
            return None
        stock = self.get_lowest_print_stock()
        if stock is None:
            return None
        if stock == 0:
            return "Sold Out"
        if stock <= 2:
            return f"Only {stock} print{'s' if stock > 1 else ''} remaining"
        if stock <= 5:
            return f"Low stock — {stock} remaining"
        if stock <= 10:
            return f"Only {stock} left"
        return None


class PrintOption(models.Model):
    artwork = models.ForeignKey(Artwork, on_delete=models.CASCADE, related_name="print_options")
    size = models.CharField(max_length=20, choices=PrintSizeChoices.choices)
    material = models.CharField(max_length=20, choices=PrintMaterialChoices.choices)
    finish = models.CharField(max_length=10, choices=PrintFinishChoices.choices)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ["artwork", "size", "material", "finish"]
        ordering = ["size", "material", "finish"]
        verbose_name = "Print Option"
        verbose_name_plural = "Print Options"

    def __str__(self):
        return f"{self.artwork.title} — {self.get_size_display()} {self.get_material_display()} ({self.get_finish_display()})"


class FrameOption(models.Model):
    artwork = models.ForeignKey(Artwork, on_delete=models.CASCADE, related_name="frame_options")
    frame_type = models.CharField(max_length=20, choices=FrameChoices.choices)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        unique_together = ["artwork", "frame_type"]
        ordering = ["frame_type"]
        verbose_name = "Frame Option"
        verbose_name_plural = "Frame Options"

    def __str__(self):
        return f"{self.artwork.title} — {self.get_frame_type_display()}"


def studio_photo_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"studio/{slugify(instance.caption)[:30]}_{instance.pk}.{ext}"


class ArtisticPhilosophy(models.Model):
    statement = CKEditor5Field(blank=True, config_name="default", help_text="Artist's philosophy / manifesto")
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Artistic Philosophy"

    def __str__(self):
        return self.statement[:80] if self.statement else "Philosophy"


class ArtistTimeline(models.Model):
    year = models.CharField(max_length=20, help_text="e.g. 2024 or 2019-2021")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["-year", "order"]
        verbose_name = "Timeline Event"
        verbose_name_plural = "Timeline Events"

    def __str__(self):
        return f"{self.year} — {self.title}"


class ExhibitionHistory(models.Model):
    title = models.CharField(max_length=255)
    venue = models.CharField(max_length=255, blank=True)
    year = models.CharField(max_length=20)
    description = models.TextField(blank=True)
    link = models.URLField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-year", "order"]
        verbose_name = "Exhibition History"
        verbose_name_plural = "Exhibition History"

    def __str__(self):
        return f"{self.title} ({self.year})"


class ArtistAward(models.Model):
    title = models.CharField(max_length=255)
    year = models.CharField(max_length=20)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-year", "order"]
        verbose_name = "Award"
        verbose_name_plural = "Awards"

    def __str__(self):
        return f"{self.title} ({self.year})"


class Publication(models.Model):
    title = models.CharField(max_length=255)
    publisher = models.CharField(max_length=255)
    year = models.CharField(max_length=20)
    description = models.TextField(blank=True)
    link = models.URLField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-year", "order"]
        verbose_name = "Publication"
        verbose_name_plural = "Publications"

    def __str__(self):
        return f"{self.title} — {self.publisher}"


class PressMention(models.Model):
    publication_name = models.CharField(max_length=255)
    title = models.CharField(max_length=255)
    year = models.CharField(max_length=20)
    description = models.TextField(blank=True)
    link = models.URLField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-year", "order"]
        verbose_name = "Press Mention"
        verbose_name_plural = "Press Mentions"

    def __str__(self):
        return f"{self.title} — {self.publication_name}"


class StudioPhoto(models.Model):
    image = models.ImageField(upload_to=studio_photo_path)
    caption = models.CharField(max_length=255, blank=True)
    is_featured = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]
        verbose_name = "Studio Photo"
        verbose_name_plural = "Studio Photos"

    def __str__(self):
        return self.caption or f"Studio Photo #{self.pk}"


def collection_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    name = slugify(instance.title)[:50]
    return f"collections/{name}/cover.{ext}"


class Collection(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = CKEditor5Field(blank=True, config_name="default")
    cover_image = models.ImageField(upload_to=collection_image_path, blank=True)
    artworks = models.ManyToManyField(Artwork, blank=True, related_name="collections")
    featured = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "title"]
        verbose_name = "Collection"
        verbose_name_plural = "Collections"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("gallery:collection_detail", kwargs={"slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            slug = base
            counter = 1
            while Collection.objects.filter(slug=slug).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    artwork = models.ForeignKey(
        Artwork,
        on_delete=models.CASCADE,
        related_name="favorited_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Favorite"
        verbose_name_plural = "Favorites"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "artwork"], name="unique_user_artwork_favorite"),
        ]

    def __str__(self):
        return f"{self.user.email} ♥ {self.artwork.title}"


class ArtworkImage(models.Model):
    artwork = models.ForeignKey(Artwork, on_delete=models.CASCADE, related_name="additional_images")
    image = models.ImageField(upload_to=artwork_image_path)
    caption = models.CharField(max_length=255, blank=True)
    order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "uploaded_at"]
        verbose_name = "Artwork Image"
        verbose_name_plural = "Additional Images"

    def __str__(self):
        return f"{self.artwork.title} image #{self.order}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.image:
            self._generate_thumbnail()

    def _generate_thumbnail(self):
        try:
            img = PILImage.open(self.image.path)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.thumbnail((400, 400))
            thumb_path = self._thumbnail_path()
            os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
            img.save(thumb_path, "WEBP", quality=85)
        except Exception:
            pass

    def _thumbnail_path(self):
        base, _ = os.path.splitext(self.image.path)
        return f"{base}_thumb.webp"

    def thumbnail_url(self):
        if not self.image:
            return ""
        if "cloudinary" in self.image.storage.__class__.__module__.lower():
            return self.image.url
        base, ext = os.path.splitext(self.image.url)
        thumb_url = f"{base}_thumb.webp"
        thumb_name = f"{os.path.splitext(self.image.name)[0]}_thumb.webp"
        if self.image.storage.exists(thumb_name):
            return thumb_url
        return self.image.url


# Exhibition Models (defined after Artwork to avoid circular reference issues)
def exhibition_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    name = slugify(instance.title)[:50]
    return f"exhibitions/{name}/cover.{ext}"


def exhibition_gallery_image_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    name = slugify(instance.exhibition.title)[:50]
    return f"exhibitions/{name}/gallery/{instance.pk}.{ext}"


class Exhibition(models.Model):
    """Model for upcoming exhibitions and events"""
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = CKEditor5Field(blank=True, config_name="default")
    
    # Event Details
    start_date = models.DateField()
    end_date = models.DateField()
    opening_ceremony = models.DateTimeField(blank=True, null=True, help_text="Opening ceremony date and time")
    
    # Venue Information
    venue_name = models.CharField(max_length=255, help_text="e.g., Tate Modern, Saatchi Gallery")
    venue_address = models.TextField(help_text="Full venue address")
    venue_city = models.CharField(max_length=100, default="London")
    venue_country = models.CharField(max_length=100, default="United Kingdom")
    venue_map_url = models.URLField(blank=True, help_text="Google Maps link for the venue")
    
    # Cover Image
    cover_image = models.ImageField(upload_to=exhibition_image_path, blank=True)
    
    # Status
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_sold_out = models.BooleanField(default=False, help_text="Mark as sold out if tickets are gone")
    
    # Ticket Information
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    ticket_url = models.URLField(blank=True, help_text="Link to ticket purchase")
    
    # Organizer
    organizer_name = models.CharField(max_length=255, blank=True)
    organizer_contact = models.EmailField(blank=True)
    
    # SEO
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "Exhibition"
        verbose_name_plural = "Exhibitions"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            slug = base
            counter = 1
            while Exhibition.objects.filter(slug=slug).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("gallery:exhibition_detail", kwargs={"slug": self.slug})

    def is_upcoming(self):
        from django.utils import timezone
        return self.start_date > timezone.now().date()

    def is_ongoing(self):
        from django.utils import timezone
        today = timezone.now().date()
        return self.start_date <= today <= self.end_date

    def is_past(self):
        from django.utils import timezone
        return self.end_date < timezone.now().date()

    def get_status(self):
        if self.is_sold_out:
            return "Sold Out"
        elif self.is_upcoming():
            return "Upcoming"
        elif self.is_ongoing():
            return "Now On"
        else:
            return "Ended"


class ExhibitionArtwork(models.Model):
    """Artworks featured in an exhibition"""
    exhibition = models.ForeignKey(Exhibition, on_delete=models.CASCADE, related_name="featured_artworks")
    artwork = models.ForeignKey(Artwork, on_delete=models.CASCADE)
    order = models.PositiveIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    caption = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["order"]
        verbose_name = "Exhibition Artwork"
        verbose_name_plural = "Exhibition Artworks"

    def __str__(self):
        return f"{self.exhibition.title} - {self.artwork.title}"


class ExhibitionGallery(models.Model):
    """Additional gallery images for exhibitions"""
    exhibition = models.ForeignKey(Exhibition, on_delete=models.CASCADE, related_name="gallery_images")
    image = models.ImageField(upload_to=exhibition_gallery_image_path)
    caption = models.CharField(max_length=255, blank=True)
    order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "uploaded_at"]
        verbose_name = "Exhibition Gallery Image"
        verbose_name_plural = "Exhibition Gallery Images"

    def __str__(self):
        return f"{self.exhibition.title} - Image #{self.order}"


class HomeBanner(models.Model):
    title = models.CharField(max_length=140)
    eyebrow = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(
        upload_to="banners/",
        blank=True,
        help_text="Use a wide image; 16:9 works best in the homepage carousel.",
    )
    artwork = models.ForeignKey(
        Artwork,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="homepage_banners",
    )
    cta_label = models.CharField(max_length=40, default="Discover the artwork")
    cta_url = models.URLField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "pk"]
        verbose_name = "Homepage banner"
        verbose_name_plural = "Homepage banners"

    def __str__(self):
        return self.title

    def clean(self):
        if not self.image and not self.artwork_id:
            raise ValidationError({
                "image": "Upload a banner image or select an artwork.",
                "artwork": "Select an artwork or upload a banner image.",
            })

    def get_image_url(self):
        if self.image:
            return self.image.url
        if self.artwork_id and self.artwork.main_image:
            return self.artwork.main_image.url
        return ""

    def get_cta_url(self):
        if self.cta_url:
            return self.cta_url
        if self.artwork_id:
            return self.artwork.get_absolute_url()
        return reverse("gallery:list")