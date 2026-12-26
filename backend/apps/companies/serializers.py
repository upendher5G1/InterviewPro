from rest_framework import serializers

from .models import Company, RecruiterProfile


class CompanySerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = Company
        fields = ("id", "name", "website", "industry", "size", "location", "description", "is_active",
                  "created_at", "updated_at")
        read_only_fields = ("is_active", "created_at", "updated_at")


class RecruiterProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", required=False, allow_blank=True)
    last_name = serializers.CharField(source="user.last_name", required=False, allow_blank=True)
    company = CompanySerializer(read_only=True)

    class Meta:
        model = RecruiterProfile
        fields = ("id", "email", "first_name", "last_name", "job_title", "phone", "bio", "company")

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        for field, value in user_data.items():
            setattr(instance.user, field, value)
        if user_data:
            instance.user.save(update_fields=list(user_data))
        return super().update(instance, validated_data)
