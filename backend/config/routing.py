"""WebSocket routes for notifications, interview events, and live sessions."""
from django.urls import path

from apps.communications.consumers import SessionRoomConsumer
from apps.interviews.consumers import InterviewEventsConsumer
from apps.notifications.consumers import NotificationConsumer

websocket_urlpatterns = [
    path("ws/notifications/", NotificationConsumer.as_asgi()),
    path("ws/interviews/<uuid:attempt_id>/", InterviewEventsConsumer.as_asgi()),
    path("ws/sessions/<uuid:session_id>/", SessionRoomConsumer.as_asgi()),
]
