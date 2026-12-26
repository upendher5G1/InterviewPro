from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.pagination import StandardPagination
from apps.common.ws import issue_ticket

from .models import Notification
from .services import serialize


@extend_schema(tags=["notifications"], responses={200: dict})
class NotificationList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user)
        if request.query_params.get("unread") in ("1", "true"):
            qs = qs.filter(is_read=False)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response([serialize(n) for n in page])


@extend_schema(tags=["notifications"], responses={200: dict})
class UnreadCount(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"unread": Notification.objects.filter(user=request.user, is_read=False).count()})


@extend_schema(tags=["notifications"], request=None, responses={200: dict})
class MarkRead(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            n = Notification.objects.get(public_id=pk, user=request.user)
        except Notification.DoesNotExist:
            raise NotFound()
        if not n.is_read:
            n.is_read, n.read_at = True, timezone.now()
            n.save(update_fields=["is_read", "read_at", "updated_at"])
        return Response(serialize(n))


@extend_schema(tags=["notifications"], request=None, responses={200: dict})
class MarkAllRead(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"marked": updated})


class TicketRequest(serializers.Serializer):
    scope = serializers.ChoiceField(choices=["notifications", "attempt", "session"])
    id = serializers.UUIDField(required=False)


@extend_schema(tags=["notifications"], request=TicketRequest, responses={200: dict})
class WSTicket(APIView):
    """Issues a one-use ticket (valid 60 s) for opening a WebSocket. The scope is checked against real permissions."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.conf import settings
        s = TicketRequest(data=request.data)
        s.is_valid(raise_exception=True)
        scope, target = s.validated_data["scope"], s.validated_data.get("id")
        if scope == "notifications":
            full = "notifications"
        else:
            if target is None:
                raise serializers.ValidationError({"id": "Required for this scope."})
            if scope == "attempt":
                from apps.interviews.models import InterviewAttempt
                if not InterviewAttempt.objects.filter(public_id=target, candidate=request.user).exists():
                    raise NotFound()
            else:
                from apps.communications.services import session_for_participant
                if session_for_participant(request.user, target) is None:
                    raise NotFound()
            full = f"{scope}:{target}"
        return Response({"ticket": issue_ticket(request.user, full), "expires_in": settings.WS_TICKET_TTL})
