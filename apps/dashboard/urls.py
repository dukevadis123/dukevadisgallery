from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardHomeView.as_view(), name="home"),
    path("artworks/", views.DashboardArtworksView.as_view(), name="artworks"),
    path("upload/", views.DashboardUploadView.as_view(), name="upload"),
    path("bulk-upload/", views.bulk_upload, name="bulk_upload"),
    path("artworks/<int:pk>/edit/", views.DashboardEditArtworkView.as_view(), name="edit_artwork"),
    path("artworks/<int:pk>/add-image/", views.upload_additional_image, name="upload_additional_image"),
    path("artworks/toggle-featured/", views.toggle_featured, name="artwork_toggle_featured"),
    path("inquiries/", views.DashboardInquiriesView.as_view(), name="inquiries"),
    path("orders/", views.DashboardOrdersView.as_view(), name="orders"),
    path("orders/<int:pk>/", views.DashboardOrderDetailView.as_view(), name="order_detail"),
    path("orders/<int:pk>/invoice/", views.DashboardOrderInvoiceView.as_view(), name="order_invoice"),
]
