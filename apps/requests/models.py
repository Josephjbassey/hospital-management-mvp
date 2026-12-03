from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.models import User
from apps.wards.models import Ward


class Equipment(models.Model):
    """Biomedical & laboratory equipment registry with calibration tracking."""

    class Category(models.TextChoices):
        MONITORING = "MONITORING", "Patient Monitoring"
        INFUSION = "INFUSION", "Infusion & Fluid Delivery"
        LAB = "LAB", "Laboratory Analyzer / Centrifuge"
        STERILIZATION = "STERILIZATION", "Sterilization / Autoclave"
        RESPIRATORY = "RESPIRATORY", "Respiratory / Oxygen"
        OTHER = "OTHER", "Other Equipment"

    class Status(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        NEEDS_CALIBRATION = "NEEDS_CALIBRATION", "Calibration Due"
        UNDER_REPAIR = "UNDER_REPAIR", "Under Repair"
        OUT_OF_SERVICE = "OUT_OF_SERVICE", "Out of Service"

    asset_tag = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=140)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="equipment")
    serial_number = models.CharField(max_length=80, blank=True)
    manufacturer = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPERATIONAL, db_index=True)
    last_calibrated_at = models.DateField(null=True, blank=True)
    next_calibration_due = models.DateField(null=True, blank=True, db_index=True)
    warranty_expiry = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ward__code", "asset_tag"]

    @property
    def is_calibration_overdue(self) -> bool:
        return bool(self.next_calibration_due and self.next_calibration_due < timezone.localdate())

    def __str__(self):
        return f"{self.asset_tag} — {self.name} ({self.ward.code})"


class InventoryItem(models.Model):
    """Lab reagents, consumables, and biomedical spare parts with reorder thresholds."""

    class Category(models.TextChoices):
        CONSUMABLE = "CONSUMABLE", "Clinical Consumable"
        REAGENT = "REAGENT", "Lab Reagent"
        SPARE_PART = "SPARE_PART", "Biomedical Spare Part"

    sku = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=140)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.CONSUMABLE)
    quantity_on_hand = models.PositiveIntegerField(default=0)
    reorder_threshold = models.PositiveIntegerField(default=10)
    unit = models.CharField(max_length=32, default="units")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    @property
    def is_low_stock(self) -> bool:
        return self.quantity_on_hand <= self.reorder_threshold

    def __str__(self):
        return f"{self.name} ({self.quantity_on_hand} {self.unit})"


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
    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_requests",
    )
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
        EQUIPMENT_FAULT = "EQUIPMENT_FAULT", "Equipment Fault / Repair"
        CALIBRATION = "CALIBRATION", "Calibration / Preventive Maintenance"
        CLEANING = "CLEANING", "Cleaning / Sanitation"
        PORTERING = "PORTERING", "Portering / Transport"
        MAINTENANCE = "MAINTENANCE", "Facility Maintenance"
        LAB_PICKUP = "LAB_PICKUP", "Sample / Lab Pickup"
        OTHER = "OTHER", "Other"

    class DowntimeStatus(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        DEGRADED = "DEGRADED", "Degraded / Intermittent"
        DOWN_CRITICAL = "DOWN_CRITICAL", "Out of Service (Critical)"

    ROUTABLE_ROLES = [
        (User.Role.BIOMED_TECH, "Biomedical Technician"),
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
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets",
    )
    downtime_status = models.CharField(
        max_length=20, choices=DowntimeStatus.choices, default=DowntimeStatus.OPERATIONAL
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
