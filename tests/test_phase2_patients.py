from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.patients.models import Consent, Patient, PatientRecord
from apps.wards.models import Assignment, Ward


def _create_ward_and_staff():
    ward_a = Ward.objects.create(name="Medical Ward A", code="MWA-01")
    ward_b = Ward.objects.create(name="Surgical Ward B", code="SWB-01")
    nurse_a = User.objects.create_user(
        username="nurse_a", password="StrongPassword123!", staff_id="N-01", role=User.Role.NURSE
    )
    Assignment.objects.create(staff=nurse_a, ward=ward_a, start_date=timezone.localdate() - timedelta(days=1))
    porter = User.objects.create_user(
        username="porter_1", password="StrongPassword123!", staff_id="S-01", role=User.Role.SUPPORT_STAFF
    )
    return ward_a, ward_b, nurse_a, porter


@pytest.mark.django_db
def test_onboarding_requires_affirmative_consent(client):
    ward_a, _, nurse_a, _ = _create_ward_and_staff()
    client.force_login(nurse_a)

    payload = {
        "first_name": "Amina",
        "last_name": "Bello",
        "date_of_birth": "1992-05-14",
        "sex": "F",
        "phone": "08012345678",
        "address": "12 Broad St",
        "next_of_kin_name": "Musa Bello",
        "next_of_kin_phone": "08087654321",
        "presenting_complaint": "Fever and headache",
        "current_ward": ward_a.pk,
        "consent_purpose": Consent.DEFAULT_PURPOSE,
        "consent_version": Consent.CURRENT_VERSION,
        # consent_given omitted
    }
    resp = client.post(reverse("patients:onboard"), payload)
    assert resp.status_code == 200
    assert Patient.objects.count() == 0

    payload["consent_given"] = "on"
    payload["vitals_bp"] = "120/80"
    resp = client.post(reverse("patients:onboard"), payload)
    assert resp.status_code == 302
    assert Patient.objects.count() == 1
    patient = Patient.objects.first()
    assert patient.hospital_number.startswith("HMS-")
    assert patient.consents.filter(given=True).exists()
    assert patient.records.filter(record_type=PatientRecord.RecordType.VITALS).exists()
    assert AuditLog.objects.filter(action=AuditLog.Action.CREATE, model_name="Patient", object_id=str(patient.pk)).exists()


@pytest.mark.django_db
def test_cross_ward_and_support_staff_blocked(client):
    ward_a, ward_b, nurse_a, porter = _create_ward_and_staff()
    patient_b = Patient.objects.create(
        first_name="Chidi",
        last_name="Okafor",
        date_of_birth=date(1985, 3, 20),
        sex="M",
        phone="08011112222",
        address="5 Marina",
        next_of_kin_name="Ngozi Okafor",
        next_of_kin_phone="08033334444",
        presenting_complaint="Post-op check",
        current_ward=ward_b,
    )

    # Nurse A cannot view Patient in Ward B
    client.force_login(nurse_a)
    resp = client.get(reverse("patients:detail", kwargs={"pk": patient_b.pk}))
    assert resp.status_code == 403

    # Support staff cannot view Ward Dashboard or Patient Detail
    client.force_login(porter)
    assert client.get(reverse("patients:ward_dashboard")).status_code == 403
    assert client.get(reverse("patients:detail", kwargs={"pk": patient_b.pk})).status_code == 403


@pytest.mark.django_db
def test_record_edit_and_view_create_audit_logs_and_no_hard_delete(client):
    ward_a, _, nurse_a, _ = _create_ward_and_staff()
    patient_a = Patient.objects.create(
        first_name="Kemi",
        last_name="Ade",
        date_of_birth=date(1990, 1, 10),
        sex="F",
        phone="08055556666",
        address="8 Allen Ave",
        next_of_kin_name="Tunde Ade",
        next_of_kin_phone="08077778888",
        presenting_complaint="Dizziness",
        current_ward=ward_a,
    )
    record = PatientRecord.objects.create(
        patient=patient_a,
        record_type=PatientRecord.RecordType.NOTE,
        title="Initial Assessment",
        content="Alert and oriented",
        author=nurse_a,
    )

    client.force_login(nurse_a)
    # Viewing patient logs VIEW
    resp = client.get(reverse("patients:detail", kwargs={"pk": patient_a.pk}))
    assert resp.status_code == 200
    assert AuditLog.objects.filter(action=AuditLog.Action.VIEW, patient_id=patient_a.pk).exists()

    # Updating record logs UPDATE with before/after diff
    resp = client.post(
        reverse("patients:record_edit", kwargs={"pk": record.pk}),
        {
            "record_type": PatientRecord.RecordType.NOTE,
            "title": "Initial Assessment",
            "content": "Alert, hydrated, BP stable",
        },
    )
    assert resp.status_code == 302
    update_log = AuditLog.objects.filter(
        action=AuditLog.Action.UPDATE, model_name="PatientRecord", object_id=str(record.pk)
    ).first()
    assert update_log is not None
    assert update_log.changes["content"]["before"] == "Alert and oriented"
    assert update_log.changes["content"]["after"] == "Alert, hydrated, BP stable"

    # Hard delete blocked
    with pytest.raises(PermissionError):
        patient_a.delete()
    with pytest.raises(PermissionError):
        record.delete()


@pytest.mark.django_db
def test_ward_dashboard_search_and_patient_transfer_revokes_old_ward_access(client):
    ward_a, ward_b, nurse_a, _ = _create_ward_and_staff()
    patient_a = Patient.objects.create(
        first_name="Sadiq",
        last_name="Bello",
        date_of_birth=date(1988, 6, 15),
        sex="M",
        phone="08012340000",
        address="10 Ring Rd",
        next_of_kin_name="Hauwa Bello",
        next_of_kin_phone="08012341111",
        presenting_complaint="Chest pain",
        current_ward=ward_a,
    )
    client.force_login(nurse_a)

    # Search finds Sadiq
    resp = client.get(reverse("patients:ward_dashboard"), {"q": "Sadiq"})
    assert resp.status_code == 200
    assert "Sadiq Bello" in resp.content.decode()

    # Search for non-matching term hides Sadiq
    resp = client.get(reverse("patients:ward_dashboard"), {"q": "Nonexistent"})
    assert "Sadiq Bello" not in resp.content.decode()

    # Transfer Sadiq from Ward A to Ward B
    resp = client.post(
        reverse("patients:transfer", kwargs={"patient_id": patient_a.pk}),
        {"target_ward": ward_b.pk, "transfer_note": "Needs surgical consult"},
    )
    assert resp.status_code == 302
    patient_a.refresh_from_db()
    assert patient_a.current_ward == ward_b
    assert patient_a.status == Patient.Status.TRANSFERRED

    # Nurse A (assigned only to Ward A) immediately loses access to transferred patient
    assert client.get(reverse("patients:detail", kwargs={"pk": patient_a.pk})).status_code == 403
    assert AuditLog.objects.filter(
        action=AuditLog.Action.UPDATE,
        model_name="Patient",
        object_id=str(patient_a.pk),
        note__icontains="Transferred to SWB-01",
    ).exists()


@pytest.mark.django_db
def test_consent_withdrawal_preserves_clinical_records_and_logs_audit(client):
    ward_a, _, nurse_a, _ = _create_ward_and_staff()
    patient_a = Patient.objects.create(
        first_name="Ngozi",
        last_name="Eze",
        date_of_birth=date(1994, 4, 12),
        sex="F",
        phone="08012349999",
        address="22 Broad St",
        next_of_kin_name="Chinedu Eze",
        next_of_kin_phone="08012348888",
        presenting_complaint="Migraine",
        current_ward=ward_a,
    )
    consent = Consent.objects.create(
        patient=patient_a,
        purpose=Consent.DEFAULT_PURPOSE,
        consent_version=Consent.CURRENT_VERSION,
        given=True,
        recorded_by=nurse_a,
    )
    record = PatientRecord.objects.create(
        patient=patient_a,
        record_type=PatientRecord.RecordType.NOTE,
        title="Admission Note",
        content="Neurological exam normal.",
        author=nurse_a,
    )

    client.force_login(nurse_a)
    resp = client.post(
        reverse("patients:consent_withdraw", kwargs={"patient_id": patient_a.pk}),
        {"withdrawal_reason": "Patient requested withdrawal after discharge"},
    )
    assert resp.status_code == 302
    consent.refresh_from_db()
    assert consent.withdrawn_at is not None
    assert consent.withdrawn_by == nurse_a
    # Historical clinical records must not be deleted on consent withdrawal
    assert PatientRecord.objects.filter(pk=record.pk).exists()
    assert AuditLog.objects.filter(
        action=AuditLog.Action.UPDATE,
        model_name="Consent",
        object_id=str(consent.pk),
        patient_id=patient_a.pk,
    ).exists()
