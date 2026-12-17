import re
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction

from audit.services import record_event
from whatsapp.client import WhatsAppAPIError, send_template_message
from whatsapp.configuration import normalize_phone_number
from whatsapp.models import WhatsAppConsent, WhatsAppMessage


def latest_consent(patient):
    return patient.whatsapp_consents.order_by("-recorded_at", "-pk").first()


def has_current_consent(patient):
    consent = latest_consent(patient)
    return bool(consent and consent.consented)


def appointment_template_parameters(appointment):
    local_time = appointment.scheduled_at.astimezone(ZoneInfo(settings.TIME_ZONE))
    return [
        appointment.patient.first_name,
        local_time.strftime("%d/%m/%Y"),
        local_time.strftime("%H:%M"),
    ]


def send_appointment_reminder(request, appointment):
    if appointment.patient.document_number.startswith("PAC-"):
        raise WhatsAppAPIError(
            "No se envió el mensaje: este registro es sintético y no se puede contactar.",
            code="synthetic_patient",
        )
    if not has_current_consent(appointment.patient):
        raise WhatsAppAPIError(
            "No se envió el mensaje: el paciente no tiene consentimiento vigente.",
            code="no_consent",
        )
    if not appointment.patient.phone:
        raise WhatsAppAPIError("El paciente no tiene un teléfono registrado.", code="missing_phone")
    try:
        phone_number = normalize_phone_number(appointment.patient.phone)
    except ValueError as error:
        raise WhatsAppAPIError(str(error), code="invalid_phone") from error

    with transaction.atomic():
        appointment = appointment.__class__.objects.select_for_update().get(pk=appointment.pk)
        previous_message = WhatsAppMessage.objects.filter(
            appointment=appointment,
            direction=WhatsAppMessage.Direction.OUTGOING,
            status__in=(
                WhatsAppMessage.Status.QUEUED,
                WhatsAppMessage.Status.SENT,
                WhatsAppMessage.Status.DELIVERED,
                WhatsAppMessage.Status.READ,
            ),
        ).first()
        if previous_message:
            raise WhatsAppAPIError(
                "Ya existe un recordatorio en cola o enviado para esta cita.",
                code="duplicate_reminder",
            )
        template_name = settings.WHATSAPP_APPOINTMENT_TEMPLATE
        message = WhatsAppMessage.objects.create(
            patient=appointment.patient,
            appointment=appointment,
            created_by=request.user,
            direction=WhatsAppMessage.Direction.OUTGOING,
            status=WhatsAppMessage.Status.QUEUED,
            phone_number=phone_number,
            template_name=template_name,
        )
    try:
        external_id = send_template_message(
            phone_number,
            template_name,
            settings.WHATSAPP_TEMPLATE_LANGUAGE,
            appointment_template_parameters(appointment),
        )
    except WhatsAppAPIError as error:
        message.status = WhatsAppMessage.Status.FAILED
        message.error_code = error.code[:60]
        message.save(update_fields=("status", "error_code", "updated_at"))
        record_event(
            request,
            "whatsapp.message_failed",
            "whatsapp_message",
            message.pk,
            outcome="failure",
        )
        raise
    with transaction.atomic():
        message.status = WhatsAppMessage.Status.SENT
        message.external_id = external_id
        message.save(update_fields=("status", "external_id", "updated_at"))
        record_event(request, "whatsapp.message_sent", "whatsapp_message", message.pk)
    return message


def process_webhook_payload(payload):
    changed = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message_data in value.get("messages", []):
                external_id = message_data.get("id")
                sender = message_data.get("from")
                if not external_id or not sender:
                    continue
                phone_number = normalize_phone_number(sender)
                patient = _patient_for_phone(phone_number)
                if not WhatsAppMessage.objects.filter(external_id=external_id).exists():
                    WhatsAppMessage.objects.create(
                        patient=patient,
                        direction=WhatsAppMessage.Direction.INCOMING,
                        status=WhatsAppMessage.Status.RECEIVED,
                        phone_number=phone_number,
                        external_id=external_id,
                    )
                    changed += 1
                if _is_opt_out(message_data):
                    _revoke_consent(patient)
            for status_data in value.get("statuses", []):
                external_id = status_data.get("id")
                new_status = status_data.get("status")
                if not external_id or new_status not in {
                    "sent",
                    "delivered",
                    "read",
                    "failed",
                }:
                    continue
                message = WhatsAppMessage.objects.filter(external_id=external_id).first()
                if not message or message.direction != WhatsAppMessage.Direction.OUTGOING:
                    continue
                message.status = new_status
                error = (status_data.get("errors") or [{}])[0]
                message.error_code = str(error.get("code", ""))[:60]
                message.save(update_fields=("status", "error_code", "updated_at"))
                changed += 1
    return changed


def _patient_for_phone(phone_number):
    from patients.models import Patient

    digits = re.sub(r"\D", "", phone_number)
    candidates = Patient.objects.exclude(phone="").exclude(document_number__startswith="PAC-").only("id", "phone", "document_number")
    for patient in candidates:
        try:
            candidate_digits = re.sub(r"\D", "", normalize_phone_number(patient.phone))
        except ValueError:
            continue
        if candidate_digits == digits:
            return patient
    return None


def _is_opt_out(message_data):
    message_type = message_data.get("type")
    if message_type == "button":
        text = (message_data.get("button") or {}).get("text", "")
    elif message_type == "interactive":
        interactive = message_data.get("interactive") or {}
        text = (interactive.get("button_reply") or {}).get("title", "")
    elif message_type == "text":
        text = (message_data.get("text") or {}).get("body", "")
    else:
        text = ""
    return text.strip().casefold() in {"stop", "baja", "cancelar", "no recibir"}


def _revoke_consent(patient):
    if not patient or not has_current_consent(patient):
        return
    WhatsAppConsent.objects.create(
        patient=patient,
        consented=False,
        source="whatsapp_opt_out",
        recorded_by=None,
    )
