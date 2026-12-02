from django.conf import settings
from django.db import models

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.requests.models import Urgency
from apps.wards.models import Ward


class Escalation(models.Model):
    """Nurse-initiated escalation to a peer nurse or clinical superior."""

    class TargetType(models.TextChoices):
        PEER = "PEER", "Peer Nurse"
        SUPERIOR = "SUPERIOR", "Superior (Charge Nurse / Matron / Doctor)"

    class TargetRole(models.TextChoices):
        NURSE = User.Role.NURSE, "Nurse"
        CHARGE_NURSE = User.Role.CHARGE_NURSE, "Charge Nurse"
        MATRON = User.Role.MATRON, "Matron"
        DOCTOR = User.Role.DOCTOR, "Doctor"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACCEPTED = "ACCEPTED", "Accepted"
        RESOLVED = "RESOLVED", "Resolved"
        DECLINED = "DECLINED", "Declined"

    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="raised_escalations",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalations",
    )
    ward = models.ForeignKey(
        Ward, on_delete=models.CASCADE, related_name="escalations"
    )
    target_type = models.CharField(
        max_length=16, choices=TargetType.choices, default=TargetType.PEER
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="targeted_escalations",
    )
    target_role = models.CharField(
        max_length=20, choices=TargetRole.choices, default=TargetRole.CHARGE_NURSE, db_index=True
    )
    reason = models.TextField()
    urgency = models.CharField(
        max_length=16, choices=Urgency.choices, default=Urgency.NORMAL, db_index=True
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.OPEN, db_index=True
    )
    response_note = models.TextField(blank=True)
    acted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_escalations",
    )
    acted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Escalation#{self.pk} ({self.target_type} -> {self.target_role}, {self.status})"
