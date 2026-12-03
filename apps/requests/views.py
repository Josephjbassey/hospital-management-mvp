from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView

from .forms import MaterialRequestForm, SupportRequestForm
from .models import Equipment, InventoryItem, MaterialRequest, RequestStatus, SupportRequest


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

    def get_initial(self):
        initial = super().get_initial()
        asset_tag = self.request.GET.get("asset", "").strip()
        if asset_tag:
            eq = Equipment.objects.select_related("ward").filter(asset_tag=asset_tag).first()
            if eq:
                initial["equipment"] = eq
                initial["ward"] = eq.ward
                initial["category"] = SupportRequest.Category.EQUIPMENT_FAULT
                initial["routed_to_role"] = "BIOMED_TECH"
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form_title"] = "Submit Support / Equipment Request"
        return context

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.requester = self.request.user
        obj.save()
        if obj.equipment and obj.downtime_status == SupportRequest.DowntimeStatus.DOWN_CRITICAL:
            obj.equipment.status = Equipment.Status.UNDER_REPAIR
            obj.equipment.save(update_fields=["status"])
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
            .select_related("ward", "requester", "acted_by", "inventory_item")
        )
        context["support_requests"] = (
            SupportRequest.objects.filter(routed_to_role=role)
            .select_related("ward", "requester", "acted_by", "equipment")
        )
        context["low_stock_items"] = [
            item for item in InventoryItem.objects.all() if item.is_low_stock
        ]
        return context


class EquipmentRegistryView(LoginRequiredMixin, ListView):
    """Biomedical & laboratory equipment registry with calibration status (zero clinical data)."""

    model = Equipment
    template_name = "requests/equipment_list.html"
    context_object_name = "equipment_list"

    def get_queryset(self):
        qs = Equipment.objects.select_related("ward").order_by("ward__code", "asset_tag")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(asset_tag__icontains=q) | qs.filter(name__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_query"] = self.request.GET.get("q", "").strip()
        context["inventory_items"] = InventoryItem.objects.all()
        return context


class EquipmentDetailView(LoginRequiredMixin, DetailView):
    """Equipment detail, QR asset label, and maintenance ticket history."""

    model = Equipment
    template_name = "requests/equipment_detail.html"
    context_object_name = "equipment"
    slug_field = "asset_tag"
    slug_url_kwarg = "asset_tag"

    def get_queryset(self):
        return Equipment.objects.select_related("ward")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tickets"] = (
            self.object.tickets.select_related("requester", "acted_by")
            .order_by("-created_at")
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
