from django.conf import settings
from django.db import models

from patients.models import Patient


class MedicalRecord(models.Model):
    patient = models.OneToOneField(Patient, on_delete=models.PROTECT, related_name="medical_record")
    medical_history = models.TextField("antecedentes médicos", blank=True)
    dental_history = models.TextField("antecedentes odontológicos", blank=True)
    allergies = models.TextField("alergias", blank=True)
    medications = models.TextField("medicamentos registrados", blank=True)
    reason_for_visit = models.TextField("motivo de consulta", blank=True)
    current_problem = models.TextField("problema actual", blank=True)
    clinical_exam = models.TextField("examen clínico", blank=True)
    treatment_plan = models.TextField("plan de tratamiento", blank=True)
    notes = models.TextField("observaciones", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_medical_records",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_medical_records",
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado", auto_now=True)

    def __str__(self):
        return f"Historia clínica de {self.patient}"


class MedicalRecordVersion(models.Model):
    record = models.ForeignKey(MedicalRecord, on_delete=models.PROTECT, related_name="versions")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    snapshot = models.JSONField()
    created_at = models.DateTimeField("fecha de versión", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)


class CLINICAL_FIELDS:
    names = (
        "medical_history",
        "dental_history",
        "allergies",
        "medications",
        "reason_for_visit",
        "current_problem",
        "clinical_exam",
        "treatment_plan",
        "notes",
    )
