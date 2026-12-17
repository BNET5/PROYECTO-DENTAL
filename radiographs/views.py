import json
import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from audit.services import record_event
from ai_integration.anthropic import AnthropicReportError, AnthropicReportProvider
from ai_integration.local_yolo import LocalYOLOError
from ai_integration.radiograph_ensemble import RadiographEnsembleError
from ai_integration.radiograph_provider import get_radiograph_provider
from ai_integration.roboflow import RoboflowInferenceError, RoboflowProvider
from patients.models import Patient
from patients.permissions import roles_required, visible_patients
from odontograms.constants import FDI_TEETH
from radiographs.dicom import render_dicom_preview
from radiographs.forms import RadiographReviewForm, RadiographUploadForm
from radiographs.integrity import latest_record_for, record_analysis, verify_chain
from radiographs.models import AITransferConsent, Radiograph, RadiographReview
from radiographs.training import build_caries_training_archive
from radiographs.reports import build_radiograph_report

CLINICAL_ROLES = ("administrator", "dentist")

PREDICTION_LABELS = {
    "implant": "Implante dental",
    "prosthetic_restoration": "Restauraci" + chr(243) + "n prot" + chr(233) + "sica",
    "dental_filling": "Empaste o restauraci" + chr(243) + "n dental",
    "endodontic_treatment": "Tratamiento de conductos visible",
    "caries": "Posible caries",
    "bone_resorption": "Posible p" + chr(233) + "rdida de hueso de soporte",
    "impacted_tooth": "Posible diente retenido (impactado)",
    "periapical_lesion": "Posible hallazgo junto a la punta de la ra" + chr(237) + "z",
    "retained_root": "Posible resto de ra" + chr(237) + "z dental",
    "furcation_lesion": "Posible hallazgo entre las ra" + chr(237) + "ces",
    "orthodontic_device": "Dispositivo de ortodoncia",
    "surgical_device": "Dispositivo quir" + chr(250) + "rgico",
}
PREDICTION_FINDINGS = {"caries", "bone_resorption", "impacted_tooth", "periapical_lesion", "retained_root", "furcation_lesion"}
PREDICTION_NOTES = {
    "impacted_tooth": "Podría ser un diente que no alcanzó su posición normal. La IA no determina si necesita tratamiento.",
    "caries": "El modelo marca una zona candidata; el odontólogo debe confirmarla o descartarla.",
    "bone_resorption": "El modelo señala una zona; no determina por sí solo la causa ni la gravedad.",
    "periapical_lesion": "Revisar la zona señalada junto a la raíz en la imagen completa.",
    "retained_root": "Revisar la zona señalada; la etiqueta no confirma que exista un resto radicular.",
    "furcation_lesion": "Revisar la zona entre raíces; la etiqueta requiere confirmación profesional.",
}


def _predictions_for_display(predictions):
    """Add readable labels without changing saved model output."""
    presented = []
    for prediction in predictions or []:
        if not isinstance(prediction, dict):
            continue
        item = dict(prediction)
        class_key = str(item.get("class", "")).strip().lower()
        item["display_class"] = PREDICTION_LABELS.get(class_key, class_key.replace("_", " ").capitalize() or "Hallazgo sin etiqueta")
        item["display_group"] = "Hallazgo candidato para revisar" if class_key in PREDICTION_FINDINGS else "Estructura o tratamiento reconocido por el modelo"
        item["display_note"] = PREDICTION_NOTES.get(
            class_key,
            "El modelo reconoce una estructura o tratamiento; no significa, por sí solo, que esté mal."
            if class_key not in PREDICTION_FINDINGS
            else "El modelo lo marca como candidato; debe confirmarse con la valoración profesional.",
        )
        try:
            item["model_score"] = max(0, min(100, round(float(item.get("confidence", 0)) * 100)))
        except (TypeError, ValueError):
            item["model_score"] = None
        presented.append(item)
    return presented



def _accessible_patient(request, patient_pk):
    return get_object_or_404(visible_patients(request.user), pk=patient_pk)


def _accessible_radiograph(request, pk, **filters):
    return get_object_or_404(
        Radiograph.objects.select_related("patient", "uploaded_by")
        .filter(patient__in=visible_patients(request.user), is_archived=False),
        pk=pk,
        patient__is_active=True,
        **filters,
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_list(request, patient_pk):
    patient = _accessible_patient(request, patient_pk)
    radiographs = list(Radiograph.objects.filter(patient=patient, is_archived=False).select_related(
        "uploaded_by",
        "review__reviewed_by",
    ))
    for radiograph in radiographs:
        radiograph.integrity_record = latest_record_for(radiograph)
    record_event(request, "radiograph.list_viewed", "patient", patient.pk)
    provider = get_radiograph_provider()
    claude_provider = AnthropicReportProvider()
    return render(
        request,
        "radiographs/radiograph_list.html",
        {
            "patient": patient,
            "radiographs": radiographs,
            "integrity_verified": verify_chain(),
            "ai_configured": provider.is_configured,
            "ai_external": provider.requires_external_consent,
            "ai_provider_name": provider.provider_name,
            "claude_configured": claude_provider.is_configured,
        },
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_upload(request, patient_pk):
    patient = _accessible_patient(request, patient_pk)
    if request.method == "POST":
        form = RadiographUploadForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                radiograph = form.save(commit=False)
                radiograph.patient = patient
                radiograph.uploaded_by = request.user
                radiograph.file_format = form.cleaned_data["file_format"]
                radiograph.save()
                record_event(request, "radiograph.uploaded", "radiograph", radiograph.pk)
            messages.success(request, "Radiografía guardada en el expediente del paciente.")
            return redirect("radiograph_list", patient_pk=patient.pk)
    else:
        form = RadiographUploadForm()
    return render(
        request,
        "radiographs/radiograph_form.html",
        {"patient": patient, "form": form},
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_image(request, pk):
    radiograph = _accessible_radiograph(request, pk)
    record_event(request, "radiograph.viewed", "radiograph", radiograph.pk)
    if radiograph.file_format == Radiograph.FileFormat.DICOM:
        with radiograph.image.open("rb") as image_file:
            response = HttpResponse(
                render_dicom_preview(image_file),
                content_type="image/png",
            )
        response["Content-Disposition"] = f'inline; filename="radiograph-{radiograph.pk}.png"'
    else:
        content_type = mimetypes.guess_type(radiograph.image.name)[0] or "application/octet-stream"
        response = FileResponse(radiograph.image.open("rb"), content_type=content_type)
        response["Content-Disposition"] = f'inline; filename="radiograph-{radiograph.pk}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; sandbox"
    return response


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_detail(request, pk):
    radiograph = _accessible_radiograph(request, pk)
    request.session[f"radiograph_opened_{radiograph.pk}"] = True
    radiograph.integrity_record = latest_record_for(radiograph)
    presented_predictions = _predictions_for_display(radiograph.analysis_predictions)
    record_event(request, "radiograph.viewer_opened", "radiograph", radiograph.pk)
    return render(
        request,
        "radiographs/radiograph_viewer.html",
        {
            "radiograph": radiograph,
            "presented_predictions": presented_predictions,
            "patient": radiograph.patient,
            "image_url": reverse("radiograph_image", args=(radiograph.pk,)),
            "download_url": reverse("radiograph_download", args=(radiograph.pk,)),
            "review_url": reverse("radiograph_review", args=(radiograph.pk,)),
            "analyze_url": reverse("radiograph_analyze", args=(radiograph.pk,)),
            "list_url": reverse("radiograph_list", args=(radiograph.patient_id,)),
            "ai_configured": get_radiograph_provider().is_configured,
            "ai_external": get_radiograph_provider().requires_external_consent,
            "ai_provider_name": get_radiograph_provider().provider_name,
            "integrity_verified": verify_chain(),
            "tooth_choices": FDI_TEETH,
            "claude_configured": AnthropicReportProvider().is_configured,
            "report_url": reverse("radiograph_report", args=(radiograph.pk,)),
            "finding_url": reverse("finding_create", args=(radiograph.patient_id,)),
        },
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_download(request, pk):
    radiograph = _accessible_radiograph(request, pk)
    record_event(request, "radiograph.downloaded", "radiograph", radiograph.pk)
    content_type = (
        "application/dicom"
        if radiograph.file_format == Radiograph.FileFormat.DICOM
        else mimetypes.guess_type(radiograph.image.name)[0] or "application/octet-stream"
    )
    response = FileResponse(radiograph.image.open("rb"), content_type=content_type)
    extension = "dcm" if radiograph.file_format == Radiograph.FileFormat.DICOM else radiograph.file_format
    response["Content-Disposition"] = f'attachment; filename="radiograph-{radiograph.pk}.{extension}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_review(request, pk):
    radiograph = _accessible_radiograph(request, pk)
    existing_review = RadiographReview.objects.filter(radiograph=radiograph).first()
    if request.method == "POST":
        form = RadiographReviewForm(request.POST)
        if form.is_valid():
            consent_confirmed = form.cleaned_data["training_consent_confirmed"]
            with transaction.atomic():
                review, _ = RadiographReview.objects.update_or_create(
                    radiograph=radiograph,
                    defaults={
                        "reviewed_by": request.user,
                        "no_caries_observed": form.cleaned_data["no_caries_observed"],
                        "caries_polygons": form.cleaned_data["caries_polygons"],
                        "training_consent_confirmed": consent_confirmed,
                        "training_image_clear": form.cleaned_data["training_image_clear"],
                        "training_consent_at": timezone.now() if consent_confirmed else None,
                    },
                )
                record_event(
                    request,
                    "radiograph.reviewed",
                    "radiograph",
                    radiograph.pk,
                )
                if consent_confirmed:
                    record_event(
                        request,
                        "radiograph.training_consent_recorded",
                        "radiograph",
                        radiograph.pk,
                    )
                elif existing_review and existing_review.training_consent_confirmed:
                    record_event(
                        request,
                        "radiograph.training_consent_revoked",
                        "radiograph",
                        radiograph.pk,
                    )
            messages.success(
                request,
                "La revisión profesional quedó guardada. "
                + (
                    "El caso podrá incluirse en la exportación de entrenamiento autorizada."
                    if review.training_consent_confirmed
                    and review.training_image_clear
                    else "El caso no se incluirá en el conjunto de entrenamiento."
                ),
            )
            return redirect("radiograph_list", patient_pk=radiograph.patient_id)
    else:
        form = RadiographReviewForm(
            initial={
                "caries_polygons": (
                    json.dumps(existing_review.caries_polygons)
                    if existing_review
                    else "[]"
                ),
                "no_caries_observed": (
                    existing_review.no_caries_observed if existing_review else False
                ),
                "training_consent_confirmed": (
                    existing_review.training_consent_confirmed if existing_review else False
                ),
                "training_image_clear": (
                    existing_review.training_image_clear if existing_review else False
                ),
            }
        )
    return render(
        request,
        "radiographs/radiograph_review.html",
        {
            "radiograph": radiograph,
            "patient": radiograph.patient,
            "form": form,
            "radiograph_image_url": reverse("radiograph_image", args=(radiograph.pk,)),
            "review": existing_review,
        },
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_training_export(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    patient_pk = request.POST.get("patient_pk")
    patient = _accessible_patient(request, patient_pk)
    if request.POST.get("confirm_export") != "on":
        messages.error(request, "Confirma la exportación del conjunto anonimizado.")
        return redirect("radiograph_list", patient_pk=patient.pk)

    reviews = RadiographReview.objects.filter(
        training_consent_confirmed=True,
        training_image_clear=True,
        radiograph__patient__is_active=True,
        radiograph__is_archived=False,
        radiograph__patient__in=visible_patients(request.user),
    ).select_related("radiograph", "radiograph__patient")
    eligible_reviews = [
        review
        for review in reviews.order_by("radiograph_id")
        if review.no_caries_observed or review.caries_polygons
    ]
    if not eligible_reviews:
        messages.error(
            request,
            "No hay radiografías revisadas con autorización de uso para entrenamiento.",
        )
        return redirect("radiograph_list", patient_pk=patient.pk)

    try:
        archive = build_caries_training_archive(eligible_reviews)
    except (OSError, ValueError) as error:
        messages.error(
            request,
            f"No se pudo preparar el archivo de entrenamiento: {error}",
        )
        return redirect("radiograph_list", patient_pk=patient.pk)
    record_event(
        request,
        "radiograph.training_dataset_exported",
        "radiograph_dataset",
        outcome="success",
    )
    response = HttpResponse(archive, content_type="application/zip")
    response["Content-Disposition"] = (
        'attachment; filename="sadir-caries-training-coco.zip"'
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_delete(request, pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    radiograph = _accessible_radiograph(request, pk)
    if request.POST.get("confirm_archive") != "on":
        messages.error(request, "Confirma el archivo de la radiografía para continuar.")
        return redirect("radiograph_list", patient_pk=radiograph.patient_id)

    patient_pk = radiograph.patient_id
    with transaction.atomic():
        radiograph.is_archived = True
        radiograph.save(update_fields=("is_archived",))
        record_event(request, "radiograph.archived", "radiograph", radiograph.pk)
    messages.success(request, "Radiografía archivada. El archivo y su revisión se conservaron.")
    return redirect("radiograph_list", patient_pk=patient_pk)


@login_required
@roles_required(*CLINICAL_ROLES)
def radiograph_report(request, pk):
    if request.method not in {"GET", "POST"}:
        return HttpResponseNotAllowed(["GET", "POST"])
    radiograph = _accessible_radiograph(
        request, pk, analysis_status=Radiograph.AnalysisStatus.COMPLETED
    )
    clinical_text = None
    if request.method == "POST":
        if request.POST.get("confirm_claude_consent") != "on":
            messages.error(request, "Confirma que autorizas enviar etiquetas del análisis a Claude.")
            return redirect("radiograph_list", patient_pk=radiograph.patient_id)
        provider = AnthropicReportProvider()
        if not provider.is_configured:
            messages.error(request, "Claude no está configurado. Añade ANTHROPIC_API_KEY al archivo .env.")
            return redirect("radiograph_list", patient_pk=radiograph.patient_id)
        try:
            clinical_text = provider.generate_clinical_text(radiograph)
        except AnthropicReportError as error:
            record_event(
                request,
                "radiograph.clinical_report_failed",
                "radiograph",
                radiograph.pk,
                outcome="failure",
            )
            messages.error(request, str(error))
            return redirect("radiograph_list", patient_pk=radiograph.patient_id)
        record_event(request, "radiograph.clinical_report_generated", "radiograph", radiograph.pk)

    report = build_radiograph_report(radiograph, clinical_text=clinical_text)
    record_event(request, "radiograph.report_downloaded", "radiograph", radiograph.pk)
    response = HttpResponse(report, content_type="application/pdf")
    patient_name = slugify(
        f"{radiograph.patient.first_name} {radiograph.patient.last_name}",
        allow_unicode=False,
    ).replace("-", "_")
    response["Content-Disposition"] = (
        f'attachment; filename="{patient_name}_reporte_radiografico.pdf"'
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@roles_required(*CLINICAL_ROLES)
def _legacy_analyze_radiograph(request, pk):
    if request.method != "POST":
        return redirect("radiograph_list", patient_pk=get_object_or_404(Radiograph, pk=pk).patient_id)
    radiograph = _accessible_radiograph(request, pk)
    provider = get_radiograph_provider()
    if provider.requires_external_consent:
        consent = AITransferConsent.objects.filter(patient=radiograph.patient).first()
        if not consent or consent.action != AITransferConsent.Action.GRANT:
            messages.error(request, "Registra primero la autorización documentada del paciente para el análisis con proveedor externo.")
            return redirect("ai_transfer_consent", patient_pk=radiograph.patient_id)
    if provider.requires_external_consent and request.POST.get("confirm_external_consent") != "on":
        messages.error(
            request,
            "Confirma que existe autorización para enviar esta imagen a Roboflow antes de analizarla.",
        )
        return redirect("radiograph_list", patient_pk=radiograph.patient_id)

    if not provider.is_configured:
        messages.error(
            request,
            "El análisis no está configurado. Añade la clave de Roboflow y el ID del modelo a .env.",
        )
        return redirect("radiograph_list", patient_pk=radiograph.patient_id)

    radiograph.analysis_status = Radiograph.AnalysisStatus.PROCESSING
    radiograph.analysis_predictions = []
    radiograph.analysis_error = ""
    radiograph.analysis_model_id = provider.model_id
    radiograph.analyzed_at = None
    radiograph.save(
        update_fields=(
            "analysis_status",
            "analysis_predictions",
            "analysis_error",
            "analysis_model_id",
            "analyzed_at",
        )
    )
    record_event(
        request,
        "radiograph.ai_authorized_attempt",
        "radiograph",
        radiograph.pk,
    )
    try:
        predictions = provider.analyze_radiograph(radiograph)
    except (LocalYOLOError, RoboflowInferenceError, RadiographEnsembleError, OSError, ValueError) as error:
        radiograph.analysis_status = Radiograph.AnalysisStatus.ERROR
        radiograph.analysis_error = str(error)[:80]
        radiograph.save(update_fields=("analysis_status", "analysis_error"))
        record_event(
            request,
            "radiograph.ai_analysis_failed",
            "radiograph",
            radiograph.pk,
            outcome="failure",
        )
        messages.error(request, f"No se pudo completar el análisis: {error}")
    else:
        radiograph.analysis_status = Radiograph.AnalysisStatus.COMPLETED
        radiograph.analysis_predictions = predictions
        radiograph.analyzed_at = timezone.now()
        radiograph.save(
            update_fields=(
                "analysis_status",
                "analysis_predictions",
                "analysis_error",
                "analyzed_at",
            )
        )
        record_analysis(radiograph)
        record_event(
            request,
            "radiograph.ai_analysis_completed",
            "radiograph",
            radiograph.pk,
        )
        messages.success(
            request,
            "Roboflow devolvió resultados experimentales. El odontólogo debe revisar cada señalamiento.",
        )
    return redirect("radiograph_list", patient_pk=radiograph.patient_id)


@login_required
@roles_required(*CLINICAL_ROLES)
def analyze_radiograph(request, pk):
    if request.method != "POST":
        radiograph = _accessible_radiograph(request, pk)
        return redirect("radiograph_detail", pk=radiograph.pk)
    radiograph = _accessible_radiograph(request, pk)
    provider = get_radiograph_provider()
    if provider.requires_external_consent:
        consent = AITransferConsent.objects.filter(patient=radiograph.patient).first()
        if not consent or consent.action != AITransferConsent.Action.GRANT:
            messages.error(request, "Registra primero la autorización documentada del paciente para el análisis con proveedor externo.")
            return redirect("ai_transfer_consent", patient_pk=radiograph.patient_id)
    if provider.requires_external_consent and request.POST.get("confirm_external_consent") != "on":
        messages.error(request, "Confirma la autorización antes de enviar la imagen al proveedor externo.")
        return redirect("radiograph_detail", pk=radiograph.pk)

    session_key = f"radiograph_opened_{radiograph.pk}"
    if not request.session.pop(session_key, False):
        messages.error(request, "Abre primero esta radiografía en el visor para iniciar el análisis.")
        return redirect("radiograph_list", patient_pk=radiograph.patient_id)

    if not provider.is_configured:
        messages.error(request, "El análisis no está configurado. Solicita al administrador que revise el proveedor en .env.")
        return redirect("radiograph_detail", pk=radiograph.pk)
    if radiograph.analysis_status == Radiograph.AnalysisStatus.PROCESSING:
        messages.info(request, "El análisis de esta radiografía ya está en curso.")
        return redirect("radiograph_detail", pk=radiograph.pk)

    radiograph.analysis_status = Radiograph.AnalysisStatus.PROCESSING
    radiograph.analysis_predictions = []
    radiograph.analysis_error = ""
    radiograph.analysis_model_id = provider.model_id
    radiograph.analyzed_at = None
    radiograph.save(
        update_fields=(
            "analysis_status",
            "analysis_predictions",
            "analysis_error",
            "analysis_model_id",
            "analyzed_at",
        )
    )
    record_event(request, "radiograph.ai_authorized_attempt", "radiograph", radiograph.pk)
    try:
        from radiographs.tasks import analyze_radiograph_task

        analyze_radiograph_task.delay(radiograph.pk)
    except Exception:
        radiograph.analysis_status = Radiograph.AnalysisStatus.ERROR
        radiograph.analysis_error = "No se pudo iniciar la tarea de análisis."
        radiograph.save(update_fields=("analysis_status", "analysis_error"))
        record_event(
            request,
            "radiograph.ai_analysis_failed",
            "radiograph",
            radiograph.pk,
            outcome="failure",
        )
        messages.error(request, radiograph.analysis_error)
    else:
        messages.success(
            request,
            "Análisis enviado. Actualiza la lista para consultar el resultado cuando termine.",
        )
    return redirect("radiograph_detail", pk=radiograph.pk)
