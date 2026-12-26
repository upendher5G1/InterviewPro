from rest_framework import serializers

from apps.job_roles.models import JobRole

from .models import Job, JobSkill


class JobSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    role = serializers.SlugRelatedField(slug_field="public_id", queryset=JobRole.objects.filter(is_active=True),
                                        required=False, allow_null=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    company = serializers.SerializerMethodField()
    skills = serializers.ListField(child=serializers.CharField(max_length=100), required=False, write_only=True)
    applications_count = serializers.SerializerMethodField()
    has_applied = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = ("id", "title", "description", "location", "employment_type", "experience_min", "experience_max",
                  "status", "role", "role_name", "company", "skills", "applications_count", "has_applied",
                  "created_at", "updated_at")
        read_only_fields = ("created_at", "updated_at")

    def get_company(self, obj):
        return {"id": str(obj.company.public_id), "name": obj.company.name, "location": obj.company.location}

    def get_applications_count(self, obj):
        user = self.context["request"].user
        return obj.applications.count() if user.role != "CANDIDATE" else None

    def get_has_applied(self, obj):
        user = self.context["request"].user
        if user.role != "CANDIDATE":
            return None
        return obj.applications.filter(candidate=user).exists()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["skills"] = [s.name for s in instance.skills.all()]
        return data

    def validate(self, attrs):
        low = attrs.get("experience_min", getattr(self.instance, "experience_min", 0))
        high = attrs.get("experience_max", getattr(self.instance, "experience_max", None))
        if high is not None and low is not None and high < low:
            raise serializers.ValidationError({"experience_max": "Maximum cannot be lower than minimum."})
        status = attrs.get("status", getattr(self.instance, "status", Job.Status.DRAFT))
        description = attrs.get("description", getattr(self.instance, "description", ""))
        if status == Job.Status.OPEN and len(description.strip()) < 20:
            raise serializers.ValidationError({"description": "Add a description (20+ characters) before publishing."})
        return attrs

    @staticmethod
    def _clean_skills(names):
        seen, cleaned = set(), []
        for name in names:
            name = " ".join(name.split())
            if name and name.lower() not in seen:
                seen.add(name.lower())
                cleaned.append(name)
        return cleaned[:30]

    def _save_skills(self, job, names):
        job.skills.all().delete()
        JobSkill.objects.bulk_create([JobSkill(job=job, name=n) for n in self._clean_skills(names)])

    def create(self, validated_data):
        skills = validated_data.pop("skills", None)
        job = super().create(validated_data)
        if skills is None and job.role:
            skills = list(job.role.skills.filter(is_core=True).values_list("name", flat=True))
        self._save_skills(job, skills or [])
        return job

    def update(self, instance, validated_data):
        skills = validated_data.pop("skills", None)
        job = super().update(instance, validated_data)
        if skills is not None:
            self._save_skills(job, skills)
        return job
