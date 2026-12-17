import re
from datetime import timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from appointments.models import Appointment
from patients.permissions import visible_patients


def latest_consent(patient):
    return patient.whatsapp_consents.order_by("-recorded_at", "-pk").first()


def has_current_consent(patient):
    consent = latest_consent(patient)
    return bool(consent and consent.consented)


def upcoming_appointments_for(user, *, days=7):
    now = timezone.now()
    appointments = Appointment.objects.filter(
        patient__in=visible_patients(user),
        scheduled_at__gte=now,
        scheduled_at__lte=now + timedelta(days=days),
        status__in=(
            Appointment.Status.PENDING,
            Appointment.Status.CONFIRMED,
            Appointment.Status.RESCHEDULED,
        ),
    )
    if user.role == "dentist":
        appointments = appointments.filter(dentist=user)
    return list(appointments.select_related("patient", "dentist").order_by("scheduled_at"))


def _normalize_phone(value):
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 8:
        digits = f"591{digits}"
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        raise ValueError("El teléfono no tiene un formato válido.")
    return digits


def prepare_manual_reminder(appointment):
    patient = appointment.patient
    if patient.document_number.startswith(("PAC-", "SADIR-DEMO-")):
        return None, "Paciente de demostración: no contactar."

    consent = latest_consent(patient)
    if not consent or not consent.consented:
        return None, "Falta autorización del paciente."
    if not patient.phone:
        return None, "Falta registrar el celular."
    try:
        phone = _normalize_phone(patient.phone)
    except ValueError:
        return None, "El celular registrado no es válido."

    local_time = appointment.scheduled_at.astimezone(ZoneInfo(settings.TIME_ZONE))
    message = (
        f"Hola {patient.first_name}, te recordamos tu próxima cita en la "
        f"Clínica Odontológica Niño Jesús el {local_time:%d/%m/%Y} "
        f"a las {local_time:%H:%M}. Por favor, responde a este mensaje "
        "para confirmar tu asistencia. ¡Te esperamos!"
    )
    return f"https://wa.me/{phone}?{urlencode({'text': message})}", ""
