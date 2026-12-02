from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView

from .forms import MaterialRequestForm, SupportRequestForm
from .models import MaterialRequest, RequestStatus, SupportRequest


class MyRequestsView(LoginRequiredMixin, TemplateView):
    """List MaterialRequests and SupportRequests submitted by the current user."""

    template_name = "requests/my_requests.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["material_requests"] = (
            MaterialRequest.objects.filter(requester=self.request.user)
            .select_related("ward", "acted_by")
        )
        context["support_requests"] = (
            SupportRequest.objects.filter(requester=self.request.user)
            .select_related("ward", "acted_by")
        )
        return context


class MaterialRequestCreateView(LoginRequiredMixin, CreateView):
    model = MaterialRequest
    form_class = MaterialRequestForm
    template_name = "requests/request_form.html"
    success_url = reverse_lazy("requests:my_requests")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Submit Material Request"
        return context

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.requester = self.request.user
        obj.save()
        messages.success(self.request, f"Material request #{obj.pk} routed to {obj.get_routed_to_role_display()}.")
        return super().form_valid(form)


class SupportRequestCreateView(LoginRequiredMixin, CreateView):
    model = SupportRequest
    form_class = SupportRequestForm
    template_name = "requests/request_form.html"
    success_url = reverse_lazy("requests:my_requests")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Submit Support Request"
        return context

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.requester = self.request.user
        obj.save()
        messages.success(self.request, f"Support request #{obj.pk} routed to {obj.get_routed_to_role_display()}.")
        return super().form_valid(form)


class RoleInboxView(LoginRequiredMixin, TemplateView):
    """Inbox of operational requests routed to the current user's role."""

    template_name = "requests/role_inbox.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        role = self.request.user.role
        context["material_requests"] = (
            MaterialRequest.objects.filter(routed_to_role=role)
            .select_related("ward", "requester", "acted_by")
        )
        context["support_requests"] = (
            SupportRequest.objects.filter(routed_to_role=role)
            .select_related("ward", "requester", "acted_by")
        )
        return context


class BaseRequestActionView(LoginRequiredMixin, View):
    """Handle acknowledge / fulfil / reject transitions on routed requests."""

    model = None
    partial_template = None
    VALID_ACTIONS = {
        "acknowledge": RequestStatus.ACKNOWLEDGED,
        "fulfil": RequestStatus.FULFILLED,
        "reject": RequestStatus.REJECTED,
    }

    def post(self, request, pk):
        obj = get_object_or_404(self.model.objects.select_related("ward", "requester"), pk=pk)
        if request.user.role != obj.routed_to_role and request.user.role != request.user.Role.ADMIN:
            raise PermissionDenied("You are not authorized to act on requests routed to another role.")

        action = request.POST.get("action")
        if action not in self.VALID_ACTIONS:
            raise PermissionDenied("Invalid request action.")

        obj.status = self.VALID_ACTIONS[action]
        obj.acted_by = request.user
        obj.acted_at = timezone.now()
        note = request.POST.get("response_note", "").strip()
        if note:
            obj.response_note = note
        if obj.assigned_to is None:
            obj.assigned_to = request.user
        obj.save()

        if request.headers.get("HX-Request"):
            return render(request, self.partial_template, {"req": obj})
        messages.success(request, f"Request #{obj.pk} marked {obj.get_status_display()}.")
        return redirect("requests:inbox")


class MaterialRequestActionView(BaseRequestActionView):
    model = MaterialRequest
    partial_template = "requests/partials/material_row.html"


class SupportRequestActionView(BaseRequestActionView):
    model = SupportRequest
    partial_template = "requests/partials/support_row.html"
