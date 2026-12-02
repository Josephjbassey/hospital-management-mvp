from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Assignment, Ward


def get_current_ward_ids(user) -> set[int]:
    """Return IDs of wards to which the active clinical user is currently assigned."""
    if not user or not user.is_authenticated or not user.is_active:
        return set()
    if not user.is_clinical():
        return set()
    return set(
        Assignment.objects.current()
        .filter(staff=user)
        .values_list("ward_id", flat=True)
    )


def user_has_ward_access(user, ward_id: int) -> bool:
    """Return True if user is an active clinical user currently assigned to ward_id."""
    if ward_id is None:
        return False
    return ward_id in get_current_ward_ids(user)


class ClinicalRoleRequiredMixin(LoginRequiredMixin):
    """Deny non-clinical or inactive staff from accessing clinical endpoints."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_active or not request.user.is_clinical():
            raise PermissionDenied("Clinical ward role required.")
        return super().dispatch(request, *args, **kwargs)


class WardAccessRequiredMixin(ClinicalRoleRequiredMixin):
    """Enforce current ward assignment on clinical patient and ward views."""

    def get_target_ward_id(self) -> int | None:
        """Resolve the ward ID from kwargs, object, or patient relationship."""
        if "ward_id" in self.kwargs:
            return int(self.kwargs["ward_id"])
        if hasattr(self, "get_ward"):
            ward = self.get_ward()
            return ward.pk if ward else None
        if hasattr(self, "get_object"):
            obj = self.get_object()
            if isinstance(obj, Ward):
                return obj.pk
            if hasattr(obj, "current_ward_id"):
                return obj.current_ward_id
            if hasattr(obj, "patient") and hasattr(obj.patient, "current_ward_id"):
                return obj.patient.current_ward_id
            if hasattr(obj, "ward_id"):
                return obj.ward_id
        return None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_active or not request.user.is_clinical():
            raise PermissionDenied("Clinical ward role required.")
        ward_id = self.get_target_ward_id()
        if not user_has_ward_access(request.user, ward_id):
            raise PermissionDenied("You are not currently assigned to this ward.")
        return super(ClinicalRoleRequiredMixin, self).dispatch(request, *args, **kwargs)


class AuditViewerRequiredMixin(LoginRequiredMixin):
    """Restrict per-patient audit trail to Doctors (ward-assigned), Matron, and Admin."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_active or not request.user.can_view_audit():
            raise PermissionDenied("Audit trail access is restricted to Doctors, Matron, and Admin.")
        # Doctors remain ward-scoped on patient audit trails
        if request.user.role == request.user.Role.DOCTOR and hasattr(self, "get_patient"):
            patient = self.get_patient()
            if not user_has_ward_access(request.user, patient.current_ward_id):
                raise PermissionDenied("Doctors can only view audit trails for their assigned wards.")
        return super().dispatch(request, *args, **kwargs)
