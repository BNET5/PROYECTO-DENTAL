from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from patients.models import Patient


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        CONFIRMED = "confirmed", "Confirmada"
        RESCHEDULED = "rescheduled", "Reprogramada"
        CANCELLED = "cancelled", "Cancelada"
        COMPLETED = "completed", "Atendida"
        NO_SHOW = "no_show", "Inasistencia"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="appointments")
    dentist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="dental_appointments",
        limit_choices_to={"role": "dentist", "is_active": True},
    )
    scheduled_at = models.DateTimeField("fecha y hora")
    duration_minutes = models.PositiveSmallIntegerField(
        "duración (minutos)",
        default=30,
        validators=(MinValueValidator(10), MaxValueValidator(240)),
    )
    reason = models.CharField("motivo", max_length=240)
    status = models.CharField("estado", max_length=16, choices=Status.choices, default=Status.PENDING)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_appointments",
    )
    created_at = models.DateTimeField("registrada", auto_now_add=True)
    updated_at = models.DateTimeField("actualizada", auto_now=True)

    class Meta:
        ordering = ("scheduled_at",)
        indexes = [models.Index(fields=("dentist", "scheduled_at"), name="appt_dentist_time_idx")]

    def clean(self):
        super().clean()
        if not self.dentist_id or not self.scheduled_at or not self.duration_minutes:
            return
        start = self.scheduled_at
        end = start + timedelta(minutes=self.duration_minutes)
        candidates = Appointment.objects.filter(
            dentist_id=self.dentist_id,
            scheduled_at__lt=end,
            status__in=(self.Status.PENDING, self.Status.CONFIRMED, self.Status.RESCHEDULED),
        ).exclude(pk=self.pk)
        for existing in candidates:
            existing_end = existing.scheduled_at + timedelta(minutes=existing.duration_minutes)
            if existing_end > start:
                raise ValidationError({"scheduled_at": "El odontólogo ya tiene una cita en ese horario."})
        if self.scheduled_at < timezone.now() and not self.pk:
            raise ValidationError({"scheduled_at": "La cita debe programarse en el futuro."})

    def __str__(self):
        return f"{self.patient} · {self.scheduled_at:%Y-%m-%d %H:%M}"
