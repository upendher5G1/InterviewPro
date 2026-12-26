from rest_framework import serializers

from .models import JobRole, RoleCategory, RoleSkill


class RoleSkillSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = RoleSkill
        fields = ("id", "name", "is_core", "weight")

    def validate_weight(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Weight must be between 1 and 5.")
        return value


class RoleCategorySerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = RoleCategory
        fields = ("id", "code", "name")


class JobRoleSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    category = RoleCategorySerializer(read_only=True)
    skills = RoleSkillSerializer(many=True, read_only=True)

    class Meta:
        model = JobRole
        fields = ("id", "name", "slug", "description", "is_active", "category", "skills")
