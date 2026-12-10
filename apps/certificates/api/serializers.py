from rest_framework import serializers

from ..models import Certificate


class CertificateSerializer(serializers.ModelSerializer):
    verification_url = serializers.URLField(read_only=True)
    artwork_title = serializers.CharField(source="artwork.title", read_only=True)
    artwork_slug = serializers.CharField(source="artwork.slug", read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Certificate
        fields = [
            "id", "serial_number", "artwork", "artwork_title", "artwork_slug",
            "issued_to_name", "issued_date", "artwork_snapshot",
            "verification_url", "is_valid", "is_revoked",
            "pdf_file", "created_at",
        ]
        read_only_fields = fields


class CertificateVerifyResponseSerializer(serializers.Serializer):
    valid = serializers.BooleanField()
    serial_number = serializers.CharField()
    artwork_title = serializers.CharField(required=False)
    artwork_slug = serializers.CharField(required=False)
    issued_to = serializers.CharField(required=False)
    issued_date = serializers.CharField(required=False)
    revoked = serializers.BooleanField(required=False)
    revoked_at = serializers.CharField(required=False, allow_null=True)
    snapshot = serializers.JSONField(required=False)
    error = serializers.CharField(required=False)
