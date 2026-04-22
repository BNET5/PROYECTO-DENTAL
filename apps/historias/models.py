from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.accounts.models import CustomUser
from apps.pacientes.models import Paciente
from encrypted_model_fields.fields import EncryptedTextField

class HistoriaClinica(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = 'ACT', _('Activo')
        INACTIVO = 'INA', _('Inactivo')
        ARCHIVADO = 'ARC', _('Archivado')

    paciente = models.OneToOneField(Paciente, on_delete=models.CASCADE, related_name='historia', verbose_name=_('Paciente'))
    fecha_creacion = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de creación'))
    odontologo = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name=_('Odontólogo responsable'))
    estado = models.CharField(max_length=3, choices=Estado.choices, default=Estado.ACTIVO, verbose_name=_('Estado'))
    motivo_consulta = models.TextField(blank=True, null=True, verbose_name=_('Motivo de consulta'))

    class Meta:
        verbose_name = _('Historia Clínica')
        verbose_name_plural = _('Historias Clínicas')

    def __str__(self):
        return f"HC-{self.paciente.ci} ({self.paciente})"

class Anamnesis(models.Model):
    historia = models.OneToOneField(HistoriaClinica, on_delete=models.CASCADE, related_name='anamnesis', verbose_name=_('Historia'))
    antecedentes_sistemicos = EncryptedTextField(blank=True, null=True, verbose_name=_('Antecedentes Sistémicos'))
    medicamentos = EncryptedTextField(blank=True, null=True, verbose_name=_('Medicamentos en uso'))
    alergias_dentales = EncryptedTextField(blank=True, null=True, verbose_name=_('Alergias dentales / Materiales'))
    intervenciones_previas = models.TextField(blank=True, null=True, verbose_name=_('Intervenciones previas'))
    observaciones = models.TextField(blank=True, null=True, verbose_name=_('Observaciones generales'))

    class Meta:
        verbose_name = _('Anamnesis')
        verbose_name_plural = _('Anamnesis')

class Odontograma(models.Model):
    class EstadoPieza(models.TextChoices):
        SANO = 'SANO', _('Sano')
        CARIES = 'CARIES', _('Caries')
        OBTURACION = 'OBTURACION', _('Obturación')
        EXTRACCION = 'EXTRACCION', _('Extracción')
        CORONA = 'CORONA', _('Corona')
        IMPLANTE = 'IMPLANTE', _('Implante')
        AUSENTE = 'AUSENTE', _('Ausente')
        TRATAMIENTO_CONDUCTO = 'TRATAMIENTO_CONDUCTO', _('Tratamiento de Conducto')
        PROTESIS = 'PROTESIS', _('Prótesis')

    class CaraPieza(models.TextChoices):
        VESTIBULAR = 'V', _('Vestibular')
        LINGUAL = 'L', _('Lingual/Palatina')
        MESIAL = 'M', _('Mesial')
        DISTAL = 'D', _('Distal')
        OCLUSAL = 'O', _('Oclusal/Incisal')
        GENERAL = 'G', _('General (Toda la pieza)')

    historia = models.ForeignKey(HistoriaClinica, on_delete=models.CASCADE, related_name='odontogramas', verbose_name=_('Historia'))
    pieza_dental = models.IntegerField(verbose_name=_('Número de Pieza (ISO 3950)'))
    cara = models.CharField(max_length=1, choices=CaraPieza.choices, default=CaraPieza.GENERAL, verbose_name=_('Cara de la pieza'))
    estado = models.CharField(max_length=20, choices=EstadoPieza.choices, default=EstadoPieza.SANO, verbose_name=_('Estado'))
    observaciones = models.CharField(max_length=255, blank=True, null=True, verbose_name=_('Observaciones'))
    fecha = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de registro'))

    class Meta:
        verbose_name = _('Odontograma')
        verbose_name_plural = _('Odontogramas')
        ordering = ['-fecha']

    def __str__(self):
        return f"Pieza {self.pieza_dental} - {self.get_estado_display()} ({self.cara})"

class PlanTratamiento(models.Model):
    class Prioridad(models.IntegerChoices):
        BAJA = 1, _('Baja')
        MEDIA = 2, _('Media')
        ALTA = 3, _('Alta')

    class Estado(models.TextChoices):
        PENDIENTE = 'PEN', _('Pendiente')
        PROGRESO = 'PRO', _('En Progreso')
        COMPLETADO = 'COM', _('Completado')
        CANCELADO = 'CAN', _('Cancelado')

    historia = models.ForeignKey(HistoriaClinica, on_delete=models.CASCADE, related_name='planes', verbose_name=_('Historia'))
    descripcion = models.TextField(verbose_name=_('Descripción del tratamiento'))
    prioridad = models.IntegerField(choices=Prioridad.choices, default=Prioridad.MEDIA, verbose_name=_('Prioridad'))
    estado = models.CharField(max_length=3, choices=Estado.choices, default=Estado.PENDIENTE, verbose_name=_('Estado'))
    fecha_estimada = models.DateField(blank=True, null=True, verbose_name=_('Fecha estimada de finalización'))
    costo_estimado = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name=_('Costo estimado'))

    class Meta:
        verbose_name = _('Plan de Tratamiento')
        verbose_name_plural = _('Planes de Tratamiento')

class ProcedimientoEstandar(models.Model):
    nombre = models.CharField(max_length=255, verbose_name=_('Nombre del procedimiento'))
    precio_base = models.DecimalField(max_digits=10, decimal_places=2, verbose_name=_('Precio base (Bs.)'))
    descripcion = models.TextField(blank=True, null=True, verbose_name=_('Descripción'))

    class Meta:
        verbose_name = _('Procedimiento Estándar')
        verbose_name_plural = _('Procedimientos Estándar')
        ordering = ['nombre']

    def __str__(self):
        return f"{self.nombre} - Bs. {self.precio_base}"

class SesionTratamiento(models.Model):
    historia = models.ForeignKey(HistoriaClinica, on_delete=models.CASCADE, related_name='sesiones', verbose_name=_('Historia'))
    plan = models.ForeignKey(PlanTratamiento, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_('Plan asociado'))
    fecha = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de sesión'))
    procedimiento = models.CharField(max_length=255, verbose_name=_('Procedimiento realizado'))
    descripcion = models.TextField(verbose_name=_('Notas clínicas'))
    costo = models.DecimalField(max_digits=10, decimal_places=2, verbose_name=_('Costo'))
    odontologo = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name=_('Odontólogo'))

    class Meta:
        verbose_name = _('Sesión de Tratamiento')
        verbose_name_plural = _('Sesiones de Tratamiento')
        ordering = ['-fecha']
