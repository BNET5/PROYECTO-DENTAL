from django.contrib import admin

from patients.models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("last_name", "first_name", "document_number", "phone", "is_active")
    search_fields = ("first_name", "last_name", "document_number", "phone")
    list_filter = ("is_active",)
    readonly_fields = ("created_by", "created_at", "updated_at")
