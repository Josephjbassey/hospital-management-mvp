from django.conf import settings
from django.db import models

from apps.accounts.models import User
from apps.wards.models import Ward


class Urgency(models.TextChoices):
    LOW = "LOW", "Low"
    NORMAL = "NORMAL", "Normal"
    URGENT = "URGENT", "Urgent"


class RequestStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
    FULFILLED = "FULFILLED", "Fulfilled"
    REJECTED = "REJECTED", "Rejected"


class MaterialRequest(models.Model):
    """Operational request for ward supplies/materials. Contains no clinical data."""

    ROUTABLE_ROLES = [
        (User.Role.STORE_KEEPER, "Store Keeper"),
        (User.Role.MATRON, "Matron"),
        (User.Role.ADMIN, "Admin"),
    ]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="material_requests",
    )
    ward = models.ForeignKey(
        Ward, on_delete=models.CASCADE, related_name="material_requests"
    )
    items = models.TextField()
    quantity = models.CharField(max_length=64)
    urgency = models.CharField(
        max_length=16, choices=Urgency.choices, default=Urgency.NORMAL, db_index=True
    )
    routed_to_role = models.CharField(
        max_length=20, choices=ROUTABLE_ROLES, default=User.Role.STORE_KEEPER, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_material_requests",
    )
    status = models.CharField(
        max_length=16, choices=RequestStatus.choices, default=RequestStatus.OPEN, db_index=True
    )
    response_note = models.TextField(blank=True)
    acted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_material_requests",
    )
    acted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"MaterialRequest#{self.pk} ({self.ward.code}, {self.status})"


class SupportRequest(models.Model):
    """Operational support request (portering, cleaning, maintenance, etc.). No clinical data."""

    class Category(models.TextChoices):
        CLEANING = "CLEANING", "Cleaning / Sanitation"
        PORTERING = "PORTERING", "Portering / Transport"
        MAINTENANCE = "MAINTENANCE", "Equipment / Maintenance"
        LAB_PICKUP = "LAB_PICKUP", "Sample / Lab Pickup"
        OTHER = "OTHER", "Other"

    ROUTABLE_ROLES = [
        (User.Role.MATRON, "Matron"),
        (User.Role.ADMIN, "Admin"),
        (User.Role.SUPPORT_STAFF, "Support Staff"),
    ]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_requests",
    )
    ward = models.ForeignKey(
        Ward, on_delete=models.CASCADE, related_name="support_requests"
    )
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.OTHER
    )
    description = models.TextField()
    urgency = models.CharField(
        max_length=16, choices=Urgency.choices, default=Urgency.NORMAL, db_index=True
    )
    routed_to_role = models.CharField(
        max_length=20, choices=ROUTABLE_ROLES, default=User.Role.MATRON, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_support_requests",
    )
    status = models.CharField(
        max_length=16, choices=RequestStatus.choices, default=RequestStatus.OPEN, db_index=True
    )
    response_note = models.TextField(blank=True)
    acted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_support_requests",
    )
    acted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"SupportRequest#{self.pk} ({self.category}, {self.status})"
