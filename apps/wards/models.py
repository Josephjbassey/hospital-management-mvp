from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Ward(models.Model):
    """Hospital ward with capacity and designated head nurse."""

    class WardType(models.TextChoices):
        GENERAL = "GENERAL", "General Medical"
        SURGICAL = "SURGICAL", "Surgical"
        ICU = "ICU", "Intensive Care Unit"
        MATERNITY = "MATERNITY", "Maternity"
        PEDIATRIC = "PEDIATRIC", "Pediatric"
        EMERGENCY = "EMERGENCY", "Emergency"

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True, db_index=True)
    ward_type = models.CharField(
        max_length=20, choices=WardType.choices, default=WardType.GENERAL
    )
    capacity = models.PositiveIntegerField(default=20)
    head_nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_wards",
    )

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class AssignmentQuerySet(models.QuerySet):
    """Custom queryset for filtering active ward assignments."""

    def current(self, on_date=None):
        """Return assignments active on the given date for active staff."""
        check_date = on_date or timezone.localdate()
        return self.filter(
            staff__is_active=True,
            start_date__lte=check_date,
        ).filter(Q(end_date__isnull=True) | Q(end_date__gte=check_date))


class Assignment(models.Model):
    """Time-bounded staff assignment to a ward. Only current assignments grant access."""

    class Shift(models.TextChoices):
        MORNING = "MORNING", "Morning"
        AFTERNOON = "AFTERNOON", "Afternoon"
        NIGHT = "NIGHT", "Night"
        ROTATIONAL = "ROTATIONAL", "Rotational"

    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ward_assignments",
    )
    ward = models.ForeignKey(
        Ward,
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    start_date = models.DateField(default=timezone.localdate, db_index=True)
    end_date = models.DateField(null=True, blank=True, db_index=True)
    shift = models.CharField(
        max_length=20, choices=Shift.choices, default=Shift.ROTATIONAL
    )

    objects = AssignmentQuerySet.as_manager()

    class Meta:
        ordering = ["-start_date", "ward__code"]
        indexes = [
            models.Index(fields=["staff", "ward", "start_date", "end_date"]),
        ]

    def clean(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValidationError("End date cannot be earlier than start date.")

    def is_current(self, on_date=None) -> bool:
        """Return True if this assignment is currently active."""
        check_date = on_date or timezone.localdate()
        if not self.staff.is_active:
            return False
        if self.start_date > check_date:
            return False
        if self.end_date is not None and self.end_date < check_date:
            return False
        return True

    def __str__(self):
        return f"{self.staff.username} -> {self.ward.code} ({self.shift})"
