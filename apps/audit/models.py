from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Append-only, immutable audit log for clinical and operational accountability."""

    class Action(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        VIEW = "VIEW", "View"
        ARCHIVE = "ARCHIVE", "Archive"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField(max_length=16, choices=Action.choices, db_index=True)
    model_name = models.CharField(max_length=64, db_index=True)
    object_id = models.CharField(max_length=64, db_index=True)
    patient_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    changes = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["model_name", "object_id", "timestamp"]),
            models.Index(fields=["patient_id", "timestamp"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("AuditLog entries are append-only and cannot be modified.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog entries are immutable and cannot be deleted.")

    def __str__(self):
        actor_label = self.actor.username if self.actor else "system"
        return f"[{self.timestamp}] {actor_label} {self.action} {self.model_name}#{self.object_id}"
