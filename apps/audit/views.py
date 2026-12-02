from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.views.generic import ListView

from apps.patients.models import Patient
from apps.wards.mixins import AuditViewerRequiredMixin

from .models import AuditLog


class PatientAuditTrailView(AuditViewerRequiredMixin, ListView):
    """Read-only, paginated audit trail for a specific patient."""

    model = AuditLog
    template_name = "audit/patient_audit_trail.html"
    context_object_name = "audit_entries"
    paginate_by = 50

    def get_patient(self) -> Patient:
        if not hasattr(self, "_patient"):
            self._patient = get_object_or_404(
                Patient.objects.select_related("current_ward"),
                pk=self.kwargs["patient_id"],
            )
        return self._patient

    def get_queryset(self):
        patient = self.get_patient()
        return (
            AuditLog.objects.filter(patient_id=patient.pk)
            .select_related("actor")
            .order_by("-timestamp", "-id")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["patient"] = self.get_patient()
        return context


class FacilityAuditLogView(AuditViewerRequiredMixin, ListView):
    """Facility-wide read-only audit log for Matron and Admin."""

    model = AuditLog
    template_name = "audit/facility_audit_log.html"
    context_object_name = "audit_entries"
    paginate_by = 50

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role not in {
            request.user.Role.MATRON,
            request.user.Role.ADMIN,
        }:
            raise PermissionDenied("Facility-wide audit log is restricted to Matron and Admin.")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").order_by("-timestamp", "-id")
