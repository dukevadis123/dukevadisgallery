from django.conf import settings
from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.gallery.image_utils import resolve_media_name
from apps.gallery.models import (
    Artwork,
    ArtworkImage,
    Collection,
    Exhibition,
    ExhibitionGallery,
    StudioPhoto,
)


class Command(BaseCommand):
    help = "Repair database media paths to match existing uploaded files."

    def handle(self, *args, **options):
        repaired = 0

        groups = (
            (User, ("profile_picture",)),
            (Artwork, ("main_image",)),
            (ArtworkImage, ("image",)),
            (Collection, ("cover_image",)),
            (Exhibition, ("cover_image",)),
            (ExhibitionGallery, ("image",)),
            (StudioPhoto, ("image",)),
        )

        for model, field_names in groups:
            for obj in model.objects.all():
                changed = False
                for field_name in field_names:
                    field = getattr(obj, field_name, None)
                    if not field:
                        continue
                    resolved = resolve_media_name(field.name, settings.MEDIA_ROOT)
                    if resolved != field.name:
                        setattr(obj, field_name, resolved)
                        changed = True
                if changed:
                    updates = {
                        name: getattr(obj, name).name
                        for name in field_names
                        if getattr(obj, name, None)
                    }
                    model._base_manager.filter(pk=obj.pk).update(**updates)
                    repaired += 1

        self.stdout.write(self.style.SUCCESS(f"Repaired {repaired} media records."))
