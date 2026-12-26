"""Declarative registry of the resources administrators can manage. One generic viewset serves them all, so every
resource gets the same pagination, search, validation, audit logging and safe-delete behaviour."""
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model

from apps.ai_interviewer.models import AIInterviewConfig
from apps.common.models import AuditLog, PlatformSetting
from apps.companies.models import Company
from apps.interviews.models import InterviewRound, InterviewTemplate
from apps.job_roles.models import JobRole, RoleCategory, RoleSkill
from apps.question_bank.models import QuestionBank
from apps.subscriptions.models import Plan

User = get_user_model()


@dataclass
class Resource:
    model: type
    fields: list
    read_only: list = field(default_factory=list)
    slugs: dict = field(default_factory=dict)          # fk field -> slug field used in the API
    fk_resources: dict = field(default_factory=dict)   # fk field -> resource name (for UI dropdowns)
    search: list = field(default_factory=list)
    filters: dict = field(default_factory=dict)        # query param -> ORM lookup
    methods: tuple = ("list", "retrieve", "create", "partial_update", "destroy")
    ordering: tuple = ("-id",)
    lookup: str = "public_id"
    label: str = ""


RESOURCES = {
    "users": Resource(User, ["email", "role", "is_active", "is_email_verified", "date_joined", "last_login"],
                      read_only=["email", "date_joined", "last_login"], search=["email"],
                      filters={"role": "role", "is_active": "is_active", "is_email_verified": "is_email_verified"},
                      methods=("list", "retrieve", "partial_update"), ordering=("-date_joined",), label="Users"),
    "companies": Resource(Company, ["name", "website", "industry", "size", "location", "description", "is_active",
                                    "created_at"], read_only=["created_at"], search=["name", "industry"],
                          filters={"is_active": "is_active"}, methods=("list", "retrieve", "partial_update", "destroy"),
                          label="Companies"),
    "role-categories": Resource(RoleCategory, ["code", "name"], search=["name", "code"], label="Role categories"),
    "job-roles": Resource(JobRole, ["category", "name", "slug", "description", "is_active"], slugs={"category": "code"},
                          fk_resources={"category": "role-categories"}, search=["name"],
                          filters={"is_active": "is_active", "category": "category__code"}, label="Job roles"),
    "role-skills": Resource(RoleSkill, ["role", "name", "is_core", "weight"], slugs={"role": "public_id"},
                            fk_resources={"role": "job-roles"}, search=["name"], filters={"role": "role__public_id"},
                            label="Role skills"),
    "interview-templates": Resource(InterviewTemplate, ["role", "name", "is_default", "is_active", "history_window",
                                                        "default_passing_score"], slugs={"role": "public_id"},
                                    fk_resources={"role": "job-roles"}, search=["name"],
                                    filters={"is_active": "is_active"}, label="Interview templates"),
    "interview-rounds": Resource(InterviewRound, ["template", "round_number", "round_type", "title", "question_count",
                                                  "passing_score", "time_limit_seconds", "weights", "follow_ups_max"],
                                 slugs={"template": "public_id"}, fk_resources={"template": "interview-templates"},
                                 filters={"template": "template__public_id", "round_number": "round_number"},
                                 ordering=("template_id", "round_number"), label="Interview rounds"),
    "question-bank": Resource(QuestionBank, ["role", "audience", "round_type", "question_type", "difficulty", "text",
                                             "options", "correct_option", "reference_answer", "keywords", "test_cases",
                                             "starter_code", "language", "skills", "time_limit_seconds", "source",
                                             "is_active"], read_only=["source"], slugs={"role": "public_id"},
                              fk_resources={"role": "job-roles"}, search=["text"],
                              filters={"round_type": "round_type", "question_type": "question_type",
                                       "difficulty": "difficulty", "audience": "audience", "is_active": "is_active",
                                       "role": "role__public_id", "source": "source"}, label="Question bank"),
    "ai-configs": Resource(AIInterviewConfig, ["role", "name", "persona_name", "tone", "intro_template",
                                               "outro_template", "follow_ups_enabled", "voice_enabled", "is_default",
                                               "is_active"], slugs={"role": "public_id"},
                           fk_resources={"role": "job-roles"}, search=["name"], label="AI interviewer"),
    "plans": Resource(Plan, ["code", "name", "description", "price_minor", "currency", "period_days",
                             "interviews_per_period", "is_active", "sort_order"], search=["name", "code"],
                      ordering=("sort_order",), methods=("list", "retrieve", "create", "partial_update"), label="Plans"),
    "platform-settings": Resource(PlatformSetting, ["key", "value", "description", "updated_at"],
                                  read_only=["updated_at"], search=["key"], lookup="key", ordering=("key",),
                                  methods=("list", "retrieve", "create", "partial_update", "destroy"),
                                  label="Platform settings"),
    "audit-logs": Resource(AuditLog, ["actor_email", "action", "target_type", "target_id", "metadata", "ip_address",
                                      "created_at"], read_only=["actor_email", "action", "target_type", "target_id",
                                                                "metadata", "ip_address", "created_at"],
                           search=["actor_email", "action", "target_id"],
                           filters={"action": "action", "target_type": "target_type"},
                           methods=("list", "retrieve"), ordering=("-created_at", "-id"), lookup="pk", label="Audit log"),
}
