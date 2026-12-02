from django.contrib import admin

from .models import Consent, Patient, PatientRecord


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("hospital_number", "first_name", "last_name", "current_ward", "status", "admission_date")
    list_filter = ("status", "current_ward", "is_archived")
    search_fields = ("hospital_number", "first_name", "last_name", "phone")
    readonly_fields = ("hospital_number", "created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("patient", "consent_version", "given", "recorded_by", "recorded_at", "withdrawn_at")
    list_filter = ("given", "consent_version")
    search_fields = ("patient__hospital_number", "patient__first_name", "patient__last_name")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PatientRecord)
class PatientRecordAdmin(admin.ModelAdmin):
    list_display = ("patient", "record_type", "title", "author", "created_at")
    list_filter = ("record_type", "is_archived")
    search_fields = ("patient__hospital_number", "title", "content")

    def has_delete_permission(self, request, obj=None):
        return False
