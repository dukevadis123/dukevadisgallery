import json

from django.conf import settings
from django.contrib import messages
from apps.accounts.decorators import AdminRequiredMixin, admin_required
from django.db.models import Sum, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, TemplateView

from apps.gallery.models import (
    Artwork,
    ArtworkImage,
    ArtworkTypeChoices,
    AvailabilityStatus,
    CategoryChoices,
    PrintOption,
    PrintSizeChoices,
    PrintMaterialChoices,
    PrintFinishChoices,
)
from apps.orders.models import Inquiry, Order
from apps.orders.notifications import send_order_status_email


class DashboardHomeView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        artworks = Artwork.objects.all()
        orders = Order.objects.all()

        # Artwork metrics
        context["total_artworks"] = artworks.count()
        context["available_artworks"] = artworks.filter(availability_status="available").count()
        context["sold_artworks"] = artworks.filter(availability_status="sold").count()
        context["total_views"] = artworks.aggregate(Sum("views"))["views__sum"] or 0
        context["total_categories"] = len(set(artworks.values_list("category", flat=True)))

        # Order metrics
        context["new_orders"] = orders.filter(status="confirmed").count()
        context["pending_shipment"] = orders.filter(status__in=["processing", "shipped"]).count()
        context["delivered_orders"] = orders.filter(status="delivered").count()
        context["cancelled_orders"] = orders.filter(status="cancelled").count()
        context["total_orders"] = orders.count()
        context["total_revenue"] = orders.aggregate(Sum("amount"))["amount__sum"] or 0
        context["monthly_revenue"] = orders.aggregate(Sum("amount"))["amount__sum"] or 0  # simplified

        # Print vs Original
        print_count = orders.filter(order_items__print_option_label__gt="").distinct().count()
        original_count = orders.exclude(
            pk__in=orders.filter(order_items__print_option_label__gt="").values("pk").distinct()
        ).count()
        context["print_orders"] = print_count
        context["original_orders"] = original_count

        # Inquiries
        context["pending_inquiries"] = Inquiry.objects.filter(status="new").count()
        context["total_inquiries"] = Inquiry.objects.count()

        # Category breakdown
        cat_labels, cat_counts = [], []
        for c in CategoryChoices.choices:
            cnt = artworks.filter(category=c[0]).count()
            if cnt:
                cat_labels.append(c[1])
                cat_counts.append(cnt)
        context["category_labels"] = json.dumps(cat_labels)
        context["category_counts"] = json.dumps(cat_counts)
        context["status_available"] = artworks.filter(availability_status="available").count()
        context["status_sold"] = artworks.filter(availability_status="sold").count()
        context["status_reserved"] = artworks.filter(availability_status="reserved").count()

        context["recent_inquiries"] = Inquiry.objects.select_related("artwork")[:5]
        context["recent_orders"] = Order.objects.prefetch_related("order_items").order_by("-created_at")[:5]
        return context


class DashboardArtworksView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/artworks.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = Artwork.objects.all()
        cat = self.request.GET.get("category")
        st = self.request.GET.get("status")
        q = self.request.GET.get("q")
        if cat:
            qs = qs.filter(category=cat)
        if st:
            qs = qs.filter(availability_status=st)
        if q:
            qs = qs.filter(title__icontains=q)
        context["artworks"] = qs
        context["categories"] = CategoryChoices.choices
        return context


class DashboardUploadView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/upload.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = CategoryChoices.choices
        context["artwork_types"] = ArtworkTypeChoices.choices
        context["statuses"] = AvailabilityStatus.choices
        context["print_sizes"] = PrintSizeChoices.choices
        context["print_materials"] = PrintMaterialChoices.choices
        context["print_finishes"] = PrintFinishChoices.choices
        return context

    def post(self, request, *args, **kwargs):
        is_dropzone = request.POST.get("is_dropzone")
        title = request.POST.get("title", "Untitled")
        if not title:
            title = "Untitled"

        category = request.POST.get("category", "abstract")
        artwork_type = request.POST.get("artwork_type", "painting")
        try:
            width = float(request.POST.get("width", 0) or 0)
            height = float(request.POST.get("height", 0) or 0)
            depth = request.POST.get("depth")
            depth = float(depth) if depth else None
            price = float(request.POST.get("price", 0) or 0)
            year_created = int(request.POST.get("year_created", 2026) or 2026)
        except (ValueError, TypeError):
            messages.error(request, "Invalid numeric values.")
            return redirect("dashboard:upload")

        medium = request.POST.get("medium", "")
        description = request.POST.get("description", "")
        featured = request.POST.get("featured") == "on"

        # Original masterpiece fields
        original_price = request.POST.get("original_price")
        original_price = float(original_price) if original_price else None
        original_available = request.POST.get("original_available") == "1"
        original_status = request.POST.get("original_status", "available")

        # Print system fields
        has_prints = request.POST.get("has_prints") == "1"
        limited_edition = request.POST.get("limited_edition") == "1"
        edition_count = request.POST.get("edition_count")
        edition_count = int(edition_count) if edition_count else None
        signed_prints = request.POST.get("signed_prints") == "1"

        artwork = Artwork(
            title=title,
            category=category,
            artwork_type=artwork_type,
            width=width,
            height=height,
            depth=depth,
            price=price,
            year_created=year_created,
            medium=medium,
            description=description,
            featured=featured,
            original_price=original_price,
            original_available=original_available,
            original_status=original_status,
            has_prints=has_prints,
            limited_edition=limited_edition,
            edition_count=edition_count,
            signed_prints=signed_prints,
        )
        if request.FILES.get("main_image"):
            artwork.main_image = request.FILES["main_image"]
        artwork.save()

        # Create print options
        if has_prints:
            size = request.POST.get("print_size")
            material = request.POST.get("print_material")
            finish = request.POST.get("print_finish")
            print_price = request.POST.get("print_price")
            print_stock = request.POST.get("print_stock_quantity", 0)
            try:
                PrintOption.objects.create(
                    artwork=artwork,
                    size=size or "medium",
                    material=material or "canvas",
                    finish=finish or "matte",
                    price=float(print_price) if print_price else 0,
                    stock_quantity=int(print_stock) if print_stock else 0,
                )
            except (ValueError, TypeError):
                pass

        if is_dropzone:
            return JsonResponse({"success": True, "id": artwork.id})

        messages.success(request, f'"{title}" uploaded successfully.')
        return redirect("dashboard:artworks")


class DashboardEditArtworkView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/edit_artwork.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        artwork = get_object_or_404(Artwork, id=self.kwargs["pk"])
        context["artwork"] = artwork
        context["categories"] = CategoryChoices.choices
        context["artwork_types"] = ArtworkTypeChoices.choices
        context["statuses"] = AvailabilityStatus.choices
        context["print_sizes"] = PrintSizeChoices.choices
        context["print_materials"] = PrintMaterialChoices.choices
        context["print_finishes"] = PrintFinishChoices.choices
        return context

    def post(self, request, *args, **kwargs):
        artwork = get_object_or_404(Artwork, id=self.kwargs["pk"])
        artwork.title = request.POST.get("title", artwork.title)
        artwork.slug = request.POST.get("slug", artwork.slug)
        artwork.category = request.POST.get("category", artwork.category)
        artwork.artwork_type = request.POST.get("artwork_type", artwork.artwork_type)
        artwork.availability_status = request.POST.get("availability_status", artwork.availability_status)
        try:
            artwork.width = float(request.POST.get("width", artwork.width) or artwork.width)
            artwork.height = float(request.POST.get("height", artwork.height) or artwork.height)
            d = request.POST.get("depth")
            artwork.depth = float(d) if d else None
            artwork.price = float(request.POST.get("price", artwork.price) or artwork.price)
            artwork.year_created = int(request.POST.get("year_created", artwork.year_created) or artwork.year_created)
        except (ValueError, TypeError):
            messages.error(request, "Invalid numeric values.")
            return redirect("dashboard:edit_artwork", pk=artwork.id)

        # Original masterpiece fields
        orig_price = request.POST.get("original_price")
        artwork.original_price = float(orig_price) if orig_price else None
        artwork.original_available = request.POST.get("original_available") == "1"
        artwork.original_status = request.POST.get("original_status", artwork.original_status)

        # Print system fields
        artwork.has_prints = request.POST.get("has_prints") == "1"
        artwork.limited_edition = request.POST.get("limited_edition") == "1"
        ec = request.POST.get("edition_count")
        artwork.edition_count = int(ec) if ec else None
        artwork.signed_prints = request.POST.get("signed_prints") == "1"

        artwork.medium = request.POST.get("medium", artwork.medium)
        artwork.is_for_sale = request.POST.get("is_for_sale") == "1"
        artwork.featured = request.POST.get("featured") == "on"
        artwork.description = request.POST.get("description", artwork.description)
        if request.FILES.get("main_image"):
            artwork.main_image = request.FILES["main_image"]
        artwork.save()

        # Handle print option updates
        print_option_id = request.POST.get("print_option_id")
        if print_option_id and artwork.has_prints:
            po = get_object_or_404(PrintOption, id=print_option_id, artwork=artwork)
            po.size = request.POST.get("print_size", po.size)
            po.material = request.POST.get("print_material", po.material)
            po.finish = request.POST.get("print_finish", po.finish)
            try:
                po.price = float(request.POST.get("print_price", po.price) or po.price)
                po.stock_quantity = int(request.POST.get("print_stock_quantity", po.stock_quantity) or 0)
            except (ValueError, TypeError):
                pass
            po.save()

        messages.success(request, f'"{artwork.title}" updated.')
        return redirect("dashboard:artworks")


@admin_required
@require_POST
def toggle_featured(request):
    try:
        artwork = Artwork.objects.get(id=request.POST.get("id"))
        artwork.featured = request.POST.get("featured") == "true"
        artwork.save(update_fields=["featured"])
        return JsonResponse({"success": True})
    except (Artwork.DoesNotExist, ValueError):
        return JsonResponse({"success": False}, status=400)


@admin_required
def bulk_upload(request):
    if request.method == "POST":
        images = request.FILES.getlist("images")
        if not images:
            messages.error(request, "No images selected.")
            return redirect("dashboard:upload")

        category = request.POST.get("category", "abstract")
        artwork_type = request.POST.get("artwork_type", "painting")
        medium = request.POST.get("medium", "")
        description = request.POST.get("description", "")
        try:
            price = float(request.POST.get("price", 0) or 0)
            year_created = int(request.POST.get("year_created", 2026) or 2026)
        except (ValueError, TypeError):
            messages.error(request, "Invalid numeric values.")
            return redirect("dashboard:upload")

        count = 0
        for img in images:
            name = ".".join(img.name.rsplit(".", 1)[:-1]) if "." in img.name else img.name
            artwork = Artwork(
                title=name[:255],
                category=category,
                artwork_type=artwork_type,
                width=0,
                height=0,
                price=price,
                year_created=year_created,
                medium=medium,
                description=description,
                main_image=img,
            )
            artwork.save()
            count += 1

        messages.success(request, f"{count} artwork(s) uploaded successfully.")
        return redirect("dashboard:artworks")
    return redirect("dashboard:upload")


@admin_required
def upload_additional_image(request, pk):
    artwork = get_object_or_404(Artwork, id=pk)
    if request.method == "POST" and request.FILES.get("image"):
        img = ArtworkImage(
            artwork=artwork,
            image=request.FILES["image"],
            caption=request.POST.get("caption", ""),
        )
        img.save()
        messages.success(request, "Image added.")
    return redirect("dashboard:edit_artwork", pk=pk)


class DashboardInquiriesView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/inquiries.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["inquiries"] = Inquiry.objects.select_related("artwork", "user").all()
        return context


class DashboardOrdersView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/orders.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        orders = Order.objects.prefetch_related("order_items").all()

        # Filter by status
        status_filter = self.request.GET.get("status")
        if status_filter:
            orders = orders.filter(status=status_filter)

        # Filter by type (print vs original)
        type_filter = self.request.GET.get("type")
        if type_filter == "print":
            orders = orders.filter(order_items__print_option_label__gt="").distinct()
        elif type_filter == "original":
            orders = orders.exclude(
                pk__in=orders.filter(order_items__print_option_label__gt="").values("pk").distinct()
            )

        # Search
        q = self.request.GET.get("q")
        if q:
            orders = orders.filter(
                Q(buyer_name__icontains=q) |
                Q(buyer_email__icontains=q) |
                Q(pk__icontains=q)
            )

        context["orders"] = orders
        context["statuses"] = Order.STATUS_CHOICES
        context["current_status"] = status_filter
        return context


class DashboardOrderDetailView(AdminRequiredMixin, DetailView):
    model = Order
    template_name = "dashboard/order_detail.html"
    context_object_name = "order"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["order_items"] = self.object.order_items.all()
        context["statuses"] = Order.STATUS_CHOICES
        return context

    def post(self, request, *args, **kwargs):
        order = self.get_object()
        action = request.POST.get("action")

        if action == "update_status":
            new_status = request.POST.get("status")
            if new_status in dict(Order.STATUS_CHOICES):
                old_status = order.status
                order.status = new_status
                order.save(update_fields=["status"])

                # Send email notification on key transitions
                if new_status in ("confirmed", "shipped", "delivered", "cancelled"):
                    try:
                        send_order_status_email(order)
                        messages.success(request, f"Order #{order.pk} updated to {order.get_status_display()}. Notification sent.")
                    except Exception:
                        messages.warning(request, f"Order #{order.pk} updated but email notification failed.")
                else:
                    messages.success(request, f"Order #{order.pk} updated to {order.get_status_display()}.")

                if new_status in ("shipped", "delivered") and request.POST.get("tracking_number"):
                    order.tracking_number = request.POST.get("tracking_number", "")
                    order.tracking_url = request.POST.get("tracking_url", "")
                    order.save(update_fields=["tracking_number", "tracking_url"])

            elif action == "update_tracking":
                order.tracking_number = request.POST.get("tracking_number", order.tracking_number)
                order.tracking_url = request.POST.get("tracking_url", order.tracking_url)
                order.notes = request.POST.get("notes", order.notes)
                order.save(update_fields=["tracking_number", "tracking_url", "notes"])
                messages.success(request, "Tracking info updated.")

        return redirect("dashboard:order_detail", pk=order.pk)


class DashboardOrderInvoiceView(AdminRequiredMixin, DetailView):
    model = Order
    template_name = "dashboard/invoice.html"
    context_object_name = "order"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["order_items"] = self.object.order_items.all()
        return context


import django.db.models as models
