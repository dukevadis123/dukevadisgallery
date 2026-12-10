from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Certificate
from ..services import CertificateService
from .serializers import CertificateSerializer


class CertificateVerifyAPIView(APIView):
    permission_classes = []
    authentication_classes = []

    def get(self, request, serial_number):
        result = CertificateService.verify(serial_number)
        return Response(result)


class CertificateDetailAPIView(APIView):

    def get(self, request, pk):
        cert = Certificate.objects.filter(pk=pk).first()
        if not cert:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        ser = CertificateSerializer(cert)
        return Response(ser.data)


class CertificateRevokeAPIView(APIView):

    def post(self, request, serial_number):
        if not request.user.is_staff:
            return Response({"error": "Unauthorized"}, status=status.HTTP_403_FORBIDDEN)
        result = CertificateService.revoke(serial_number)
        if result["success"]:
            return Response(result)
        return Response(result, status=status.HTTP_404_NOT_FOUND)
