from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ODONTOLOGO = 'ODONTOLOGO', _('Odontólogo')
        RECEPCIONISTA = 'RECEPCIONISTA', _('Recepcionista')
        ADMIN = 'ADMIN', _('Administrador')

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.RECEPCIONISTA,
        verbose_name=_('Rol')
    )
    telefono = models.CharField(max_length=20, blank=True, null=True, verbose_name=_('Teléfono'))
    is_active = models.BooleanField(default=True, verbose_name=_('Activo'))

    class Meta:
        verbose_name = _('Usuario')
        verbose_name_plural = _('Usuarios')

    def __str__(self):
        return f"{self.get_full_name()} ({self.role})"

class AuditoriaAcceso(models.Model):
    usuario = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name=_('Usuario'))
    accion = models.CharField(max_length=255, verbose_name=_('Acción'))
    modelo_afectado = models.CharField(max_length=100, verbose_name=_('Modelo afectado'))
    objeto_id = models.CharField(max_length=50, blank=True, null=True, verbose_name=_('ID del objeto'))
    ip = models.GenericIPAddressField(null=True, blank=True, verbose_name=_('Dirección IP'))
    user_agent = models.TextField(null=True, blank=True, verbose_name=_('User Agent'))
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha y hora'))

    class Meta:
        verbose_name = _('Registro de Auditoría')
        verbose_name_plural = _('Registros de Auditoría')
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.usuario} - {self.accion} - {self.timestamp}"
