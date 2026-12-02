import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User
from apps.patients.models import Consent, Patient
from apps.wards.models import Ward


@pytest.mark.django_db
def test_seed_demo_is_idempotent_and_meets_prd_counts():
    call_command("seed_demo")
    call_command("seed_demo")

    assert Ward.objects.count() == 2
    assert Patient.objects.count() == 5
    # 100% of onboarded patients have affirmative consent
    for patient in Patient.objects.all():
        assert patient.consents.filter(given=True).exists()
    # Every role has at least one user
    for role_value, _ in User.Role.choices:
        assert User.objects.filter(role=role_value).exists()


@pytest.mark.django_db
def test_audit_trail_access_control(client):
    call_command("seed_demo")
    patient_med = Patient.objects.filter(current_ward__code="GMW-01").first()

    doctor = User.objects.get(username="dr_ada")
    nurse = User.objects.get(username="nurse_joy")
    matron = User.objects.get(username="matron_grace")
    porter = User.objects.get(username="porter_sam")
    admin_user = User.objects.get(username="admin_tunde")

    url = reverse("audit:patient_trail", kwargs={"patient_id": patient_med.pk})

    # Nurse & support staff are denied
    client.force_login(nurse)
    assert client.get(url).status_code == 403

    client.force_login(porter)
    assert client.get(url).status_code == 403

    # Assigned doctor, matron, and admin are allowed
    client.force_login(doctor)
    assert client.get(url).status_code == 200

    client.force_login(matron)
    assert client.get(url).status_code == 200

    client.force_login(admin_user)
    assert client.get(url).status_code == 200


def test_production_security_settings(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "prod-test-secret-key-at-least-32-chars")
    monkeypatch.setenv("ALLOWED_HOSTS", "hms.example.org")
    import importlib
    import config.settings.base as base_settings

    importlib.reload(base_settings)
    import config.settings.prod as prod_settings

    importlib.reload(prod_settings)
    assert prod_settings.DEBUG is False
    assert prod_settings.SECURE_SSL_REDIRECT is True
    assert prod_settings.SECURE_HSTS_SECONDS == 31536000
    assert prod_settings.SESSION_COOKIE_SECURE is True
    assert prod_settings.CSRF_COOKIE_SECURE is True
    assert prod_settings.X_FRAME_OPTIONS == "DENY"
