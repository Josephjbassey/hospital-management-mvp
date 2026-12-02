import datetime
from typing import Any

from .models import AuditLog


def get_client_ip(request) -> str | None:
    """Extract client IP address from request headers or REMOTE_ADDR."""
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def serialize_value(val: Any) -> Any:
    """Convert model field values into JSON-serializable primitives."""
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, (datetime.date, datetime.datetime)):
        return val.isoformat()
    if hasattr(val, "pk"):
        return str(val)
    return str(val)


def snapshot_fields(instance, field_names: list[str]) -> dict[str, Any]:
    """Capture a JSON-safe snapshot of selected fields on a model instance."""
    return {name: serialize_value(getattr(instance, name, None)) for name in field_names}


def compute_field_diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return {field: {'before': old, 'after': new}} for all changed fields."""
    diff = {}
    all_keys = set(before.keys()) | set(after.keys())
    for key in sorted(all_keys):
        old_val = before.get(key)
        new_val = after.get(key)
        if old_val != new_val:
            diff[key] = {"before": old_val, "after": new_val}
    return diff


def log_audit_event(
    *,
    actor,
    action: str,
    instance,
    changes: dict[str, Any] | None = None,
    ip_address: str | None = None,
    patient_id: int | None = None,
    note: str = "",
) -> AuditLog:
    """Create an append-only AuditLog record."""
    resolved_patient_id = patient_id
    if resolved_patient_id is None:
        if instance.__class__.__name__ == "Patient":
            resolved_patient_id = instance.pk
        elif hasattr(instance, "patient_id"):
            resolved_patient_id = instance.patient_id

    return AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        model_name=instance.__class__.__name__,
        object_id=str(instance.pk),
        patient_id=resolved_patient_id,
        changes=changes or {},
        ip_address=ip_address,
        note=note,
    )
