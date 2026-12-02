from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.utils import timezone
from django.views import View
from django.http import HttpResponse

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.wards.mixins import WardAccessRequiredMixin
from apps.wards.models import Assignment, Ward


class DummyWardView(WardAccessRequiredMixin, View):
    def get(self, request, ward_id):
        return HttpResponse("ok")


@pytest.mark.django_db
def test_user_role_syncs_django_group():
    nurse = User.objects.create_user(
        username="nurse_one",
        password="StrongPassword123!",
        staff_id="STF-001",
        role=User.Role.NURSE,
    )
    assert nurse.groups.filter(name=User.Role.NURSE).exists()
    assert nurse.is_clinical() is True
    assert nurse.is_support() is False


@pytest.mark.django_db
def test_ward_access_requires_current_assignment():
    ward = Ward.objects.create(name="General Ward", code="GMW-01")
    nurse = User.objects.create_user(
        username="nurse_two",
        password="StrongPassword123!",
        staff_id="STF-002",
        role=User.Role.NURSE,
    )
    rf = RequestFactory()
    request = rf.get(f"/ward/{ward.pk}/")
    request.user = nurse

    # No assignment -> denied
    with pytest.raises(PermissionDenied):
        DummyWardView.as_view()(request, ward_id=ward.pk)

    # Current assignment -> allowed
    assignment = Assignment.objects.create(
        staff=nurse,
        ward=ward,
        start_date=timezone.localdate() - timedelta(days=1),
    )
    response = DummyWardView.as_view()(request, ward_id=ward.pk)
    assert response.status_code == 200

    # Ended assignment -> immediately denied
    assignment.end_date = timezone.localdate() - timedelta(days=1)
    assignment.save()
    with pytest.raises(PermissionDenied):
        DummyWardView.as_view()(request, ward_id=ward.pk)

    # Deactivated user -> immediately denied even with open assignment
    assignment.end_date = None
    assignment.save()
    nurse.is_active = False
    nurse.save()
    with pytest.raises(PermissionDenied):
        DummyWardView.as_view()(request, ward_id=ward.pk)


@pytest.mark.django_db
def test_audit_log_is_append_only_and_immutable():
    actor = User.objects.create_user(
        username="doc_one",
        password="StrongPassword123!",
        staff_id="STF-003",
        role=User.Role.DOCTOR,
    )
    entry = AuditLog.objects.create(
        actor=actor,
        action=AuditLog.Action.CREATE,
        model_name="Patient",
        object_id="1",
        changes={"status": {"before": None, "after": "ADMITTED"}},
    )
    with pytest.raises(PermissionError):
        entry.note = "tampered"
        entry.save()

    with pytest.raises(PermissionError):
        entry.delete()
