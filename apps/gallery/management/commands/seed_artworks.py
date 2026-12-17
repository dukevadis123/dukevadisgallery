"""
Management command to seed the gallery with sample AI-generated artworks.
This helps showcase the platform to artists by providing example artworks across all categories.
"""
import urllib.request
import uuid
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image as PILImage

from apps.gallery.models import Artwork, CategoryChoices, ArtworkTypeChoices, AvailabilityStatus


# AI-generated artwork images from Unsplash (high-quality free images)
SAMPLE_ARTWORKS = [
    # Abstract
    {
        "title": "Cosmic Dreams",
        "description": "A mesmerizing blend of vibrant colors representing the vastness of the universe and human consciousness.",
        "category": CategoryChoices.ABSTRACT,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 100,
        "height": 100,
        "medium": "Digital Art",
        "year_created": 2024,
        "price": 2500.00,
        "image_url": "https://images.unsplash.com/photo-1541961017774-22349e4a1262?w=800&q=80",
    },
    {
        "title": "Fluidity in Motion",
        "description": "Abstract expression capturing the essence of movement through flowing lines and organic shapes.",
        "category": CategoryChoices.ABSTRACT,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 120,
        "height": 80,
        "medium": "Acrylic on Canvas",
        "year_created": 2023,
        "price": 3800.00,
        "image_url": "https://images.unsplash.com/photo-1549490349-8643362247b5?w=800&q=80",
    },
    {
        "title": "Emotional Spectrum",
        "description": "An exploration of human emotions through bold color contrasts and dynamic composition.",
        "category": CategoryChoices.ABSTRACT,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 90,
        "height": 120,
        "medium": "Digital Art",
        "year_created": 2024,
        "price": 1800.00,
        "image_url": "https://images.unsplash.com/photo-1578301978693-85fa9c0320b9?w=800&q=80",
    },
    # Realism
    {
        "title": "Golden Hour in Venice",
        "description": "A stunningly detailed portrayal of Venice's iconic canals during the magical golden hour.",
        "category": CategoryChoices.REALISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 150,
        "height": 100,
        "medium": "Oil on Canvas",
        "year_created": 2023,
        "price": 8500.00,
        "image_url": "https://images.unsplash.com/photo-1579783902614-a3fb3927b6a5?w=800&q=80",
    },
    {
        "title": "Silent Reflections",
        "description": "Hyper-realistic still life capturing the delicate beauty of morning light on glass and flowers.",
        "category": CategoryChoices.REALISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 80,
        "height": 100,
        "medium": "Oil on Linen",
        "year_created": 2024,
        "price": 5200.00,
        "image_url": "https://images.unsplash.com/photo-1578926288207-a90a5366759d?w=800&q=80",
    },
    {
        "title": "Autumn Whispers",
        "description": "A lifelike depiction of autumn foliage with breathtaking attention to light and texture.",
        "category": CategoryChoices.REALISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 100,
        "height": 80,
        "medium": "Watercolor",
        "year_created": 2023,
        "price": 3200.00,
        "image_url": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=800&q=80",
    },
    # Impressionism
    {
        "title": "Garden Party",
        "description": "A lively impressionist scene capturing the joy of a sunlit garden gathering.",
        "category": CategoryChoices.IMPRESSIONISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 120,
        "height": 90,
        "medium": "Oil on Canvas",
        "year_created": 2023,
        "price": 6800.00,
        "image_url": "https://images.unsplash.com/photo-1578321272176-b7bbc0679853?w=800&q=80",
    },
    {
        "title": "Dancing Light",
        "description": "Capturing the ethereal quality of light as it filters through morning mist.",
        "category": CategoryChoices.IMPRESSIONISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 90,
        "height": 110,
        "medium": "Pastel on Paper",
        "year_created": 2024,
        "price": 2800.00,
        "image_url": "https://images.unsplash.com/photo-1579783902614-a3fb3927b6a5?w=800&q=80",
    },
    {
        "title": "Strolling Through Paris",
        "description": "A charming street scene inspired by the romantic streets of Paris.",
        "category": CategoryChoices.IMPRESSIONISM,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 100,
        "height": 80,
        "medium": "Acrylic on Canvas",
        "year_created": 2024,
        "price": 4200.00,
        "image_url": "https://images.unsplash.com/photo-1499856871958-5b9627545d1a?w=800&q=80",
    },
    # Modern Art
    {
        "title": "Digital Genesis",
        "description": "A futuristic vision blending technology and nature in perfect harmony.",
        "category": CategoryChoices.MODERN_ART,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 100,
        "height": 100,
        "medium": "Digital Art",
        "year_created": 2024,
        "price": 3500.00,
        "image_url": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?w=800&q=80",
    },
    {
        "title": "Urban Rhythm",
        "description": "A bold modern composition representing the pulse of contemporary city life.",
        "category": CategoryChoices.MODERN_ART,
        "artwork_type": ArtworkTypeChoices.PAINTING,
        "width": 140,
        "height": 100,
        "medium": "Mixed Media",
        "year_created": 2023,
        "price": 6200.00,
        "image_url": "https://images.unsplash.com/photo-1547826039-bfc35e0f1ea8?w=800&q=80",
    },
    {
        "title": "Geometric Dreams",
        "description": "An exploration of form and space through precise geometric elements.",
        "category": CategoryChoices.MODERN_ART,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 80,
        "height": 120,
        "medium": "Vector Art",
        "year_created": 2024,
        "price": 2200.00,
        "image_url": "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=800&q=80",
    },
    # Sculpture
    {
        "title": "Eternal Flow",
        "description": "A graceful bronze sculpture capturing movement and fluidity in frozen form.",
        "category": CategoryChoices.SCULPTURE,
        "artwork_type": ArtworkTypeChoices.SCULPTURE,
        "width": 40,
        "height": 80,
        "depth": 40,
        "medium": "Bronze",
        "year_created": 2022,
        "price": 25000.00,
        "image_url": "https://images.unsplash.com/photo-1544967082-d9d25d867d66?w=800&q=80",
    },
    {
        "title": "Crystal Formation",
        "description": "A contemporary sculpture exploring light refraction through crystalline forms.",
        "category": CategoryChoices.SCULPTURE,
        "artwork_type": ArtworkTypeChoices.SCULPTURE,
        "width": 50,
        "height": 60,
        "depth": 50,
        "medium": "Resin & Glass",
        "year_created": 2023,
        "price": 12000.00,
        "image_url": "https://images.unsplash.com/photo-1561214115-f2f134cc4912?w=800&q=80",
    },
    {
        "title": "Harmonious Curves",
        "description": "An elegant marble sculpture celebrating the beauty of organic forms.",
        "category": CategoryChoices.SCULPTURE,
        "artwork_type": ArtworkTypeChoices.SCULPTURE,
        "width": 45,
        "height": 70,
        "depth": 35,
        "medium": "Carrara Marble",
        "year_created": 2023,
        "price": 18000.00,
        "image_url": "https://images.unsplash.com/photo-1582555172866-f73bb12a2ab3?w=800&q=80",
    },
    # Architecture
    {
        "title": "Glass Cathedral",
        "description": "A stunning visualization of modern architecture meeting spiritual design.",
        "category": CategoryChoices.ARCHITECTURE,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 120,
        "height": 80,
        "medium": "3D Render",
        "year_created": 2024,
        "price": 4500.00,
        "image_url": "https://images.unsplash.com/photo-1486718448742-163732cd1544?w=800&q=80",
    },
    {
        "title": "Urban Symmetry",
        "description": "A detailed architectural study of geometric patterns in contemporary design.",
        "category": CategoryChoices.ARCHITECTURE,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 100,
        "height": 100,
        "medium": "Digital Art",
        "year_created": 2024,
        "price": 3200.00,
        "image_url": "https://images.unsplash.com/photo-1511818966892-d7d671e672a2?w=800&q=80",
    },
    {
        "title": "Future City",
        "description": "A visionary depiction of sustainable urban architecture for tomorrow.",
        "category": CategoryChoices.ARCHITECTURE,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 150,
        "height": 100,
        "medium": "AI-Assisted Digital Art",
        "year_created": 2024,
        "price": 5800.00,
        "image_url": "https://images.unsplash.com/photo-1487958449943-2429e8be8625?w=800&q=80",
    },
    # Tattoo
    {
        "title": "Sacred Geometry",
        "description": "Intricate tattoo design featuring mandala patterns and sacred geometry.",
        "category": CategoryChoices.TATTOO,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 40,
        "height": 60,
        "medium": "Digital Design",
        "year_created": 2024,
        "price": 800.00,
        "image_url": "https://images.unsplash.com/photo-1611501275019-9b5cda994e8d?w=800&q=80",
    },
    {
        "title": "Floral Elegance",
        "description": "Delicate floral tattoo design with botanical details and fine lines.",
        "category": CategoryChoices.TATTOO,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 30,
        "height": 45,
        "medium": "Digital Design",
        "year_created": 2024,
        "price": 600.00,
        "image_url": "https://images.unsplash.com/photo-1598371839696-5c5bb00bdc28?w=800&q=80",
    },
    {
        "title": "Mythological Phoenix",
        "description": "Bold tattoo design featuring a majestic phoenix rising from flames.",
        "category": CategoryChoices.TATTOO,
        "artwork_type": ArtworkTypeChoices.DIGITAL,
        "width": 50,
        "height": 70,
        "medium": "Digital Design",
        "year_created": 2024,
        "price": 1200.00,
        "image_url": "https://images.unsplash.com/photo-1590247813693-5541d1c609fd?w=800&q=80",
    },
]


def download_image(url):
    """Download image from URL and return as ContentFile"""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        response = urllib.request.urlopen(req, timeout=30)
        image_data = response.read()
        return ContentFile(image_data)
    except Exception as e:
        print(f"Error downloading image: {e}")
        return None


class Command(BaseCommand):
    help = "Seed the gallery with sample AI-generated artworks to showcase the platform"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing artworks before seeding",
        )
        parser.add_argument(
            "--featured",
            action="store_true",
            help="Mark all new artworks as featured",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            self.stdout.write("Clearing existing artworks...")
            Artwork.objects.all().delete()
            self.stdout.write(self.style.SUCCESS("All artworks deleted"))

        self.stdout.write(f"Adding {len(SAMPLE_ARTWORKS)} sample artworks...")

        for i, artwork_data in enumerate(SAMPLE_ARTWORKS):
            image_url = artwork_data.pop("image_url")

            # Check if artwork with same title exists
            existing = Artwork.objects.filter(title=artwork_data["title"]).first()
            if existing:
                if not existing.main_image or not existing.main_image.storage.exists(existing.main_image.name):
                    image_content = download_image(image_url)
                    if image_content:
                        existing.main_image.save(
                            f"{uuid.uuid4()}.jpg",
                            image_content,
                            save=True,
                        )
                        self.stdout.write(f"  Restored image: {existing.title}")
                existing.featured = bool(options["featured"] or existing.featured)
                existing.save(update_fields=["featured"])
                self.stdout.write(f"  Skipping '{artwork_data['title']}' (already exists)")
                continue

            # Create artwork instance
            artwork = Artwork(**artwork_data)

            # Set availability based on index
            if i % 4 == 0:
                artwork.availability_status = AvailabilityStatus.SOLD
                artwork.is_for_sale = False
            elif i % 5 == 0:
                artwork.availability_status = AvailabilityStatus.RESERVED

            # Mark as featured if requested or first 8 artworks
            if options["featured"] or i < 8:
                artwork.featured = True

            # Download and attach image
            self.stdout.write(f"  Downloading: {artwork_data['title']}")
            image_content = download_image(image_url)

            if image_content:
                ext = "jpg"
                filename = f"{uuid.uuid4()}.{ext}"
                artwork.main_image.save(filename, image_content, save=False)

            try:
                artwork.save()
                self.stdout.write(
                    self.style.SUCCESS(f"  Created: {artwork.title} ({artwork.get_category_display()})")
                )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"  Error creating '{artwork_data['title']}': {e}")
                )

        total = Artwork.objects.count()
        featured = Artwork.objects.filter(featured=True).count()
        self.stdout.write(self.style.SUCCESS(f"\nDone! Total artworks: {total}, Featured: {featured}"))