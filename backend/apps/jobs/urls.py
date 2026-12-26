from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("", views.JobViewSet, basename="job")
urlpatterns = router.urls
