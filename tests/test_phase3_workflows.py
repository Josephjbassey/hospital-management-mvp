from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.escalations.models import Escalation
from apps.requests.models import MaterialRequest, RequestStatus, SupportRequest, Urgency
from apps.wards.models import Assignment, Ward


@pytest.mark.django_db
def test_material_and_support_request_routing_and_actions(client):
    ward = Ward.objects.create(name="General Ward", code="GMW-01")
    porter = User.objects.create_user(
        username="porter", password="StrongPassword123!", staff_id="S-10", role=User.Role.SUPPORT_STAFF
    )
    store_keeper = User.objects.create_user(
        username="store", password="StrongPassword123!", staff_id="SK-10", role=User.Role.STORE_KEEPER
    )
    matron = User.objects.create_user(
        username="matron", password="StrongPassword123!", staff_id="M-10", role=User.Role.MATRON
    )

    # Porter submits material request -> Store Keeper
    client.force_login(porter)
    resp = client.post(
        reverse("requests:material_create"),
        {
            "ward": ward.pk,
            "items": "Sterile Gauze",
            "quantity": "5 packs",
            "urgency": Urgency.URGENT,
            "routed_to_role": User.Role.STORE_KEEPER,
        },
    )
    assert resp.status_code == 302
    mat_req = MaterialRequest.objects.get()

    # Porter cannot fulfil their own request routed to STORE_KEEPER
    resp = client.post(
        reverse("requests:material_action", kwargs={"pk": mat_req.pk}),
        {"action": "fulfil"},
    )
    assert resp.status_code == 403

    # Store keeper sees it in inbox and fulfils it
    client.force_login(store_keeper)
    inbox_resp = client.get(reverse("requests:inbox"))
    assert "Sterile Gauze" in inbox_resp.content.decode()

    act_resp = client.post(
        reverse("requests:material_action", kwargs={"pk": mat_req.pk}),
        {"action": "fulfil", "response_note": "Dispatched to GMW-01"},
        HTTP_HX_REQUEST="true",
    )
    assert act_resp.status_code == 200
    mat_req.refresh_from_db()
    assert mat_req.status == RequestStatus.FULFILLED
    assert mat_req.acted_by == store_keeper

    # Porter submits support request -> Matron
    client.force_login(porter)
    client.post(
        reverse("requests:support_create"),
        {
            "ward": ward.pk,
            "category": SupportRequest.Category.CLEANING,
            "description": "Sanitize bay 3",
            "urgency": Urgency.NORMAL,
            "routed_to_role": User.Role.MATRON,
        },
    )
    sup_req = SupportRequest.objects.get()
    client.force_login(matron)
    client.post(
        reverse("requests:support_action", kwargs={"pk": sup_req.pk}),
        {"action": "acknowledge"},
    )
    sup_req.refresh_from_db()
    assert sup_req.status == RequestStatus.ACKNOWLEDGED


@pytest.mark.django_db
def test_nurse_escalation_and_notification_badge(client):
    ward = Ward.objects.create(name="ICU", code="ICU-01")
    nurse = User.objects.create_user(
        username="nurse_icu", password="StrongPassword123!", staff_id="N-20", role=User.Role.NURSE
    )
    charge = User.objects.create_user(
        username="charge_icu", password="StrongPassword123!", staff_id="CN-20", role=User.Role.CHARGE_NURSE
    )
    today = timezone.localdate()
    Assignment.objects.create(staff=nurse, ward=ward, start_date=today - timedelta(days=1))
    Assignment.objects.create(staff=charge, ward=ward, start_date=today - timedelta(days=1))

    client.force_login(nurse)
    resp = client.post(
        reverse("escalations:create"),
        {
            "ward": ward.pk,
            "target_type": Escalation.TargetType.SUPERIOR,
            "target_role": Escalation.TargetRole.CHARGE_NURSE,
            "urgency": Urgency.URGENT,
            "reason": "Need urgent assistance with airway cart",
        },
    )
    assert resp.status_code == 302
    esc = Escalation.objects.get()

    client.force_login(charge)
    badge = client.get(reverse("escalations:notification_badge"))
    assert badge.status_code == 200
    assert "Alerts: 1" in badge.content.decode()

    client.post(
        reverse("escalations:action", kwargs={"pk": esc.pk}),
        {"action": "resolve", "response_note": "Cart restocked and checked"},
    )
    esc.refresh_from_db()
    assert esc.status == Escalation.Status.RESOLVED
    assert esc.acted_by == charge
