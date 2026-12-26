from rest_framework import serializers

from apps.job_roles.models import JobRole


class StartAttemptSerializer(serializers.Serializer):
    role = serializers.SlugRelatedField(slug_field="public_id", queryset=JobRole.objects.filter(is_active=True))


class AnswerSerializer(serializers.Serializer):
    question = serializers.UUIDField()
    answer_text = serializers.CharField(required=False, allow_blank=True, max_length=10000)
    selected_option = serializers.CharField(required=False, allow_blank=True, max_length=1)
    code = serializers.CharField(required=False, allow_blank=True, max_length=10000)
    language = serializers.CharField(required=False, allow_blank=True, max_length=20)
    skipped = serializers.BooleanField(required=False, default=False)
    input_mode = serializers.ChoiceField(choices=["TEXT", "VOICE"], required=False, default="TEXT")
    transcript_source = serializers.ChoiceField(choices=["BROWSER_STT", "PROVIDER_STT"], required=False)
