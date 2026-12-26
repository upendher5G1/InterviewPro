from rest_framework import serializers

from .models import CandidateProfile, Education, WorkExperience
from .services import profile_completeness


class EducationSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = Education
        fields = ("id", "institution", "degree", "field_of_study", "start_year", "end_year", "grade")

    def validate(self, attrs):
        start, end = attrs.get("start_year"), attrs.get("end_year")
        if start and end and end < start:
            raise serializers.ValidationError({"end_year": "End year cannot be before start year."})
        return attrs


class WorkExperienceSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)

    class Meta:
        model = WorkExperience
        fields = ("id", "company_name", "title", "start_date", "end_date", "is_current", "description")

    def validate(self, attrs):
        start, end = attrs.get("start_date"), attrs.get("end_date")
        if attrs.get("is_current") and end:
            raise serializers.ValidationError({"end_date": "A current position cannot have an end date."})
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date cannot be before start date."})
        return attrs


class CandidateProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    experience_level = serializers.CharField(read_only=True)
    education = EducationSerializer(many=True, read_only=True)
    experience = WorkExperienceSerializer(many=True, read_only=True)
    completeness = serializers.SerializerMethodField()

    class Meta:
        model = CandidateProfile
        fields = ("id", "phone", "headline", "summary", "location", "years_experience", "experience_level", "skills",
                  "linkedin_url", "github_url", "portfolio_url", "is_discoverable", "education", "experience", "completeness",
                  "updated_at")

    def get_completeness(self, obj):
        return profile_completeness(obj)

    def validate_years_experience(self, value):
        if value < 0 or value > 60:
            raise serializers.ValidationError("Enter a value between 0 and 60.")
        return value

    def validate_skills(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Skills must be a list.")
        cleaned, seen = [], set()
        for item in value:
            if not isinstance(item, str):
                raise serializers.ValidationError("Each skill must be text.")
            skill = " ".join(item.split())
            if not skill:
                continue
            if len(skill) > 40:
                raise serializers.ValidationError("Each skill must be 40 characters or fewer.")
            if skill.lower() not in seen:
                seen.add(skill.lower())
                cleaned.append(skill)
        if len(cleaned) > 50:
            raise serializers.ValidationError("At most 50 skills.")
        return cleaned
