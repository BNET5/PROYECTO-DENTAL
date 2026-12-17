from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from patients.models import Patient
from patients.permissions import roles_required
from whatsapp.forms import WhatsAppConsentForm
from whatsapp.models import WhatsAppConsent
from whatsapp.services import prepare_manual_reminder, upcoming_appointments_for

WHATSAPP_ROLES = ("administrator", "dentist", "receptionist")


@login_required
@roles_required(*WHATSAPP_ROLES)
def whatsapp_dashboard(request):
    appointments = upcoming_appointments_for(request.user, days=14)
    for appointment in appointments:
        appointment.manual_whatsapp_url, appointment.reminder_block_reason = (
            prepare_manual_reminder(appointment)
        )
        appointment.reminder_needs_consent = (
            appointment.reminder_block_reason == "Falta autorización del paciente."
        )
    return render(
        request,
        "whatsapp/dashboard.html",
        {"upcoming_appointments": appointments},
    )


@login_required
@roles_required(*WHATSAPP_ROLES)
def record_whatsapp_consent(request, patient_pk):
    if request.method != "POST":
        return HttpResponseBadRequest("La actualización de autorización requiere POST.")
    patient = get_object_or_404(Patient, pk=patient_pk, is_active=True)
    action = request.POST.get("action")
    if action == "grant":
        form = WhatsAppConsentForm(request.POST)
        if not form.is_valid():
            messages.error(
                request,
                "Confirma que el paciente autorizó recibir recordatorios antes de registrarlo.",
            )
            return redirect("patient_detail", pk=patient.pk)
        if not patient.phone:
            messages.error(request, "Registra el celular del paciente antes de su autorización.")
            return redirect("patient_detail", pk=patient.pk)
        with transaction.atomic():
            WhatsAppConsent.objects.create(
                patient=patient,
                consented=True,
                recorded_by=request.user,
                source="clinic_recorded",
            )
            record_event(request, "whatsapp.consent_granted", "patient", patient.pk)
        messages.success(request, "Autorización para recordatorios registrada.")
    elif action == "revoke":
        with transaction.atomic():
            WhatsAppConsent.objects.create(
                patient=patient,
                consented=False,
                recorded_by=request.user,
                source="clinic_revoked",
            )
            record_event(request, "whatsapp.consent_revoked", "patient", patient.pk)
        messages.success(request, "Autorización para recordatorios revocada.")
    else:
        return HttpResponseBadRequest("Acción de autorización no válida.")
    return redirect("patient_detail", pk=patient.pk)
