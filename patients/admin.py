from django.contrib import admin
from accounts.models import User

from audit.models import AuditEvent
from patients.models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("last_name", "first_name", "document_number", "phone", "is_active")
    search_fields = ("first_name", "last_name", "document_number", "phone")
    list_filter = ("is_active",)
    readonly_fields = ("created_by", "created_at", "updated_at")
    filter_horizontal = ("assigned_dentists",)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "assigned_dentists":
            kwargs["queryset"] = User.objects.filter(role=User.Role.DENTIST, is_active=True)
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        form._prior_dentist_ids = (
            set(obj.assigned_dentists.values_list("pk", flat=True)) if change else set()
        )
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        current_ids = set(form.instance.assigned_dentists.values_list("pk", flat=True))
        for dentist_id in current_ids - form._prior_dentist_ids:
            self._record_assignment_event(request, form.instance.pk, dentist_id, "assigned")
        for dentist_id in form._prior_dentist_ids - current_ids:
            self._record_assignment_event(request, form.instance.pk, dentist_id, "unassigned")

    @staticmethod
    def _record_assignment_event(request, patient_id, dentist_id, state):
        AuditEvent.objects.create(
            actor=request.user,
            action=f"patient.dentist_{state}",
            resource_type="patient",
            resource_id=str(patient_id),
            metadata={"dentist_id": dentist_id},
        )
