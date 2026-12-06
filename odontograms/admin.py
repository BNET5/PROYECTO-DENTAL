from django.contrib import admin

from odontograms.models import OdontogramFinding


@admin.register(OdontogramFinding)
class OdontogramFindingAdmin(admin.ModelAdmin):
    list_display = ("patient", "tooth_number", "surface", "finding", "recorded_by", "recorded_at")
    list_filter = ("surface", "tooth_number", "recorded_at")
    search_fields = ("patient__first_name", "patient__last_name", "finding")
    readonly_fields = ("recorded_by", "recorded_at")
