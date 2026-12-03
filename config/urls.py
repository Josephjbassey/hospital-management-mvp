from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path
from django.views.generic import RedirectView


def healthz(request):
    """Lightweight health check endpoint for Render."""
    return HttpResponse("ok", content_type="text/plain")


urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("patients/", include("apps.patients.urls")),
    path("requests/", include("apps.requests.urls")),
    path("escalations/", include("apps.escalations.urls")),
    path("audit/", include("apps.audit.urls")),
    path("", RedirectView.as_view(pattern_name="accounts:dashboard", permanent=False), name="home"),
]
