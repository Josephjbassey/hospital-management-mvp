from django.contrib import admin

from apps.audit.models import AuditLog
from apps.audit.services import compute_field_diff, get_client_ip, log_audit_event, snapshot_fields

from .models import Consent, Patient, PatientRecord


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("hospital_number", "first_name", "last_name", "current_ward", "status", "admission_date")
    list_filter = ("status", "current_ward", "is_archived")
    search_fields = ("hospital_number", "first_name", "last_name", "phone")
    readonly_fields = ("hospital_number", "created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        before = (
            snapshot_fields(Patient.objects.get(pk=obj.pk), Patient.AUDIT_FIELDS)
            if change and obj.pk
            else {}
        )
        super().save_model(request, obj, form, change)
        after = snapshot_fields(obj, Patient.AUDIT_FIELDS)
        diff = (
            compute_field_diff(before, after)
            if change
            else {f: {"before": None, "after": val} for f, val in after.items()}
        )
        if diff or not change:
            log_audit_event(
                actor=request.user,
                action=AuditLog.Action.UPDATE if change else AuditLog.Action.CREATE,
                instance=obj,
                changes=diff,
                ip_address=get_client_ip(request),
                patient_id=obj.pk,
                note="Admin console edit" if change else "Admin console create",
            )

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("patient", "consent_version", "given", "recorded_by", "recorded_at", "withdrawn_at")
    list_filter = ("given", "consent_version")
    search_fields = ("patient__hospital_number", "patient__first_name", "patient__last_name")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        log_audit_event(
            actor=request.user,
            action=AuditLog.Action.UPDATE if change else AuditLog.Action.CREATE,
            instance=obj,
            changes={"given": {"before": None, "after": obj.given}},
            ip_address=get_client_ip(request),
            patient_id=obj.patient_id,
            note="Admin console consent update" if change else "Admin console consent create",
        )

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PatientRecord)
class PatientRecordAdmin(admin.ModelAdmin):
    list_display = ("patient", "record_type", "title", "author", "created_at")
    list_filter = ("record_type", "is_archived")
    search_fields = ("patient__hospital_number", "title", "content")

    def save_model(self, request, obj, form, change):
        before = (
            snapshot_fields(PatientRecord.objects.get(pk=obj.pk), PatientRecord.AUDIT_FIELDS)
            if change and obj.pk
            else {}
        )
        super().save_model(request, obj, form, change)
        after = snapshot_fields(obj, PatientRecord.AUDIT_FIELDS)
        diff = (
            compute_field_diff(before, after)
            if change
            else {f: {"before": None, "after": val} for f, val in after.items()}
        )
        if diff or not change:
            log_audit_event(
                actor=request.user,
                action=AuditLog.Action.UPDATE if change else AuditLog.Action.CREATE,
                instance=obj,
                changes=diff,
                ip_address=get_client_ip(request),
                patient_id=obj.patient_id,
                note="Admin console record edit" if change else "Admin console record create",
            )

    def has_delete_permission(self, request, obj=None):
        return False
