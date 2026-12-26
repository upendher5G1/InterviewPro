from django.urls import path

from . import candidate_views, views

urlpatterns = [
    path("profile/", views.RecruiterProfileView.as_view(), name="recruiter-profile"),
    path("company/", views.RecruiterCompanyView.as_view(), name="recruiter-company"),
    path("candidates/", candidate_views.RecruiterCandidateListView.as_view(), name="recruiter-candidates"),
    path("candidates/<uuid:public_id>/", candidate_views.RecruiterCandidateDetailView.as_view(),
         name="recruiter-candidate-detail"),
]
