from django.contrib import admin

from .models import JobRole, RoleCategory, RoleSkill

admin.site.register(RoleCategory)
admin.site.register(JobRole)
admin.site.register(RoleSkill)
