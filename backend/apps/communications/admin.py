from django.contrib import admin

from .models import InterviewSession, Recording, SessionFeedback, VideoRoom

admin.site.register(InterviewSession)
admin.site.register(VideoRoom)
admin.site.register(Recording)
admin.site.register(SessionFeedback)
