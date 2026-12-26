from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views
from .resources import RESOURCES

router = SimpleRouter()
for name, res in RESOURCES.items():
    router.register(name, views.make_viewset(name, res), basename=f"admin-{name}")

urlpatterns = [
    path("resources/", views.ResourceIndex.as_view(), name="admin-resources"),
    path("stats/", views.Stats.as_view(), name="admin-stats"),
    path("broadcast/", views.Broadcast.as_view(), name="admin-broadcast"),
    path("", include(router.urls)),
]
