from django.urls import path

from . import views

urlpatterns = [
    path("", views.NotificationList.as_view(), name="notifications"),
    path("unread-count/", views.UnreadCount.as_view(), name="notifications-unread"),
    path("read-all/", views.MarkAllRead.as_view(), name="notifications-read-all"),
    path("<uuid:pk>/read/", views.MarkRead.as_view(), name="notification-read"),
]
