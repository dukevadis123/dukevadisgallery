import json

import django.db.models as models

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView, TemplateView
from rest_framework import filters, generics, permissions

from apps.orders.models import Inquiry

from .forms import ArtworkSearchForm
from .models import (
    Artwork,
    ArtistAward,
    ArtisticPhilosophy,
    ArtistTimeline,
    CategoryChoices,
    Collection,
    Exhibition,
    ExhibitionHistory,
    Favorite,
    FrameChoices,
    FrameOption,
    HomeBanner,
    PressMention,
    PrintFinishChoices,
    PrintMaterialChoices,
    PrintOption,
    PrintSizeChoices,
    Publication,
    StudioPhoto,
)
from .recommendations import recommend_similar
from .serializers import ArtworkDetailSerializer, ArtworkListSerializer


class HomePageView(TemplateView):
    template_name = "pages/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["home_banners"] = (
            HomeBanner.objects.filter(is_active=True)
            .select_related("artwork")
            .order_by("sort_order", "pk")[:16]
        )
        context["featured_artworks"] = Artwork.objects.filter(featured=True)[:8]
        context["new_arrivals"] = Artwork.objects.filter(
            availability_status__in=["available", "reserved"]
        ).order_by("-created_at")[:8]
        context["limited_prints"] = Artwork.objects.filter(
            has_prints=True, limited_edition=True
        ).order_by("-created_at")[:4]
        context["collections"] = Collection.objects.filter(
            artworks__isnull=False
        ).distinct().order_by("order", "title")[:6]
        context["upcoming_exhibitions"] = Exhibition.objects.filter(
            is_active=True
        ).filter(
            end_date__gte=timezone.now().date()
        ).order_by('start_date')[:3]
        context["categories"] = CategoryChoices.choices
        return context


class ArtistProfileView(TemplateView):
    template_name = "pages/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from apps.accounts.models import User
        context["profile_user"] = User.objects.filter(role="admin").first() or User.objects.first()

        artworks = Artwork.objects.all()
        context["total_artworks"] = artworks.count()
        context["total_views"] = artworks.aggregate(models.Sum("views"))["views__sum"] or 0
        context["featured_artworks"] = Artwork.objects.filter(featured=True)[:6]
        context["categories"] = CategoryChoices.choices

        context["philosophy"] = ArtisticPhilosophy.objects.filter(is_active=True).first()
        context["timeline_events"] = ArtistTimeline.objects.filter(is_featured=True)[:8]
        context["exhibitions"] = ExhibitionHistory.objects.all()
        context["awards"] = ArtistAward.objects.all()
        context["publications"] = Publication.objects.all()
        context["press_mentions"] = PressMention.objects.all()
        context["studio_photos"] = StudioPhoto.objects.filter(is_featured=True)
        return context


class ContactView(View):
    template_name = "pages/contact.html"

    def get(self, request):
        return render(request, self.template_name, {"categories": CategoryChoices.choices})

    def post(self, request):
        inquiry = Inquiry(
            name=request.POST.get("name", ""),
            email=request.POST.get("email", ""),
            message=request.POST.get("message", ""),
        )
        if request.user.is_authenticated:
            inquiry.user = request.user
        inquiry.save()
        messages.success(request, "Thank you! Your message has been sent. We'll get back to you soon.")
        return redirect("gallery:contact")


class ArtworkListView(ListView):
    model = Artwork
    template_name = "gallery/list.html"
    context_object_name = "artworks"
    paginate_by = 12

    def get_queryset(self):
        qs = Artwork.objects.filter(
            availability_status__in=["available", "reserved"]
        )
        form = ArtworkSearchForm(self.request.GET)
        if form.is_valid():
            query = form.cleaned_data.get("query")
            category = form.cleaned_data.get("category")
            if query:
                qs = qs.filter(title__icontains=query)
            if category:
                qs = qs.filter(category=category)
        has_prints = self.request.GET.get("has_prints")
        if has_prints:
            qs = qs.filter(has_prints=True)
        limited = self.request.GET.get("limited_edition")
        if limited:
            qs = qs.filter(limited_edition=True)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = ArtworkSearchForm(self.request.GET)
        context["categories"] = CategoryChoices.choices
        if self.request.user.is_authenticated:
            context["favorite_ids"] = set(
                Favorite.objects.filter(user=self.request.user).values_list("artwork_id", flat=True)
            )
        else:
            context["favorite_ids"] = set()
        return context


class ArtworkDetailView(DetailView):
    model = Artwork
    template_name = "gallery/detail.html"
    context_object_name = "artwork"

    def get_object(self):
        obj = get_object_or_404(Artwork.objects.all(), slug=self.kwargs["slug"])
        obj.views = models.F("views") + 1
        obj.save(update_fields=["views"])
        obj.refresh_from_db()
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["related"] = recommend_similar(self.object, max_results=8)
        context["is_favorited"] = (
            self.request.user.is_authenticated
            and Favorite.objects.filter(user=self.request.user, artwork=self.object).exists()
        )
        context["exhibition_artworks"] = json.dumps([
            {
                "title": a.title,
                "slug": a.slug,
                "image_url": a.main_image.url if a.main_image else "",
                "category": a.get_category_display(),
                "year": a.year_created,
                "medium": a.medium or "",
                "price": str(a.price),
            }
            for a in Artwork.objects.filter(availability_status__in=["available", "reserved"])[:50]
        ])

        # Build print pricing matrix for JS
        print_prices = {}
        for po in self.object.print_options.filter(is_active=True):
            key = f"{po.size}_{po.material}_{po.finish}"
            print_prices[key] = float(po.price)
        context["print_prices_json"] = json.dumps(print_prices)

        # Frame pricing data
        frame_prices = {"frameless": 0}
        for fo in self.object.frame_options.all():
            frame_prices[fo.frame_type] = float(fo.price)
        context["frame_prices_json"] = json.dumps(frame_prices)

        # Choice tuples for template selectors
        context["print_size_choices"] = PrintSizeChoices.choices
        context["print_material_choices"] = PrintMaterialChoices.choices
        context["print_finish_choices"] = PrintFinishChoices.choices
        context["frame_choices"] = FrameChoices.choices

        return context


# ---- Favorites ----


class FavoritesView(LoginRequiredMixin, ListView):
    template_name = "gallery/favorites.html"
    context_object_name = "artworks"

    def get_queryset(self):
        return Artwork.objects.filter(favorited_by__user=self.request.user)


@require_POST
def toggle_favorite(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Login required"}, status=401)

    artwork_id = request.POST.get("artwork_id")
    if not artwork_id:
        return JsonResponse({"error": "Missing artwork_id"}, status=400)

    artwork = get_object_or_404(Artwork, id=artwork_id)
    fav, created = Favorite.objects.get_or_create(user=request.user, artwork=artwork)
    if not created:
        fav.delete()
    return JsonResponse({"favorited": created})


# ---- Exhibitions ----


class ExhibitionListView(ListView):
    """List active upcoming projects and exhibitions."""
    model = Exhibition
    template_name = "gallery/exhibitions.html"
    context_object_name = "exhibitions"

    def get_queryset(self):
        return Exhibition.objects.filter(
            is_active=True,
            end_date__gte=timezone.now().date(),
        ).order_by('start_date')


class ExhibitionDetailView(DetailView):
    """Display exhibition details with featured artworks"""
    model = Exhibition
    template_name = "gallery/exhibition_detail.html"
    context_object_name = "exhibition"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get featured artworks for this exhibition
        context["featured_artworks"] = self.object.featured_artworks.filter(
            artwork__availability_status__in=["available", "reserved"]
        ).select_related('artwork')[:12]
        # Get gallery images
        context["gallery_images"] = self.object.gallery_images.all()[:12]
        return context


# ---- Collections ----


class CollectionListView(ListView):
    """List all collections"""
    model = Collection
    template_name = "gallery/collections.html"
    context_object_name = "collections"

    def get_queryset(self):
        return Collection.objects.filter(artworks__isnull=False).distinct().order_by("order", "title")


class CollectionDetailView(DetailView):
    """Display collection details with its artworks"""
    model = Collection
    template_name = "gallery/collection_detail.html"
    context_object_name = "collection"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["artworks"] = self.object.artworks.filter(
            availability_status__in=["available", "reserved"]
        )
        return context


# ---- Virtual Exhibition ----


class VirtualExhibitionView(ListView):
    """Old exhibition view - keeping for backwards compatibility"""
    template_name = "gallery/exhibition.html"
    queryset = Artwork.objects.filter(availability_status__in=["available", "reserved"])
    context_object_name = "artworks"


# ---- API views ----


class ArtworkListAPIView(generics.ListAPIView):
    queryset = Artwork.objects.filter(availability_status__in=["available", "reserved"])
    serializer_class = ArtworkListSerializer
    permission_classes = (permissions.AllowAny,)
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description", "medium"]
    ordering_fields = ["created_at", "price", "title"]

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category)
        has_prints = self.request.query_params.get("has_prints")
        if has_prints:
            qs = qs.filter(has_prints=True)
        limited = self.request.query_params.get("limited_edition")
        if limited:
            qs = qs.filter(limited_edition=True)
        return qs


class ArtworkDetailAPIView(generics.RetrieveAPIView):
    queryset = Artwork.objects.all()
    serializer_class = ArtworkDetailSerializer
    permission_classes = (permissions.AllowAny,)
    lookup_field = "slug"


class CategoryListAPIView(generics.ListAPIView):
    queryset = None
    serializer_class = None
    permission_classes = (permissions.AllowAny,)

    def list(self, request, *args, **kwargs):
        from rest_framework.response import Response
        return Response([{"id": c[0], "name": c[1]} for c in CategoryChoices.choices])
