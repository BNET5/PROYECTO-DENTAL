import hashlib
import hmac
import json
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from appointments.models import Appointment
from audit.services import record_event
from patients.models import Patient
from patients.permissions import roles_required
from whatsapp.client import WhatsAppAPIError
from whatsapp.configuration import WhatsAppConfiguration
from whatsapp.forms import SendAppointmentReminderForm, WhatsAppConsentForm
from whatsapp.models import WhatsAppConsent, WhatsAppMessage
from whatsapp.services import has_current_consent, process_webhook_payload, send_appointment_reminder

WHATSAPP_ROLES = ("administrator", "dentist", "receptionist")


@login_required
@roles_required(*WHATSAPP_ROLES)
def whatsapp_dashboard(request):
    config = WhatsAppConfiguration.from_settings()
    if request.method == "POST":
        form = SendAppointmentReminderForm(request.POST)
        if form.is_valid():
            appointment = form.cleaned_data["appointment"]
            try:
                message = send_appointment_reminder(request, appointment)
            except WhatsAppAPIError as error:
                messages.error(request, str(error))
            else:
                messages.success(
                    request,
                    f"Meta aceptó el mensaje (ID {message.external_id}). El estado de entrega llegará por webhook.",
                )
                return redirect("whatsapp_dashboard")
    else:
        form = SendAppointmentReminderForm()
    consented_count = sum(
        1 for patient in Patient.objects.filter(is_active=True).only("id")
        if has_current_consent(patient)
    )
    context = {
        "form": form,
        "api_ready": config.api_ready,
        "webhook_ready": config.webhook_ready,
        "consented_count": consented_count,
        "recent_messages": WhatsAppMessage.objects.select_related("patient", "appointment")[:20],
    }
    return render(request, "whatsapp/dashboard.html", context)


@login_required
@roles_required(*WHATSAPP_ROLES)
def record_whatsapp_consent(request, patient_pk):
    if request.method != "POST":
        return HttpResponseBadRequest("La actualización del consentimiento requiere POST.")
    patient = get_object_or_404(Patient, pk=patient_pk, is_active=True)
    action = request.POST.get("action")
    if action == "grant":
        form = WhatsAppConsentForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Confirma que el paciente otorgó su autorización antes de registrarla.")
            return redirect("patient_detail", pk=patient.pk)
        if not patient.phone:
            messages.error(request, "Registra el teléfono del paciente antes de solicitar su consentimiento.")
            return redirect("patient_detail", pk=patient.pk)
        with transaction.atomic():
            WhatsAppConsent.objects.create(
                patient=patient,
                consented=True,
                recorded_by=request.user,
                source="clinic_recorded",
            )
            record_event(request, "whatsapp.consent_granted", "patient", patient.pk)
        messages.success(request, "Consentimiento para mensajes administrativos registrado.")
    elif action == "revoke":
        with transaction.atomic():
            WhatsAppConsent.objects.create(
                patient=patient,
                consented=False,
                recorded_by=request.user,
                source="clinic_revoked",
            )
            record_event(request, "whatsapp.consent_revoked", "patient", patient.pk)
        messages.success(request, "Consentimiento de WhatsApp revocado.")
    else:
        return HttpResponseBadRequest("Acción de consentimiento no válida.")
    return redirect("patient_detail", pk=patient.pk)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def whatsapp_webhook(request):
    config = WhatsAppConfiguration.from_settings()
    if request.method == "GET":
        mode = request.GET.get("hub.mode", "")
        verify_token = request.GET.get("hub.verify_token", "")
        challenge = request.GET.get("hub.challenge", "")
        if (
            mode == "subscribe"
            and config.verify_token
            and secrets.compare_digest(verify_token, config.verify_token)
            and challenge
        ):
            return HttpResponse(challenge, content_type="text/plain")
        return HttpResponseForbidden("Verificación de webhook rechazada.")

    if not config.app_secret:
        return HttpResponseForbidden("Webhook no configurado.")
    signature = request.headers.get("X-Hub-Signature-256", "")
    expected_signature = "sha256=" + hmac.new(
        config.app_secret.encode("utf-8"),
        request.body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected_signature):
        return HttpResponseForbidden("Firma de webhook no válida.")
    try:
        payload = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponseBadRequest("JSON no válido.")
    if not isinstance(payload, dict):
        return HttpResponseBadRequest("El cuerpo debe ser un objeto JSON.")
    try:
        process_webhook_payload(payload)
    except ValueError:
        return HttpResponseBadRequest("El webhook contiene un teléfono no válido.")
    return HttpResponse("EVENT_RECEIVED", content_type="text/plain")
