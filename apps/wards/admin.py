from django.contrib import admin

from .models import Assignment, Ward


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "ward_type", "capacity", "head_nurse")
    list_filter = ("ward_type",)
    search_fields = ("name", "code")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("staff", "ward", "shift", "start_date", "end_date")
    list_filter = ("ward", "shift")
    search_fields = ("staff__username", "staff__staff_id", "ward__name", "ward__code")
