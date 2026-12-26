from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("", views.JobRoleViewSet, basename="job-role")
urlpatterns = router.urls
