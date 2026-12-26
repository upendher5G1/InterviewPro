import copy
from datetime import timedelta

from django.core.exceptions import FieldError, ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Avg, Count, ProtectedError, Q, Sum
from django.db.models.deletion import RestrictedError
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.serializers import ModelSerializer
from rest_framework.utils.field_mapping import get_relation_kwargs
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsAdminRole
from apps.applications.models import Application
from apps.common.audit import log_action
from apps.common.pagination import StandardPagination
from apps.communications.models import InterviewSession
from apps.interviews.models import AttemptRound, InterviewAttempt
from apps.interviews.views import _api_error
from apps.question_bank.models import QuestionBank
from apps.subscriptions.models import Payment

from .resources import RESOURCES, Resource


def build_serializer(name, res: Resource):
    has_public = any(f.name == "public_id" for f in res.model._meta.fields)

    class Base(ModelSerializer):
        id = serializers.UUIDField(source="public_id", read_only=True) if has_public else serializers.IntegerField(source="pk", read_only=True)
        label = serializers.SerializerMethodField()

        def get_label(self, obj):
            return str(obj)[:120]

        def build_relational_field(self, field_name, relation_info):
            kwargs = get_relation_kwargs(field_name, relation_info)
            kwargs.pop("view_name", None)
            kwargs.pop("to_field", None)
            kwargs["slug_field"] = res.slugs.get(field_name, "public_id")
            return serializers.SlugRelatedField, kwargs

        def validate(self, attrs):
            # run the model's own clean() so admin edits obey the same rules the engine relies on
            if self.instance is not None:
                candidate = copy.copy(self.instance)
                for key, value in attrs.items():
                    setattr(candidate, key, value)
            else:
                candidate = res.model(**attrs)
            try:
                candidate.clean()
            except DjangoValidationError as exc:
                raise ValidationError(exc.message_dict if hasattr(exc, "error_dict") else exc.messages)
            return attrs

        class Meta:
            model = res.model
            fields = ["id", "label"] + res.fields
            read_only_fields = res.read_only

    Base.__name__ = f"Admin{name.title().replace('-', '')}Serializer"
    return Base


class GenericAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminRole]
    pagination_class = StandardPagination
    resource_name: str
    resource: Resource

    def get_queryset(self):
        qs = self.resource.model.objects.all()
        params = self.request.query_params
        for param, lookup in self.resource.filters.items():
            if params.get(param) not in (None, ""):
                value = params[param]
                if value.lower() in ("true", "false") and lookup in ("is_active", "is_email_verified", "is_core"):
                    value = value.lower() == "true"
                try:
                    qs = qs.filter(**{lookup: value})
                    list(qs[:0])  # force validation of the value now so a bad filter is a 400, not a 500
                except (ValueError, DjangoValidationError, FieldError):
                    raise ValidationError({param: "Invalid filter value."})
        q = params.get("search")
        if q and self.resource.search:
            cond = Q()
            for f in self.resource.search:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        return qs.order_by(*self.resource.ordering)

    def get_object(self):
        lookup = self.resource.lookup
        try:
            return super().get_object()
        except (ValueError, DjangoValidationError):
            from rest_framework.exceptions import NotFound
            raise NotFound()

    # -- audited writes -------------------------------------------------------------------------
    def _audit(self, verb, obj, **extra):
        log_action(self.request.user, f"admin.{self.resource_name}.{verb}", obj, self.request, **extra)

    def perform_create(self, serializer):
        extra = {}
        if any(f.name == "created_by" for f in self.resource.model._meta.fields):
            extra["created_by"] = self.request.user
        if self.resource.model.__name__ == "PlatformSetting":
            extra["updated_by"] = self.request.user
        if self.resource_name == "question-bank":
            extra["source"] = "MANUAL"
        try:
            obj = serializer.save(**extra)
        except IntegrityError:
            raise ValidationError({"detail": "That conflicts with an existing record (duplicate or invalid link)."})
        self._audit("create", obj)

    def perform_update(self, serializer):
        before = {k: getattr(serializer.instance, k, None) for k in serializer.validated_data if k in self.resource.fields}
        self.before_update(serializer)
        extra = {"updated_by": self.request.user} if self.resource.model.__name__ == "PlatformSetting" else {}
        try:
            obj = serializer.save(**extra)
        except IntegrityError:
            raise ValidationError({"detail": "That conflicts with an existing record."})
        self._audit("update", obj, changed={k: str(v)[:80] for k, v in serializer.validated_data.items()},
                    previous={k: str(v)[:80] for k, v in before.items()})
        self.after_update(obj)

    def before_update(self, serializer):
        pass

    def after_update(self, obj):
        pass

    def before_delete(self, obj):
        pass

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        self.before_delete(obj)
        label = str(obj)[:120]
        try:
            obj.delete()
        except (ProtectedError, RestrictedError):
            raise _api_error(409, "This record is in use and cannot be deleted. Deactivate it instead.", "in_use")
        self._audit("delete", None, label=label)
        return Response(status=204)

    @action(detail=False, methods=["get"], url_path="schema")
    def describe(self, request):
        """Field metadata so the admin UI can render forms and tables generically."""
        ser = self.get_serializer_class()()
        fields = []
        for name, f in ser.fields.items():
            kind = ("boolean" if isinstance(f, serializers.BooleanField) else
                    "integer" if isinstance(f, serializers.IntegerField) else
                    "number" if isinstance(f, (serializers.FloatField, serializers.DecimalField)) else
                    "datetime" if isinstance(f, serializers.DateTimeField) else
                    "relation" if isinstance(f, serializers.SlugRelatedField) else
                    "choice" if isinstance(f, serializers.ChoiceField) else
                    "json" if isinstance(f, serializers.JSONField) else
                    "text" if isinstance(getattr(f, "style", None), dict) and f.style.get("base_template") == "textarea" else
                    "string")
            item = {"name": name, "type": kind, "read_only": f.read_only, "required": f.required and not f.read_only}
            if kind == "choice":
                item["choices"] = [{"value": k, "label": str(v)} for k, v in f.choices.items()]
            if kind == "relation":
                item["resource"] = self.resource.fk_resources.get(name)
            fields.append(item)
        return Response({"resource": self.resource_name, "label": self.resource.label, "fields": fields,
                         "methods": list(self.resource.methods), "search": bool(self.resource.search),
                         "filters": list(self.resource.filters)})


class UserAdminViewSet(GenericAdminViewSet):
    """Role/status changes with guard rails: no self-lockout and never zero active administrators."""

    def before_update(self, serializer):
        user, data = serializer.instance, serializer.validated_data
        if user.pk == self.request.user.pk and ("role" in data or data.get("is_active") is False):
            raise _api_error(409, "You cannot change your own role or deactivate yourself.", "self_change")
        loses_admin = user.role == Role.ADMIN and user.is_active and (
            data.get("role", user.role) != Role.ADMIN or data.get("is_active", True) is False)
        if loses_admin and not User.objects.filter(role=Role.ADMIN, is_active=True).exclude(pk=user.pk).exists():
            raise _api_error(409, "There must always be at least one active administrator.", "last_admin")

    def after_update(self, user):
        if not user.is_active:  # end their sessions: refresh tokens stop working immediately
            try:
                from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
                for token in OutstandingToken.objects.filter(user=user):
                    BlacklistedToken.objects.get_or_create(token=token)
            except Exception:
                pass
        if user.role == Role.CANDIDATE:
            from apps.candidates.services import get_or_create_profile
            get_or_create_profile(user)
        elif user.role == Role.RECRUITER:
            from apps.companies.models import RecruiterProfile
            RecruiterProfile.objects.get_or_create(user=user)


class TemplateAdminViewSet(GenericAdminViewSet):
    def before_delete(self, obj):
        if obj.is_default:
            raise _api_error(409, "The default template cannot be deleted. Edit it instead.", "default_protected")


class RoundAdminViewSet(GenericAdminViewSet):
    def before_delete(self, obj):
        if obj.template.is_default:
            raise _api_error(409, "Rounds of the default template cannot be deleted.", "default_protected")

    def perform_create(self, serializer):
        template = serializer.validated_data["template"]
        if template.rounds.count() >= 5:
            raise ValidationError({"template": "A template has exactly five rounds."})
        super().perform_create(serializer)


def make_viewset(name, res):
    base = {"users": UserAdminViewSet, "interview-templates": TemplateAdminViewSet,
            "interview-rounds": RoundAdminViewSet}.get(name, GenericAdminViewSet)
    attrs = {"resource_name": name, "resource": res, "lookup_field": res.lookup, "lookup_value_regex": "[^/]+",
             "serializer_class": build_serializer(name, res), "queryset": res.model.objects.all(),
             "http_method_names": [m for m in ("get", "post", "patch", "delete", "head", "options")
                                   if m not in ("post",) or "create" in res.methods]}
    methods = res.methods
    if "destroy" not in methods:
        attrs["http_method_names"] = [m for m in attrs["http_method_names"] if m != "delete"]
    if "partial_update" not in methods:
        attrs["http_method_names"] = [m for m in attrs["http_method_names"] if m != "patch"]
    return type(f"{name.title().replace('-', '')}AdminViewSet", (base,), attrs)


@extend_schema(tags=["admin"], responses={200: dict})
class ResourceIndex(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        return Response([{"name": n, "label": r.label, "methods": list(r.methods)} for n, r in RESOURCES.items()])


@extend_schema(tags=["admin"], responses={200: dict})
class Stats(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        since = timezone.now() - timedelta(days=30)
        rounds = (AttemptRound.objects.exclude(state="IN_PROGRESS").values("round_number")
                  .annotate(total=Count("id"), passed=Count("id", filter=Q(state="PASSED")),
                            avg=Avg("score")).order_by("round_number"))
        revenue = Payment.objects.filter(status="PAID").values("currency").annotate(total=Sum("amount_minor"))
        return Response({
            "users": {"by_role": dict(User.objects.values_list("role").annotate(n=Count("id"))),
                      "new_last_30_days": User.objects.filter(date_joined__gte=since).count(),
                      "inactive": User.objects.filter(is_active=False).count()},
            "interviews": {"by_status": dict(InterviewAttempt.objects.values_list("status").annotate(n=Count("id"))),
                           "rounds": [{"round_number": r["round_number"], "finished": r["total"], "passed": r["passed"],
                                       "pass_rate": round(100 * r["passed"] / r["total"], 1) if r["total"] else None,
                                       "average_score": round(float(r["avg"]), 1) if r["avg"] is not None else None}
                                      for r in rounds]},
            "applications": dict(Application.objects.values_list("status").annotate(n=Count("id"))),
            "live_sessions": dict(InterviewSession.objects.values_list("status").annotate(n=Count("id"))),
            "revenue": {r["currency"]: r["total"] for r in revenue},
            "question_bank": dict(QuestionBank.objects.filter(is_active=True).values_list("round_type")
                                  .annotate(n=Count("id"))),
        })


class BroadcastSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=500, allow_blank=True, default="")
    audience = serializers.ChoiceField(choices=["ALL", "CANDIDATE", "RECRUITER"], default="ALL")


@extend_schema(tags=["admin"], request=BroadcastSerializer, responses={200: dict})
class Broadcast(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request):
        from django.db import transaction
        from apps.notifications.models import Notification
        from apps.notifications.services import _push, serialize
        s = BroadcastSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        users = User.objects.filter(is_active=True)
        if d["audience"] != "ALL":
            users = users.filter(role=d["audience"])
        users = list(users[:20000])
        with transaction.atomic():
            rows = Notification.objects.bulk_create([Notification(user=u, kind="announcement", title=d["title"],
                                                                  body=d["body"]) for u in users])
            payloads = [(u.pk, serialize(n)) for u, n in zip(users, rows)]
            transaction.on_commit(lambda: [_push(pk, p) for pk, p in payloads])
        log_action(request.user, "admin.broadcast", None, request, audience=d["audience"], recipients=len(users), title=d["title"])
        return Response({"recipients": len(users)})
