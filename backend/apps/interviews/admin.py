from django.apps import apps as django_apps
from django.contrib import admin

for model in django_apps.get_app_config(__name__.split(".")[1]).get_models():
    try:
        admin.site.register(model)
    except admin.sites.AlreadyRegistered:
        pass
