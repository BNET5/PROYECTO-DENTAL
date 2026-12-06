from django.conf import settings
from django.db import models

from appointments.models import Appointment
from patients.models import Patient


class WhatsAppConsent(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="whatsapp_consents")
    consented = models.BooleanField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    source = models.CharField(max_length=80, default="clinic")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at", "-pk")

    def __str__(self):
        state = "consentido" if self.consented else "revocado"
        return f"{self.patient} · {state} · {self.recorded_at:%Y-%m-%d}"


class WhatsAppMessage(models.Model):
    class Direction(models.TextChoices):
        OUTGOING = "outgoing", "Enviado por la clínica"
        INCOMING = "incoming", "Recibido"

    class Status(models.TextChoices):
        QUEUED = "queued", "En cola"
        SENT = "sent", "Enviado"
        DELIVERED = "delivered", "Entregado"
        READ = "read", "Leído"
        FAILED = "failed", "Error"
        RECEIVED = "received", "Recibido"

    patient = models.ForeignKey(
        Patient, on_delete=models.PROTECT, related_name="whatsapp_messages", null=True, blank=True
    )
    appointment = models.ForeignKey(
        Appointment, on_delete=models.PROTECT, related_name="whatsapp_messages", null=True, blank=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )
    direction = models.CharField(max_length=12, choices=Direction.choices)
    status = models.CharField(max_length=12, choices=Status.choices)
    phone_number = models.CharField(max_length=20)
    template_name = models.CharField(max_length=100, blank=True)
    external_id = models.CharField(max_length=160, unique=True, null=True, blank=True)
    error_code = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("appointment",),
                condition=models.Q(appointment__isnull=False)
                & models.Q(status__in=("queued", "sent", "delivered", "read")),
                name="wa_one_active_appt_msg",
            )
        ]

    def __str__(self):
        return f"{self.get_direction_display()} · {self.get_status_display()} · {self.created_at:%Y-%m-%d}"
