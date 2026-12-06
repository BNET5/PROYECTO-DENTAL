from django import forms
from django.utils import timezone

from appointments.models import Appointment
from whatsapp.configuration import normalize_phone_number
from whatsapp.services import has_current_consent


class SendAppointmentReminderForm(forms.Form):
    appointment = forms.ModelChoiceField(
        label="Cita",
        queryset=Appointment.objects.none(),
        empty_label="Selecciona una cita con consentimiento vigente",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        eligible = []
        appointments = Appointment.objects.filter(
            scheduled_at__gte=timezone.now(),
        ).exclude(status__in=(Appointment.Status.CANCELLED, Appointment.Status.COMPLETED)).select_related(
            "patient", "dentist"
        )
        for appointment in appointments:
            if (
                appointment.patient.phone
                and has_current_consent(appointment.patient)
            ):
                try:
                    normalize_phone_number(appointment.patient.phone)
                except ValueError:
                    continue
                eligible.append(appointment.pk)
        self.fields["appointment"].queryset = appointments.filter(pk__in=eligible)


class WhatsAppConsentForm(forms.Form):
    confirm_consent = forms.BooleanField(
        required=True,
        label="Confirmo que el paciente autorizó recibir mensajes administrativos por WhatsApp.",
    )
