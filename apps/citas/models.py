from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.accounts.models import CustomUser
from apps.pacientes.models import Paciente

class Cita(models.Model):
    class Estado(models.TextChoices):
        PROGRAMADA = 'PRO', _('Programada')
        CONFIRMADA = 'CON', _('Confirmada')
        COMPLETADA = 'COM', _('Completada')
        CANCELADA = 'CAN', _('Cancelada')
        NO_ASISTIO = 'NAS', _('No Asistió')

    paciente = models.ForeignKey(Paciente, on_delete=models.CASCADE, related_name='citas', verbose_name=_('Paciente'))
    odontologo = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='citas_asignadas', verbose_name=_('Odontólogo'))
    fecha_hora = models.DateTimeField(verbose_name=_('Fecha y Hora'))
    tipo = models.CharField(max_length=100, verbose_name=_('Tipo de tratamiento / Motivo'))
    estado = models.CharField(max_length=3, choices=Estado.choices, default=Estado.PROGRAMADA, verbose_name=_('Estado'))
    notas = models.TextField(blank=True, null=True, verbose_name=_('Notas'))
    recordatorio_enviado = models.BooleanField(default=False, verbose_name=_('Recordatorio enviado'))

    class Meta:
        verbose_name = _('Cita')
        verbose_name_plural = _('Citas')
        ordering = ['fecha_hora']

    def __str__(self):
        return f"{self.paciente} - {self.fecha_hora}"

class Recordatorio(models.Model):
    class Tipo(models.TextChoices):
        EMAIL = 'EMAIL', _('Email')
        SMS = 'SMS', _('SMS')
        WHATSAPP = 'WHATSAPP', _('WhatsApp')

    class Estado(models.TextChoices):
        PENDIENTE = 'PEN', _('Pendiente')
        ENVIADO = 'ENV', _('Enviado')
        FALLIDO = 'FAL', _('Fallido')

    cita = models.ForeignKey(Cita, on_delete=models.CASCADE, related_name='recordatorios', verbose_name=_('Cita'))
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.EMAIL, verbose_name=_('Tipo'))
    enviado_en = models.DateTimeField(null=True, blank=True, verbose_name=_('Fecha de envío'))
    estado = models.CharField(max_length=3, choices=Estado.choices, default=Estado.PENDIENTE, verbose_name=_('Estado'))

    class Meta:
        verbose_name = _('Recordatorio')
        verbose_name_plural = _('Recordatorios')
