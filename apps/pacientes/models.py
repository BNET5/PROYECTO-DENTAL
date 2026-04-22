from django.db import models
from django.utils.translation import gettext_lazy as _

class Paciente(models.Model):
    class Sexo(models.TextChoices):
        MASCULINO = 'M', _('Masculino')
        FEMENINO = 'F', _('Femenino')
        OTRO = 'O', _('Otro')

    ci = models.CharField(max_length=20, unique=True, verbose_name=_('CI / Documento'))
    nombre = models.CharField(max_length=100, verbose_name=_('Nombres'))
    apellido = models.CharField(max_length=100, verbose_name=_('Apellidos'))
    fecha_nacimiento = models.DateField(verbose_name=_('Fecha de Nacimiento'))
    sexo = models.CharField(max_length=1, choices=Sexo.choices, verbose_name=_('Sexo'))
    apoderado = models.CharField(max_length=255, blank=True, null=True, verbose_name=_('Apoderado (si es menor)'))
    telefono = models.CharField(max_length=20, blank=True, null=True, verbose_name=_('Teléfono'))
    email = models.EmailField(blank=True, null=True, verbose_name=_('Email'))
    direccion = models.TextField(blank=True, null=True, verbose_name=_('Dirección'))
    alergias = models.TextField(blank=True, null=True, verbose_name=_('Alergias'))
    antecedentes_medicos = models.TextField(blank=True, null=True, verbose_name=_('Antecedentes Médicos'))
    foto = models.ImageField(upload_to='pacientes/fotos/', blank=True, null=True, verbose_name=_('Foto de Perfil'))
    fecha_registro = models.DateTimeField(auto_now_add=True, verbose_name=_('Fecha de Registro'))

    class Meta:
        verbose_name = _('Paciente')
        verbose_name_plural = _('Pacientes')
        ordering = ['-fecha_registro']

    def __str__(self):
        return f"{self.nombre} {self.apellido}"

    def delete(self, *args, **kwargs):
        # Delete the photo from storage
        if self.foto:
            self.foto.delete(save=False)
        super().delete(*args, **kwargs)

    @property
    def edad(self):
        from datetime import date
        today = date.today()
        return today.year - self.fecha_nacimiento.year - ((today.month, today.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day))
