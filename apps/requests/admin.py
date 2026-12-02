from django.contrib import admin

from .models import MaterialRequest, SupportRequest


@admin.register(MaterialRequest)
class MaterialRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "ward", "requester", "quantity", "urgency", "routed_to_role", "status", "created_at")
    list_filter = ("status", "urgency", "routed_to_role", "ward")
    search_fields = ("items", "requester__username")


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "ward", "requester", "category", "urgency", "routed_to_role", "status", "created_at")
    list_filter = ("status", "urgency", "category", "routed_to_role", "ward")
    search_fields = ("description", "requester__username")
