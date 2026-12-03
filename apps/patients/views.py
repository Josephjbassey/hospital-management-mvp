from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, FormView, TemplateView, UpdateView

from apps.audit.models import AuditLog
from apps.audit.services import (
    compute_field_diff,
    get_client_ip,
    log_audit_event,
    snapshot_fields,
)
from apps.wards.mixins import (
    ClinicalRoleRequiredMixin,
    WardAccessRequiredMixin,
    get_current_ward_ids,
    user_has_ward_access,
)
from apps.wards.models import Ward

from .forms import (
    ConsentWithdrawalForm,
    PatientOnboardingForm,
    PatientRecordForm,
    PatientTransferForm,
    PatientUpdateForm,
)
from .models import Consent, Patient, PatientRecord


class WardDashboardView(ClinicalRoleRequiredMixin, TemplateView):
    """Ward-scoped dashboard showing current patients, open escalations, and requests."""

    template_name = "patients/ward_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ward_ids = get_current_ward_ids(self.request.user)
        wards = Ward.objects.filter(pk__in=ward_ids)
        patients = (
            Patient.objects.filter(current_ward_id__in=ward_ids, is_archived=False)
            .select_related("current_ward", "created_by")
            .order_by("-admission_date")
        )
        query = self.request.GET.get("q", "").strip()
        if query:
            patients = patients.filter(
                Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(hospital_number__icontains=query)
            )
        status_filter = self.request.GET.get("status", "").strip()
        if status_filter in dict(Patient.Status.choices):
            patients = patients.filter(status=status_filter)

        context["wards"] = wards
        context["patients"] = patients
        context["search_query"] = query
        context["status_filter"] = status_filter
        context["status_choices"] = Patient.Status.choices

        # Phase 3 widgets: populated safely when those models exist
        try:
            from apps.escalations.models import Escalation
            from apps.requests.models import MaterialRequest, RequestStatus, SupportRequest

            context["open_escalations"] = (
                Escalation.objects.filter(
                    ward_id__in=ward_ids,
                    status__in=[Escalation.Status.OPEN, Escalation.Status.ACCEPTED],
                )
                .select_related("ward", "raised_by", "patient", "target_user")
                .order_by("-created_at")[:10]
            )
            context["open_material_requests"] = (
                MaterialRequest.objects.filter(
                    ward_id__in=ward_ids,
                    status__in=[RequestStatus.OPEN, RequestStatus.ACKNOWLEDGED],
                )
                .select_related("ward", "requester")
                .order_by("-created_at")[:10]
            )
            context["open_support_requests"] = (
                SupportRequest.objects.filter(
                    ward_id__in=ward_ids,
                    status__in=[RequestStatus.OPEN, RequestStatus.ACKNOWLEDGED],
                )
                .select_related("ward", "requester")
                .order_by("-created_at")[:10]
            )
        except ImportError:
            context["open_escalations"] = []
            context["open_material_requests"] = []
            context["open_support_requests"] = []
        return context


class PatientOnboardView(ClinicalRoleRequiredMixin, FormView):
    """Multi-section patient admission workflow with mandatory consent capture."""

    template_name = "patients/onboard.html"
    form_class = PatientOnboardingForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        ward = form.cleaned_data["current_ward"]
        if not user_has_ward_access(self.request.user, ward.pk):
            raise PermissionDenied("You are not currently assigned to the selected ward.")

        ip_addr = get_client_ip(self.request)
        with transaction.atomic():
            patient = form.save(commit=False)
            patient.created_by = self.request.user
            patient.save()

            consent = Consent.objects.create(
                patient=patient,
                purpose=form.cleaned_data["consent_purpose"],
                consent_version=form.cleaned_data["consent_version"],
                given=True,
                recorded_by=self.request.user,
            )

            log_audit_event(
                actor=self.request.user,
                action=AuditLog.Action.CREATE,
                instance=patient,
                changes={
                    f: {"before": None, "after": val}
                    for f, val in snapshot_fields(patient, Patient.AUDIT_FIELDS).items()
                },
                ip_address=ip_addr,
                patient_id=patient.pk,
                note="Patient onboarded",
            )
            log_audit_event(
                actor=self.request.user,
                action=AuditLog.Action.CREATE,
                instance=consent,
                changes={
                    "given": {"before": None, "after": True},
                    "consent_version": {"before": None, "after": consent.consent_version},
                },
                ip_address=ip_addr,
                patient_id=patient.pk,
                note="Informed consent captured at onboarding",
            )

            has_vitals = any(
                form.cleaned_data.get(field)
                for field in ("vitals_bp", "vitals_temp", "vitals_pulse", "vitals_spo2")
            )
            if has_vitals:
                record = PatientRecord.objects.create(
                    patient=patient,
                    record_type=PatientRecord.RecordType.VITALS,
                    title="Admission Baseline Vitals",
                    content="Captured during patient onboarding.",
                    vitals_bp=form.cleaned_data.get("vitals_bp", ""),
                    vitals_temp=form.cleaned_data.get("vitals_temp", ""),
                    vitals_pulse=form.cleaned_data.get("vitals_pulse"),
                    vitals_spo2=form.cleaned_data.get("vitals_spo2"),
                    author=self.request.user,
                )
                log_audit_event(
                    actor=self.request.user,
                    action=AuditLog.Action.CREATE,
                    instance=record,
                    changes={
                        f: {"before": None, "after": val}
                        for f, val in snapshot_fields(record, PatientRecord.AUDIT_FIELDS).items()
                    },
                    ip_address=ip_addr,
                    patient_id=patient.pk,
                    note="Initial admission vitals",
                )

        messages.success(
            self.request,
            f"Patient {patient.full_name} ({patient.hospital_number}) onboarded to {ward.name}.",
        )
        return redirect("patients:detail", pk=patient.pk)


class PatientDetailView(WardAccessRequiredMixin, DetailView):
    """Patient clinical profile, consent status, and records timeline."""

    model = Patient
    template_name = "patients/detail.html"
    context_object_name = "patient"

    def get_queryset(self):
        return Patient.objects.select_related("current_ward", "created_by")

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        log_audit_event(
            actor=request.user,
            action=AuditLog.Action.VIEW,
            instance=self.object,
            ip_address=get_client_ip(request),
            patient_id=self.object.pk,
            note="Viewed patient clinical file",
        )
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["records"] = (
            self.object.records.filter(is_archived=False)
            .select_related("author")
            .order_by("-created_at")
        )
        context["latest_consent"] = self.object.latest_consent
        context["withdrawal_form"] = ConsentWithdrawalForm()
        context["can_view_audit"] = self.request.user.can_view_audit()
        return context


class PatientUpdateView(WardAccessRequiredMixin, UpdateView):
    """Update patient profile/status with field-level before/after audit diff."""

    model = Patient
    form_class = PatientUpdateForm
    template_name = "patients/patient_edit.html"

    def get_queryset(self):
        return Patient.objects.select_related("current_ward")

    def form_valid(self, form):
        before = snapshot_fields(self.get_object(), Patient.AUDIT_FIELDS)
        with transaction.atomic():
            patient = form.save(commit=False)
            if patient.status == Patient.Status.DISCHARGED and not patient.discharge_date:
                patient.discharge_date = timezone.now()
            patient.save()
            after = snapshot_fields(patient, Patient.AUDIT_FIELDS)
            diff = compute_field_diff(before, after)
            if diff:
                log_audit_event(
                    actor=self.request.user,
                    action=AuditLog.Action.UPDATE,
                    instance=patient,
                    changes=diff,
                    ip_address=get_client_ip(self.request),
                    patient_id=patient.pk,
                    note="Updated patient profile",
                )
        messages.success(self.request, "Patient profile updated.")
        return redirect("patients:detail", pk=patient.pk)


class PatientRecordCreateView(WardAccessRequiredMixin, CreateView):
    """Add a clinical record to a ward-assigned patient."""

    model = PatientRecord
    form_class = PatientRecordForm
    template_name = "patients/record_form.html"

    def get_patient(self) -> Patient:
        return get_object_or_404(
            Patient.objects.select_related("current_ward"), pk=self.kwargs["patient_id"]
        )

    def get_ward(self):
        return self.get_patient().current_ward

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["patient"] = self.get_patient()
        return context

    def form_valid(self, form):
        patient = self.get_patient()
        with transaction.atomic():
            record = form.save(commit=False)
            record.patient = patient
            record.author = self.request.user
            record.save()
            log_audit_event(
                actor=self.request.user,
                action=AuditLog.Action.CREATE,
                instance=record,
                changes={
                    f: {"before": None, "after": val}
                    for f, val in snapshot_fields(record, PatientRecord.AUDIT_FIELDS).items()
                },
                ip_address=get_client_ip(self.request),
                patient_id=patient.pk,
                note=f"Added {record.get_record_type_display()}",
            )
        messages.success(self.request, "Clinical record added.")
        return redirect("patients:detail", pk=patient.pk)


class PatientRecordUpdateView(WardAccessRequiredMixin, UpdateView):
    """Edit an existing clinical record with field-level before/after audit diff."""

    model = PatientRecord
    form_class = PatientRecordForm
    template_name = "patients/record_form.html"

    def get_queryset(self):
        return PatientRecord.objects.select_related("patient", "patient__current_ward", "author")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["patient"] = self.object.patient
        return context

    def form_valid(self, form):
        before = snapshot_fields(self.get_object(), PatientRecord.AUDIT_FIELDS)
        with transaction.atomic():
            record = form.save()
            after = snapshot_fields(record, PatientRecord.AUDIT_FIELDS)
            diff = compute_field_diff(before, after)
            if diff:
                log_audit_event(
                    actor=self.request.user,
                    action=AuditLog.Action.UPDATE,
                    instance=record,
                    changes=diff,
                    ip_address=get_client_ip(self.request),
                    patient_id=record.patient_id,
                    note="Updated clinical record",
                )
        messages.success(self.request, "Clinical record updated.")
        return redirect("patients:detail", pk=record.patient_id)


class ConsentWithdrawView(WardAccessRequiredMixin, View):
    """Record withdrawal of consent without deleting historical care records."""

    def get_patient(self) -> Patient:
        return get_object_or_404(
            Patient.objects.select_related("current_ward"), pk=self.kwargs["patient_id"]
        )

    def get_ward(self):
        return self.get_patient().current_ward

    def post(self, request, patient_id):
        patient = self.get_patient()
        consent = patient.latest_consent
        if consent and consent.withdrawn_at is None:
            form = ConsentWithdrawalForm(request.POST)
            reason = form.cleaned_data.get("withdrawal_reason", "") if form.is_valid() else ""
            with transaction.atomic():
                consent.withdrawn_at = timezone.now()
                consent.withdrawn_by = request.user
                consent.withdrawal_reason = reason
                consent.save(update_fields=["withdrawn_at", "withdrawn_by", "withdrawal_reason"])
                log_audit_event(
                    actor=request.user,
                    action=AuditLog.Action.UPDATE,
                    instance=consent,
                    changes={
                        "withdrawn_at": {"before": None, "after": consent.withdrawn_at.isoformat()},
                        "withdrawal_reason": {"before": "", "after": reason},
                    },
                    ip_address=get_client_ip(request),
                    patient_id=patient.pk,
                    note="Recorded consent withdrawal",
                )
            messages.warning(
                request,
                "Consent withdrawal recorded. Historical care records are preserved per retention policy.",
            )
        return redirect(reverse("patients:detail", kwargs={"pk": patient.pk}))


class PatientTransferView(WardAccessRequiredMixin, FormView):
    """Transfer a patient to another ward and record the field diff in AuditLog."""

    template_name = "patients/transfer.html"
    form_class = PatientTransferForm

    def get_patient(self) -> Patient:
        return get_object_or_404(
            Patient.objects.select_related("current_ward"), pk=self.kwargs["patient_id"]
        )

    def get_ward(self):
        return self.get_patient().current_ward

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["current_ward"] = self.get_patient().current_ward
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["patient"] = self.get_patient()
        return context

    def form_valid(self, form):
        patient = self.get_patient()
        target_ward = form.cleaned_data["target_ward"]
        note = form.cleaned_data.get("transfer_note", "").strip()
        before = snapshot_fields(patient, Patient.AUDIT_FIELDS)
        with transaction.atomic():
            patient.current_ward = target_ward
            patient.status = Patient.Status.TRANSFERRED
            patient.save(update_fields=["current_ward", "status", "updated_at"])
            after = snapshot_fields(patient, Patient.AUDIT_FIELDS)
            diff = compute_field_diff(before, after)
            log_audit_event(
                actor=self.request.user,
                action=AuditLog.Action.UPDATE,
                instance=patient,
                changes=diff,
                ip_address=get_client_ip(self.request),
                patient_id=patient.pk,
                note=f"Transferred to {target_ward.code}" + (f": {note}" if note else ""),
            )
        messages.success(
            self.request,
            f"Patient {patient.full_name} transferred to {target_ward.name}.",
        )
        return redirect("patients:ward_dashboard")


class PatientWristbandLookupView(ClinicalRoleRequiredMixin, View):
    """Lookup patient by scanned wristband hospital_number (ward-checked)."""

    def get(self, request):
        code = request.GET.get("code", "").strip().upper()
        if not code:
            messages.error(request, "Enter or scan a patient wristband hospital number (e.g. HMS-2026-0001).")
            return redirect("patients:ward_dashboard")
        patient = get_object_or_404(Patient.objects.select_related("current_ward"), hospital_number=code)
        if not user_has_ward_access(request.user, patient.current_ward_id):
            raise PermissionDenied("You are not currently assigned to this patient's ward.")
        return redirect("patients:detail", pk=patient.pk)
