import os
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from .models import User


class StaffLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if getattr(settings, "SHOW_DEMO_CREDENTIALS", False):
            context["show_demo_credentials"] = True
            context["demo_users"] = User.objects.filter(is_active=True).order_by("role", "username")
            context["demo_default_password"] = os.environ.get("DEMO_USER_PASSWORD", "")
        return context


class StaffLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")


@login_required
def dashboard_redirect(request):
    """Route authenticated staff to their role-appropriate workspace."""
    user = request.user
    if user.is_clinical():
        return redirect("patients:ward_dashboard")
    if user.is_support():
        if user.role == user.Role.STORE_KEEPER:
            return redirect("requests:inbox")
        return redirect("requests:my_requests")
    if user.role == user.Role.ADMIN or user.is_superuser:
        from apps.requests.models import MaterialRequest, RequestStatus, SupportRequest

        open_statuses = [RequestStatus.OPEN, RequestStatus.ACKNOWLEDGED]
        context = {
            "admin_material_requests": MaterialRequest.objects.filter(routed_to_role=user.Role.ADMIN)
            .select_related("ward", "requester", "acted_by")[:20],
            "admin_support_requests": SupportRequest.objects.filter(routed_to_role=user.Role.ADMIN)
            .select_related("ward", "requester", "acted_by")[:20],
            "open_facility_tickets": (
                MaterialRequest.objects.filter(status__in=open_statuses).count()
                + SupportRequest.objects.filter(status__in=open_statuses).count()
            ),
        }
        return render(request, "accounts/admin_dashboard.html", context)
    return redirect("requests:my_requests")
