from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.common.privacy import DeleteMyAccount, ExportMyData
from apps.common.views import health
from apps.notifications.views import WSTicket

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/v1/health/", health, name="health"),
    path("api/v1/auth/me/export/", ExportMyData.as_view(), name="account-export"),
    path("api/v1/auth/me/delete/", DeleteMyAccount.as_view(), name="account-delete"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/candidates/", include("apps.candidates.urls")),
    path("api/v1/recruiter/", include("apps.companies.urls")),
    path("api/v1/job-roles/", include("apps.job_roles.urls")),
    path("api/v1/jobs/", include("apps.jobs.urls")),
    path("api/v1/applications/", include("apps.applications.urls")),
    path("api/v1/interviews/", include("apps.interviews.urls")),
    path("api/v1/", include("apps.evaluations.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/ws/ticket/", WSTicket.as_view(), name="ws-ticket"),
    path("api/v1/sessions/", include("apps.communications.urls")),
    path("api/v1/billing/", include("apps.subscriptions.urls")),
    path("api/v1/admin/", include("apps.adminapi.urls")),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
