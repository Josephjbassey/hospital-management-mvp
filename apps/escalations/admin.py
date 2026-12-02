from django.contrib import admin

from .models import Escalation


@admin.register(Escalation)
class EscalationAdmin(admin.ModelAdmin):
    list_display = ("id", "ward", "raised_by", "target_type", "target_role", "urgency", "status", "created_at")
    list_filter = ("status", "urgency", "target_type", "target_role", "ward")
    search_fields = ("reason", "raised_by__username")
