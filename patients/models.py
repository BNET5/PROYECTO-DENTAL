from django.conf import settings
from django.db import models


class Patient(models.Model):
    first_name = models.CharField("nombres", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    document_number = models.CharField("documento de identidad", max_length=30, unique=True)
    phone = models.CharField("teléfono", max_length=30, blank=True)
    email = models.EmailField("correo electrónico", blank=True)
    birth_date = models.DateField("fecha de nacimiento", null=True, blank=True)
    is_active = models.BooleanField("activo", default=True)
    assigned_dentists = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="assigned_patients",
        limit_choices_to={"role": "dentist", "is_active": True},
        verbose_name="odontólogos asignados",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_patients",
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado", auto_now=True)

    class Meta:
        ordering = ("last_name", "first_name")
        indexes = [
            models.Index(fields=("last_name", "first_name"), name="patient_name_idx"),
            models.Index(fields=("phone",), name="patient_phone_idx"),
        ]

    def __str__(self):
        return f"{self.last_name}, {self.first_name}"
