from django.urls import path

from . import views

urlpatterns = [
    path("interviews/<uuid:pk>/report/", views.CandidateReport.as_view(), name="report"),
    path("interviews/<uuid:pk>/report.pdf", views.CandidateReportPDF.as_view(), name="report-pdf"),
    path("candidates/me/dashboard/", views.CandidateDashboard.as_view(), name="candidate-dashboard"),
    path("recruiter/dashboard/", views.RecruiterDashboard.as_view(), name="recruiter-dashboard"),
    path("recruiter/interviews/", views.RecruiterInterviewList.as_view(), name="recruiter-interviews"),
    path("recruiter/interviews/<uuid:pk>/report/", views.RecruiterReport.as_view(), name="recruiter-report"),
    path("recruiter/interviews/<uuid:pk>/report.pdf", views.RecruiterReportPDF.as_view(), name="recruiter-report-pdf"),
    path("recruiter/answers/<uuid:pk>/override/", views.AnswerOverride.as_view(), name="answer-override"),
]
