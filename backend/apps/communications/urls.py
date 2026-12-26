from django.urls import path

from . import views

urlpatterns = [
    path("", views.SessionListCreate.as_view(), name="sessions"),
    path("calendar.ics", views.CalendarExport.as_view(), name="sessions-calendar"),
    path("<uuid:pk>/", views.SessionDetail.as_view(), name="session-detail"),
    path("<uuid:pk>/respond/", views.SessionRespond.as_view(), name="session-respond"),
    path("<uuid:pk>/reschedule/", views.SessionReschedule.as_view(), name="session-reschedule"),
    path("<uuid:pk>/cancel/", views.SessionCancel.as_view(), name="session-cancel"),
    path("<uuid:pk>/join/", views.SessionJoin.as_view(), name="session-join"),
    path("<uuid:pk>/end/", views.SessionEnd.as_view(), name="session-end"),
    path("<uuid:pk>/messages/", views.SessionMessages.as_view(), name="session-messages"),
    path("<uuid:pk>/notes/", views.SessionNotes.as_view(), name="session-notes"),
    path("<uuid:pk>/feedback/", views.SessionFeedbackView.as_view(), name="session-feedback"),
    path("<uuid:pk>/consent/", views.SessionConsent.as_view(), name="session-consent"),
    path("<uuid:pk>/recordings/", views.SessionRecordings.as_view(), name="session-recordings"),
    path("<uuid:pk>/recordings/<uuid:rid>/", views.RecordingItem.as_view(), name="session-recording"),
]
