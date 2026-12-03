from datetime import timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.requests.models import Equipment, InventoryItem, RequestStatus, SupportRequest


@pytest.mark.django_db
def test_biomed_tech_blocked_from_clinical_and_handles_equipment_tickets(client):
    call_command("seed_demo")
    biomed = User.objects.get(username="biomed_samira")
    assert biomed.is_clinical() is False
    assert biomed.is_support() is True

    # Biomed tech cannot access clinical patient views
    client.force_login(biomed)
    assert client.get(reverse("patients:ward_dashboard")).status_code == 403

    # Biomed tech can view equipment registry & QR detail
    eq = Equipment.objects.get(asset_tag="BME-GMW-002")
    assert eq.is_calibration_overdue is True
    assert client.get(reverse("requests:equipment_detail", kwargs={"asset_tag": eq.asset_tag})).status_code == 200

    # Biomed tech sees routed equipment calibration ticket in Role Inbox and fulfils it
    inbox = client.get(reverse("requests:inbox"))
    assert "BME-GMW-002" in inbox.content.decode()
    ticket = SupportRequest.objects.filter(routed_to_role=User.Role.BIOMED_TECH).first()
    assert ticket is not None

    resp = client.post(
        reverse("requests:support_action", kwargs={"pk": ticket.pk}),
        {"action": "fulfil", "response_note": "Calibrated and passed"},
    )
    assert resp.status_code == 302
    ticket.refresh_from_db()
    assert ticket.status == RequestStatus.FULFILLED


@pytest.mark.django_db
def test_wristband_lookup_enforces_ward_assignment_and_low_stock_threshold(client):
    call_command("seed_demo")
    nurse_med = User.objects.get(username="nurse_joy")
    patient_med = Patient.objects.filter(current_ward__code="GMW-01").first()
    patient_surg = Patient.objects.filter(current_ward__code="SW-01").first()

    client.force_login(nurse_med)
    # Assigned ward patient -> redirects to patient detail
    resp = client.get(reverse("patients:wristband_lookup"), {"code": patient_med.hospital_number})
    assert resp.status_code == 302
    assert reverse("patients:detail", kwargs={"pk": patient_med.pk}) in resp.url

    # Unassigned ward patient -> 403 Forbidden
    resp_other = client.get(reverse("patients:wristband_lookup"), {"code": patient_surg.hospital_number})
    assert resp_other.status_code == 403

    # Low-stock threshold check
    low_item = InventoryItem.objects.get(sku="SUP-IVC-18G")
    ok_item = InventoryItem.objects.get(sku="LAB-RDT-001")
    assert low_item.is_low_stock is True
    assert ok_item.is_low_stock is False
