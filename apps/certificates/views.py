from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.views.generic import TemplateView

from .models import Certificate
from .services import CertificateService


class CertificateVerifyView(TemplateView):
    template_name = "certificates/verify.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        serial = kwargs.get("serial_number", "")
        result = CertificateService.verify(serial)
        context["result"] = result
        context["serial_number"] = serial
        return context


class CertificateDownloadView(TemplateView):

    def get(self, request, *args, **kwargs):
        pk = kwargs.get("pk")
        cert = get_object_or_404(Certificate, pk=pk)
        if cert.pdf_file:
            from django.http import FileResponse
            return FileResponse(
                cert.pdf_file.open("rb"),
                filename=f"COA_{cert.serial_number}.pdf",
                content_type="application/pdf",
            )
        raise Http404("PDF not available")
