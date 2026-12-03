from django.contrib import admin

from .models import Equipment, InventoryItem, MaterialRequest, SupportRequest


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("asset_tag", "name", "category", "ward", "status", "next_calibration_due", "warranty_expiry")
    list_filter = ("status", "category", "ward")
    search_fields = ("asset_tag", "name", "serial_number", "manufacturer")


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "quantity_on_hand", "reorder_threshold", "unit")
    list_filter = ("category",)
    search_fields = ("sku", "name")


@admin.register(MaterialRequest)
class MaterialRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "ward", "requester", "quantity", "urgency", "routed_to_role", "status", "created_at")
    list_filter = ("status", "urgency", "routed_to_role", "ward")
    search_fields = ("items", "requester__username")


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "ward", "equipment", "downtime_status", "requester", "category", "urgency", "routed_to_role", "status", "created_at")
    list_filter = ("status", "urgency", "category", "downtime_status", "routed_to_role", "ward")
    search_fields = ("description", "requester__username", "equipment__asset_tag")
