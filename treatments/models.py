from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from odontograms.constants import FDI_TEETH
from patients.models import Patient


class Treatment(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planificado"
        IN_PROGRESS = "in_progress", "En curso"
        COMPLETED = "completed", "Completado"
        CANCELLED = "cancelled", "Cancelado"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="treatments")
    name = models.CharField("tratamiento", max_length=160)
    tooth_number = models.CharField("pieza FDI", max_length=2, choices=FDI_TEETH, blank=True)
    treatment_date = models.DateField("fecha")
    status = models.CharField("estado", max_length=16, choices=Status.choices, default=Status.PLANNED)
    cost = models.DecimalField(
        "costo",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=(MinValueValidator(Decimal("0.00")),),
    )
    notes = models.TextField("observaciones", blank=True)
    professional = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField("registrado", auto_now_add=True)

    class Meta:
        ordering = ("-treatment_date",)

    def __str__(self):
        return f"{self.name} · {self.patient}"
