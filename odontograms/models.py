from django.conf import settings
from django.db import models

from odontograms.constants import FDI_TEETH
from patients.models import Patient


class OdontogramFinding(models.Model):
    class Surface(models.TextChoices):
        WHOLE = "whole", "Pieza completa"
        MESIAL = "mesial", "Mesial"
        DISTAL = "distal", "Distal"
        VESTIBULAR = "vestibular", "Vestibular"
        LINGUAL = "lingual", "Lingual"
        OCCLUSAL = "occlusal", "Oclusal"
        INCISAL = "incisal", "Incisal"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="odontogram_findings")
    tooth_number = models.CharField("pieza FDI", max_length=2, choices=FDI_TEETH)
    surface = models.CharField("cara/superficie", max_length=16, choices=Surface.choices)
    finding = models.CharField("hallazgo", max_length=120)
    notes = models.TextField("observaciones", blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField("registrado", auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at",)
        indexes = [models.Index(fields=("patient", "tooth_number"), name="odonto_patient_tooth_idx")]

    def __str__(self):
        return f"{self.patient} · {self.tooth_number} · {self.finding}"
