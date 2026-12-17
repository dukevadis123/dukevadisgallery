from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView
from django.views.static import serve
from django.urls import re_path
from django.http import HttpResponse

from apps.gallery import views as gallery_views
from config.sitemaps import StaticViewSitemap, ArtworkSitemap

sitemaps = {
    "static": StaticViewSitemap,
    "artworks": ArtworkSitemap,
}

def healthcheck(request):
    return HttpResponse("ok")

urlpatterns = [
    path("healthz", healthcheck),
    path("", gallery_views.HomePageView.as_view(), name="home"),
    path("profile/", gallery_views.ArtistProfileView.as_view(), name="profile"),
    path("contact/", gallery_views.ContactView.as_view(), name="contact"),
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("gallery/", include("apps.gallery.urls")),
    path("orders/", include("apps.orders.urls")),
    path("certificate/", include("apps.certificates.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("api-auth/", include("rest_framework.urls")),
    path("ckeditor5/", include("django_ckeditor_5.urls")),
    path(
        "robots.txt",
        TemplateView.as_view(
            template_name="robots.txt",
            content_type="text/plain",
            extra_context={"SITE_URL": settings.SITE_URL.rstrip("/")},
        ),
    ),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]

urlpatterns += [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    import debug_toolbar
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
