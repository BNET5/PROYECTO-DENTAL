from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.pacientes.models import Paciente
from apps.accounts.models import CustomUser

class Radiografia(models.Model):
    class Tipo(models.TextChoices):
        DICOM = 'DICOM', _('DICOM')
        JPEG = 'JPEG', _('JPEG/PNG')

    paciente = models.ForeignKey(Paciente, on_delete=models.CASCADE, related_name='radiografias', verbose_name=_('Paciente'))
    imagen = models.FileField(upload_to='radiografias/', verbose_name=_('Archivo de imagen'))
    tipo = models.CharField(max_length=10, choices=Tipo.choices, verbose_name=_('Tipo de archivo'))
    pieza_dental = models.IntegerField(null=True, blank=True, verbose_name=_('Pieza dental asociada'))
    fecha = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de toma'))
    metadatos_dicom = models.JSONField(null=True, blank=True, verbose_name=_('Metadatos DICOM'))
    diagnostico_ia = models.BooleanField(default=False, verbose_name=_('Analizada por IA'))
    confirmado_por = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_('Confirmado por'))

    class Meta:
        verbose_name = _('Radiografía')
        verbose_name_plural = _('Radiografías')
        ordering = ['-fecha']

    def __str__(self):
        return f"RAD-{self.id} ({self.paciente})"

    def delete(self, *args, **kwargs):
        # Delete the file from storage
        if self.imagen:
            self.imagen.delete(save=False)
        super().delete(*args, **kwargs)

class DiagnosticoIA(models.Model):
    radiografia = models.OneToOneField(Radiografia, on_delete=models.CASCADE, related_name='resultado_ia', verbose_name=_('Radiografía'))
    resultado_json = models.JSONField(verbose_name=_('Resultado IA (JSON)'))
    confianza = models.FloatField(verbose_name=_('Nivel de confianza'))
    mapa_calor = models.ImageField(upload_to='ia/heatmaps/', null=True, blank=True, verbose_name=_('Mapa de calor (Grad-CAM)'))
    validado = models.BooleanField(null=True, blank=True, verbose_name=_('Validado por profesional'))
    validado_por = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_('Validado por'))
    validado_en = models.DateTimeField(null=True, blank=True, verbose_name=_('Fecha de validación'))

    class Meta:
        verbose_name = _('Diagnóstico IA')
        verbose_name_plural = _('Diagnósticos IA')

    def delete(self, *args, **kwargs):
        # Delete the heatmap from storage
        if self.mapa_calor:
            self.mapa_calor.delete(save=False)
        super().delete(*args, **kwargs)
