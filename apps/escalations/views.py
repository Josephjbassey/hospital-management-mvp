from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView

from apps.requests.models import MaterialRequest, RequestStatus, SupportRequest
from apps.wards.mixins import (
    ClinicalRoleRequiredMixin,
    get_current_ward_ids,
    user_has_ward_access,
)

from .forms import EscalationCreateForm
from .models import Escalation


class EscalationInboxView(ClinicalRoleRequiredMixin, TemplateView):
    """View escalations raised by or routed to the clinical user."""

    template_name = "escalations/inbox.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        ward_ids = get_current_ward_ids(user)

        if user.role == user.Role.MATRON:
            incoming_qs = Escalation.objects.filter(
                Q(target_role=user.role) | Q(target_user=user)
            )
        else:
            incoming_qs = Escalation.objects.filter(ward_id__in=ward_ids).filter(
                Q(target_role=user.role) | Q(target_user=user)
            )

        incoming = list(
            incoming_qs.select_related("ward", "raised_by", "patient", "target_user", "acted_by")
        )
        for esc in incoming:
            esc.viewer_can_open_patient = bool(
                esc.patient_id and user_has_ward_access(user, esc.patient.current_ward_id)
            )

        outgoing = list(
            Escalation.objects.filter(raised_by=user).select_related(
                "ward", "patient", "target_user", "acted_by"
            )
        )
        for esc in outgoing:
            esc.viewer_can_open_patient = bool(
                esc.patient_id and user_has_ward_access(user, esc.patient.current_ward_id)
            )

        context["incoming_escalations"] = incoming
        context["outgoing_escalations"] = outgoing
        return context


class EscalationCreateView(ClinicalRoleRequiredMixin, CreateView):
    """Allow nurses to raise a peer or superior escalation."""

    model = Escalation
    form_class = EscalationCreateForm
    template_name = "escalations/create.html"
    success_url = reverse_lazy("escalations:inbox")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_nursing():
            raise PermissionDenied("Only nursing staff can raise escalations.")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        ward = form.cleaned_data["ward"]
        if not user_has_ward_access(self.request.user, ward.pk):
            raise PermissionDenied("You are not currently assigned to this ward.")
        patient = form.cleaned_data.get("patient")
        if patient and patient.current_ward_id != ward.pk:
            raise PermissionDenied("Selected patient is not in the selected ward.")

        esc = form.save(commit=False)
        esc.raised_by = self.request.user
        esc.save()
        messages.success(
            self.request,
            f"Escalation #{esc.pk} sent to {esc.get_target_role_display()}.",
        )
        return redirect(self.success_url)


class EscalationActionView(ClinicalRoleRequiredMixin, View):
    """Accept, resolve, or decline an escalation with an optional response note."""

    VALID_ACTIONS = {
        "accept": Escalation.Status.ACCEPTED,
        "resolve": Escalation.Status.RESOLVED,
        "decline": Escalation.Status.DECLINED,
    }

    def post(self, request, pk):
        esc = get_object_or_404(
            Escalation.objects.select_related("ward", "raised_by", "patient", "target_user"),
            pk=pk,
        )
        user = request.user
        is_target = esc.target_user_id == user.pk or esc.target_role == user.role
        has_ward = user.role == user.Role.MATRON or user_has_ward_access(user, esc.ward_id)
        if not (is_target and has_ward):
            raise PermissionDenied("You are not authorized to act on this escalation.")

        action = request.POST.get("action")
        if action not in self.VALID_ACTIONS:
            raise PermissionDenied("Invalid escalation action.")

        esc.status = self.VALID_ACTIONS[action]
        esc.acted_by = user
        esc.acted_at = timezone.now()
        note = request.POST.get("response_note", "").strip()
        if note:
            esc.response_note = note
        esc.save()

        esc.viewer_can_open_patient = bool(
            esc.patient_id and user_has_ward_access(user, esc.patient.current_ward_id)
        )
        if request.headers.get("HX-Request"):
            return render(request, "escalations/partials/escalation_row.html", {"esc": esc})
        messages.success(request, f"Escalation #{esc.pk} marked {esc.get_status_display()}.")
        return redirect("escalations:inbox")


class NotificationBadgeView(LoginRequiredMixin, View):
    """HTMX-polled badge showing open inbox items for the current user."""

    def get(self, request):
        user = request.user
        open_mat = MaterialRequest.objects.filter(
            routed_to_role=user.role, status=RequestStatus.OPEN
        ).count()
        open_sup = SupportRequest.objects.filter(
            routed_to_role=user.role, status=RequestStatus.OPEN
        ).count()
        open_esc = 0
        if user.is_clinical():
            ward_ids = get_current_ward_ids(user)
            qs = Escalation.objects.filter(status=Escalation.Status.OPEN)
            if user.role != user.Role.MATRON:
                qs = qs.filter(ward_id__in=ward_ids)
            open_esc = qs.filter(Q(target_role=user.role) | Q(target_user=user)).count()

        total = open_mat + open_sup + open_esc
        return render(
            request,
            "components/notification_badge.html",
            {"total_notifications": total, "open_esc": open_esc, "open_req": open_mat + open_sup},
        )
