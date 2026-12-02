from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.wards.models import Ward


class Patient(models.Model):
    """Core patient record. Never hard-deleted."""

    class Sex(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    class Status(models.TextChoices):
        ADMITTED = "ADMITTED", "Admitted"
        DISCHARGED = "DISCHARGED", "Discharged"
        TRANSFERRED = "TRANSFERRED", "Transferred"

    hospital_number = models.CharField(
        max_length=32, unique=True, editable=False, db_index=True
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    sex = models.CharField(max_length=1, choices=Sex.choices)
    phone = models.CharField(max_length=20)
    address = models.TextField()

    next_of_kin_name = models.CharField(max_length=150)
    next_of_kin_phone = models.CharField(max_length=20)

    blood_group = models.CharField(max_length=8, blank=True)
    genotype = models.CharField(max_length=8, blank=True)
    allergies = models.TextField(blank=True)
    medical_history = models.TextField(blank=True)
    presenting_complaint = models.TextField()

    current_ward = models.ForeignKey(
        Ward, on_delete=models.PROTECT, related_name="patients"
    )
    admission_date = models.DateTimeField(default=timezone.now)
    discharge_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ADMITTED, db_index=True
    )
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="onboarded_patients",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    AUDIT_FIELDS = [
        "first_name",
        "last_name",
        "date_of_birth",
        "sex",
        "phone",
        "address",
        "next_of_kin_name",
        "next_of_kin_phone",
        "blood_group",
        "genotype",
        "allergies",
        "medical_history",
        "presenting_complaint",
        "current_ward_id",
        "status",
        "discharge_date",
        "is_archived",
    ]

    class Meta:
        ordering = ["-admission_date", "last_name"]
        indexes = [
            models.Index(fields=["current_ward", "status"]),
        ]

    def save(self, *args, **kwargs):
        if not self.hospital_number:
            year = timezone.now().year
            prefix = f"HMS-{year}-"
            last = (
                Patient.objects.filter(hospital_number__startswith=prefix)
                .order_by("-id")
                .first()
            )
            next_seq = 1
            if last and last.hospital_number.startswith(prefix):
                try:
                    next_seq = int(last.hospital_number.split("-")[-1]) + 1
                except ValueError:
                    next_seq = (Patient.objects.count() or 0) + 1
            self.hospital_number = f"{prefix}{next_seq:04d}"
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Patient records cannot be hard-deleted; use archive instead.")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def latest_consent(self):
        return self.consents.order_by("-recorded_at", "-id").first()

    def __str__(self):
        return f"{self.full_name} ({self.hospital_number})"


class Consent(models.Model):
    """Informed consent record captured at onboarding and optionally withdrawn later."""

    DEFAULT_PURPOSE = (
        "Collection and clinical processing of personal and health information "
        "for hospital care, ward coordination, and facility medical record keeping."
    )
    CURRENT_VERSION = "v1.0"

    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="consents"
    )
    purpose = models.TextField(default=DEFAULT_PURPOSE)
    consent_version = models.CharField(max_length=32, default=CURRENT_VERSION)
    given = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="recorded_consents",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="withdrawn_consents",
    )
    withdrawal_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-recorded_at", "-id"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Consent records cannot be hard-deleted.")

    @property
    def is_active(self) -> bool:
        return self.given and self.withdrawn_at is None

    def __str__(self):
        state = "Withdrawn" if self.withdrawn_at else ("Given" if self.given else "Not Given")
        return f"Consent({self.patient.hospital_number}, {self.consent_version}, {state})"


class PatientRecord(models.Model):
    """Clinical record entry (vitals, note, medication, diagnosis). Never hard-deleted."""

    class RecordType(models.TextChoices):
        VITALS = "VITALS", "Vitals"
        NOTE = "NOTE", "Clinical Note"
        MEDICATION = "MEDICATION", "Medication"
        DIAGNOSIS = "DIAGNOSIS", "Diagnosis"

    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="records"
    )
    record_type = models.CharField(
        max_length=16, choices=RecordType.choices, default=RecordType.NOTE, db_index=True
    )
    title = models.CharField(max_length=160)
    content = models.TextField(blank=True)

    vitals_bp = models.CharField("Blood Pressure", max_length=32, blank=True)
    vitals_temp = models.CharField("Temperature (°C)", max_length=16, blank=True)
    vitals_pulse = models.PositiveIntegerField("Pulse (bpm)", null=True, blank=True)
    vitals_spo2 = models.PositiveIntegerField("SpO2 (%)", null=True, blank=True)

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="authored_records",
    )
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    AUDIT_FIELDS = [
        "record_type",
        "title",
        "content",
        "vitals_bp",
        "vitals_temp",
        "vitals_pulse",
        "vitals_spo2",
        "is_archived",
    ]

    class Meta:
        ordering = ["-created_at", "-id"]

    def delete(self, *args, **kwargs):
        raise PermissionError("Patient records cannot be hard-deleted; use archive instead.")

    def __str__(self):
        return f"{self.get_record_type_display()}: {self.title} ({self.patient.hospital_number})"
