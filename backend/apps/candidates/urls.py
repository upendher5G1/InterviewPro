from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("education", views.EducationViewSet, basename="candidate-education")
router.register("experience", views.ExperienceViewSet, basename="candidate-experience")

urlpatterns = [
    path("profile/", views.CandidateProfileView.as_view(), name="candidate-profile"),
    path("resumes/", include("apps.resumes.urls")),
    path("", include(router.urls)),
]
