from rest_framework import serializers

from apps.accounts.models import User

from .models import SessionFeedback


class CreateSessionSerializer(serializers.Serializer):
    candidate = serializers.SlugRelatedField(slug_field="public_id", queryset=User.objects.filter(role="CANDIDATE", is_active=True))
    title = serializers.CharField(max_length=200)
    scheduled_start = serializers.DateTimeField()
    duration_minutes = serializers.IntegerField(min_value=1, max_value=600, default=45)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


class RescheduleSerializer(serializers.Serializer):
    scheduled_start = serializers.DateTimeField()
    duration_minutes = serializers.IntegerField(min_value=1, max_value=600, required=False)


class RespondSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class ConsentSerializer(serializers.Serializer):
    granted = serializers.BooleanField()


class NoteSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=5000)


class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = SessionFeedback
        fields = ["rating", "recommendation", "strengths", "weaknesses", "comments"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rating must be 1-5.")
        return value
