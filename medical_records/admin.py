from django.contrib import admin

from medical_records.models import MedicalRecord, MedicalRecordVersion


class MedicalRecordVersionInline(admin.TabularInline):
    model = MedicalRecordVersion
    extra = 0
    can_delete = False
    readonly_fields = ("changed_by", "snapshot", "created_at")


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ("patient", "created_by", "updated_by", "updated_at")
    search_fields = ("patient__first_name", "patient__last_name", "patient__document_number")
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at")
    inlines = (MedicalRecordVersionInline,)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MedicalRecordVersion)
class MedicalRecordVersionAdmin(admin.ModelAdmin):
    list_display = ("record", "changed_by", "created_at")
    readonly_fields = ("record", "changed_by", "snapshot", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
