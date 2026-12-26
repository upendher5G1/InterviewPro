from django.contrib import admin

from .models import CandidateProfile, Education, WorkExperience

admin.site.register(CandidateProfile)
admin.site.register(Education)
admin.site.register(WorkExperience)
