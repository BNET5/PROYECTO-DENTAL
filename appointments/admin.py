from django.contrib import admin

from appointments.models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("scheduled_at", "patient", "dentist", "duration_minutes", "status")
    list_filter = ("status", "dentist", "scheduled_at")
    search_fields = ("patient__first_name", "patient__last_name", "patient__document_number")
    readonly_fields = ("created_by", "created_at", "updated_at")
