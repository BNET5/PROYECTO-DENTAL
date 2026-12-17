import uuid

from django.conf import settings
from django.db import models

from patients.models import Patient


def radiograph_upload_path(instance, filename):
    extension = {
        Radiograph.FileFormat.DICOM: "dcm",
        Radiograph.FileFormat.JPEG: "jpg",
        Radiograph.FileFormat.PNG: "png",
        Radiograph.FileFormat.TIFF: "tiff",
    }.get(instance.file_format, filename.rsplit(".", 1)[-1].lower())
    return f"radiographs/{instance.patient_id}/{uuid.uuid4().hex}.{extension}"


class Radiograph(models.Model):
    class FileFormat(models.TextChoices):
        DICOM = "dicom", "DICOM"
        JPEG = "jpeg", "JPEG"
        PNG = "png", "PNG"
        TIFF = "tiff", "TIFF"
        UNKNOWN = "unknown", "No identificado"

    class Type(models.TextChoices):
        PERIAPICAL = "periapical", "Periapical"
        BITEWING = "bitewing", "Aleta de mordida"
        PANORAMIC = "panoramic", "Panorámica"
        CEPHALOMETRIC = "cephalometric", "Cefalométrica"
        OTHER = "other", "Otra"

    class AnalysisStatus(models.TextChoices):
        WAITING_PROVIDER = "waiting_provider", "Esperando proveedor de IA"
        SUBMITTED = "submitted", "Enviado a proveedor"
        PROCESSING = "processing", "En análisis"
        COMPLETED = "completed", "Análisis recibido"
        ERROR = "error", "Error de análisis"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="radiographs")
    image = models.ImageField(upload_to=radiograph_upload_path)
    file_format = models.CharField(
        "formato de archivo",
        max_length=10,
        choices=FileFormat.choices,
        default=FileFormat.UNKNOWN,
    )
    radiograph_type = models.CharField("tipo", max_length=20, choices=Type.choices)
    analysis_status = models.CharField(
        "estado de análisis",
        max_length=20,
        choices=AnalysisStatus.choices,
        default=AnalysisStatus.WAITING_PROVIDER,
    )
    analysis_predictions = models.JSONField(default=list, blank=True)
    analysis_model_id = models.CharField(max_length=160, blank=True)
    analysis_error = models.CharField(max_length=80, blank=True)
    analyzed_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField("observaciones", max_length=240, blank=True)
    is_synthetic = models.BooleanField(
        "imagen sintética de demostración",
        default=False,
        help_text="Imagen generada para pruebas de interfaz; no es una radiografía clínica.",
    )
    is_archived = models.BooleanField(
        "archivada",
        default=False,
        help_text="Oculta la radiografía del expediente activo sin borrar el archivo ni su revisión.",
    )
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    uploaded_at = models.DateTimeField("cargada", auto_now_add=True)

    class Meta:
        ordering = ("-uploaded_at",)

    def __str__(self):
        return f"{self.patient} · {self.get_radiograph_type_display()} · {self.uploaded_at:%Y-%m-%d}"


class RadiographReview(models.Model):
    radiograph = models.OneToOneField(
        Radiograph,
        on_delete=models.CASCADE,
        related_name="review",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="radiograph_reviews",
    )
    reviewed_at = models.DateTimeField(auto_now=True)
    no_caries_observed = models.BooleanField(default=False)
    caries_polygons = models.JSONField(default=list, blank=True)
    training_consent_confirmed = models.BooleanField(default=False)
    training_image_clear = models.BooleanField(default=False)
    training_consent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-reviewed_at",)

    def __str__(self):
        return f"Radiograph review {self.radiograph_id}"


class AITransferConsentQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Los eventos de consentimiento no se pueden modificar en bloque.")

    def delete(self):
        raise ValueError("Los eventos de consentimiento no se pueden eliminar en bloque.")


class AITransferConsent(models.Model):
    """Append-only record of authorization events for external AI processing."""

    class Action(models.TextChoices):
        GRANT = "grant", "Autorización registrada"
        REVOKE = "revoke", "Autorización revocada"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="ai_transfer_consents")
    action = models.CharField(max_length=10, choices=Action.choices)
    purpose = models.CharField(max_length=240, default="Análisis de radiografía por proveedor externo de IA")
    consent_version = models.CharField(max_length=30, default="1.0")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)
    objects = AITransferConsentQuerySet.as_manager()

    class Meta:
        ordering = ("-recorded_at", "-pk")

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Los eventos de consentimiento son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Los eventos de consentimiento no se pueden eliminar.")


class RadiographAnalysisAudit(models.Model):
    """Append-only SHA-256 chain for automated radiograph analysis results."""

    radiograph_id = models.PositiveBigIntegerField(db_index=True)
    patient_id = models.PositiveBigIntegerField(db_index=True)
    analyzed_at = models.DateTimeField()
    payload = models.JSONField()
    previous_hash = models.CharField(max_length=64, blank=True)
    record_hash = models.CharField(max_length=64, unique=True)

    class Meta:
        ordering = ("pk",)

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Los registros de integridad son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Los registros de integridad no se pueden eliminar.")

    def __str__(self):
        return f"Análisis radiográfico {self.radiograph_id} · {self.record_hash[:12]}"
