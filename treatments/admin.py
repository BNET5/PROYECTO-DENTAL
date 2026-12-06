from django.contrib import admin

from treatments.models import Treatment


@admin.register(Treatment)
class TreatmentAdmin(admin.ModelAdmin):
    list_display = ("name", "patient", "tooth_number", "treatment_date", "status", "professional")
    list_filter = ("status", "treatment_date")
    search_fields = ("name", "patient__first_name", "patient__last_name", "patient__document_number")
    readonly_fields = ("professional", "created_at")
