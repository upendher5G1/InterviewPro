from rest_framework import serializers

from apps.jobs.models import Job

from .models import Application


def candidate_summary(user):
    profile = getattr(user, "candidate_profile", None)
    return {
        "id": str(user.public_id),
        "name": f"{user.first_name} {user.last_name}".strip() or user.email,
        "email": user.email,
        "headline": profile.headline if profile else "",
        "location": profile.location if profile else "",
        "years_experience": str(profile.years_experience) if profile else "0.0",
        "experience_level": profile.experience_level if profile else "FRESHER",
        "skills": profile.skills if profile else [],
    }


class ApplicationSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    job = serializers.SlugRelatedField(slug_field="public_id", queryset=Job.objects.filter(status=Job.Status.OPEN))
    job_detail = serializers.SerializerMethodField()
    candidate = serializers.SerializerMethodField()
    resume_name = serializers.CharField(source="resume.original_name", read_only=True, default=None)

    class Meta:
        model = Application
        fields = ("id", "job", "job_detail", "candidate", "status", "cover_note", "recruiter_notes", "resume_name",
                  "created_at", "status_changed_at")
        read_only_fields = ("status", "created_at", "status_changed_at")

    def get_job_detail(self, obj):
        return {"id": str(obj.job.public_id), "title": obj.job.title, "company": obj.job.company.name,
                "status": obj.job.status}

    def get_candidate(self, obj):
        if self.context["request"].user.role == "CANDIDATE":
            return None
        return candidate_summary(obj.candidate)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context["request"].user.role == "CANDIDATE":
            data.pop("recruiter_notes", None)  # internal notes are never exposed to candidates
        return data


class RecruiterApplicationUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Application.Status.APPLIED, Application.Status.SHORTLISTED,
                                              Application.Status.REJECTED], required=False)
    recruiter_notes = serializers.CharField(max_length=4000, required=False, allow_blank=True)
