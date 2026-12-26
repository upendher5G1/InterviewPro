from django.urls import path

from . import views

UUID = "<uuid:pk>"
urlpatterns = [
    path("capabilities/", views.Capabilities.as_view(), name="interview-capabilities"),
    path("", views.AttemptListCreate.as_view(), name="interview-list"),
    path(f"{UUID}/", views.AttemptDetail.as_view(), name="interview-detail"),
    path(f"{UUID}/end/", views.AttemptEnd.as_view(), name="interview-end"),
    path(f"{UUID}/rounds/<int:number>/", views.RoundDetail.as_view(), name="interview-round"),
    path(f"{UUID}/rounds/<int:number>/start/", views.RoundStart.as_view(), name="interview-round-start"),
    path(f"{UUID}/rounds/<int:number>/retry/", views.RoundRetry.as_view(), name="interview-round-retry"),
    path(f"{UUID}/rounds/<int:number>/answers/", views.RoundAnswer.as_view(), name="interview-answer"),
    path(f"{UUID}/rounds/<int:number>/run-code/", views.RoundRunCode.as_view(), name="interview-run-code"),
    path(f"{UUID}/rounds/<int:number>/transcribe/", views.RoundTranscribe.as_view(), name="interview-transcribe"),
    path(f"{UUID}/rounds/<int:number>/speech/", views.RoundSpeech.as_view(), name="interview-speech"),
    path(f"{UUID}/rounds/<int:number>/finish/", views.RoundFinish.as_view(), name="interview-round-finish"),
]
