from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.accounts.models import CustomUser

class ReporteClinico(models.Model):
    class TipoReporte(models.TextChoices):
        GENERAL = 'GEN', _('Reporte General')
        PACIENTES = 'PAC', _('Reporte de Pacientes')
        CITAS = 'CIT', _('Reporte de Citas')
        TRATAMIENTOS = 'TRA', _('Reporte de Tratamientos')
        ODONTOGRAMAS = 'ODO', _('Reporte de Odontogramas')
        IA = 'IA', _('Reporte de IA Diagnóstica')

    generado_por = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name=_('Generado por'))
    tipo = models.CharField(max_length=3, choices=TipoReporte.choices, default=TipoReporte.GENERAL, verbose_name=_('Tipo'))
    parametros_json = models.JSONField(null=True, blank=True, verbose_name=_('Parámetros de generación'))
    archivo = models.FileField(upload_to='reportes/archivos/', null=True, blank=True, verbose_name=_('Archivo generado'))
    generado_en = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de generación'))

    class Meta:
        verbose_name = _('Reporte Clínico')
        verbose_name_plural = _('Reportes Clínicos')
        ordering = ['-generado_en']

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.generado_en}"
