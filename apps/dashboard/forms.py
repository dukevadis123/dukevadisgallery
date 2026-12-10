from django import forms
from django_ckeditor_5.widgets import CKEditor5Widget

from apps.gallery.models import Artwork


class ArtworkEditForm(forms.ModelForm):
    description = forms.CharField(widget=CKEditor5Widget(), required=False)

    class Meta:
        model = Artwork
        fields = [
            "title",
            "slug",
            "description",
            "category",
            "artwork_type",
            "width",
            "height",
            "depth",
            "medium",
            "year_created",
            "price",
            "is_for_sale",
            "original_price",
            "original_available",
            "original_status",
            "availability_status",
            "has_prints",
            "limited_edition",
            "edition_count",
            "signed_prints",
            "featured",
            "main_image",
        ]
