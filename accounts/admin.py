from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import User


@admin.register(User)
class SADiRUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("SADiR", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("SADiR", {"fields": ("role",)}),)
    list_display = ("username", "email", "first_name", "last_name", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
