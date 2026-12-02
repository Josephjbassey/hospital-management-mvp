from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy


class StaffLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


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
