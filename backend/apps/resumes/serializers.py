from rest_framework import serializers

from .models import Resume


class ResumeSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    has_text = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = ("id", "original_name", "size_bytes", "page_count", "status", "error", "is_primary", "has_text",
                  "created_at")

    def get_has_text(self, obj):
        return bool(obj.extracted_text)


class ResumeUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
