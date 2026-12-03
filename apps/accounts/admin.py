from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "staff_id", "get_full_name", "role", "department", "is_active_duty", "is_active")
    list_filter = ("role", "department", "is_active_duty", "is_active", "is_staff")
    search_fields = ("username", "staff_id", "first_name", "last_name", "email", "department")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Hospital Profile", {"fields": ("role", "department", "staff_id", "phone", "is_active_duty")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Hospital Profile", {"fields": ("role", "department", "staff_id", "phone", "is_active_duty")}),
    )
