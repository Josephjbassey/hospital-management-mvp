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
        return render(request, "accounts/admin_dashboard.html")
    return redirect("requests:my_requests")
