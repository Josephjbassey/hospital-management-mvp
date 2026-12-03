from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom staff user with hospital role, staff ID, and active-duty status."""

    class Role(models.TextChoices):
        DOCTOR = "DOCTOR", "Doctor"
        NURSE = "NURSE", "Nurse"
        CHARGE_NURSE = "CHARGE_NURSE", "Charge Nurse"
        MATRON = "MATRON", "Matron"
        SUPPORT_STAFF = "SUPPORT_STAFF", "Support Staff"
        BIOMED_TECH = "BIOMED_TECH", "Biomedical Technician"
        STORE_KEEPER = "STORE_KEEPER", "Store Keeper"
        ADMIN = "ADMIN", "Admin"

    CLINICAL_ROLES = {
        Role.DOCTOR,
        Role.NURSE,
        Role.CHARGE_NURSE,
        Role.MATRON,
    }
    NURSING_ROLES = {
        Role.NURSE,
        Role.CHARGE_NURSE,
        Role.MATRON,
    }
    SUPPORT_ROLES = {
        Role.SUPPORT_STAFF,
        Role.BIOMED_TECH,
        Role.STORE_KEEPER,
    }
    AUDIT_VIEWER_ROLES = {
        Role.DOCTOR,
        Role.MATRON,
        Role.ADMIN,
    }

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.SUPPORT_STAFF,
        db_index=True,
    )
    department = models.CharField(max_length=64, default="General", blank=True)
    staff_id = models.CharField(max_length=32, unique=True, db_index=True)
    phone = models.CharField(max_length=20, blank=True)
    is_active_duty = models.BooleanField(default=True)

    class Meta:
        ordering = ["username"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self):
        full_name = self.get_full_name() or self.username
        return f"{full_name} ({self.get_role_display()})"

    def is_clinical(self) -> bool:
        """Return True if this user holds a clinical care role."""
        return self.is_active and self.role in self.CLINICAL_ROLES

    def is_nursing(self) -> bool:
        """Return True if this user holds a nursing role."""
        return self.is_active and self.role in self.NURSING_ROLES

    def is_support(self) -> bool:
        """Return True if this user holds a non-clinical support role."""
        return self.role in self.SUPPORT_ROLES

    def can_view_audit(self) -> bool:
        """Return True if this user may view patient audit trails."""
        return self.is_active and self.role in self.AUDIT_VIEWER_ROLES
