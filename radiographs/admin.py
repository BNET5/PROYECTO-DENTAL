from django.contrib import admin

from radiographs.models import Radiograph, RadiographAnalysisAudit


@admin.register(Radiograph)
class RadiographAdmin(admin.ModelAdmin):
    list_display = ("patient", "radiograph_type", "file_format", "is_synthetic", "is_archived", "uploaded_by", "uploaded_at")
    list_filter = ("radiograph_type", "file_format", "is_synthetic", "is_archived", "uploaded_at")
    search_fields = ("patient__first_name", "patient__last_name", "patient__document_number")
    readonly_fields = ("patient", "image", "radiograph_type", "notes", "is_synthetic", "uploaded_by", "uploaded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RadiographAnalysisAudit)
class RadiographAnalysisAuditAdmin(admin.ModelAdmin):
    list_display = ("id", "radiograph_id", "patient_id", "analyzed_at", "record_hash")
    search_fields = ("record_hash", "previous_hash", "radiograph_id", "patient_id")
    readonly_fields = (
        "radiograph_id",
        "patient_id",
        "analyzed_at",
        "payload",
        "previous_hash",
        "record_hash",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
