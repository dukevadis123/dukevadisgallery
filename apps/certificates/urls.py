from django.urls import path, register_converter

from . import views
from .api import views as api_views


class SerialNumberConverter:
    regex = r"[A-Z0-9\-]+"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(SerialNumberConverter, "serial")

app_name = "certificate"

urlpatterns = [
    path("verify/<serial:serial_number>/", views.CertificateVerifyView.as_view(), name="verify"),
    path("<int:pk>/download/", views.CertificateDownloadView.as_view(), name="download"),

    # API
    path("api/verify/<serial:serial_number>/", api_views.CertificateVerifyAPIView.as_view(), name="api-verify"),
    path("api/<int:pk>/", api_views.CertificateDetailAPIView.as_view(), name="api-detail"),
    path("api/revoke/<serial:serial_number>/", api_views.CertificateRevokeAPIView.as_view(), name="api-revoke"),
]
