from datetime import timedelta
from types import SimpleNamespace

from django.core.management import BaseCommand
from django.core.management.base import CommandError
from django.utils import timezone

from appointments.models import Appointment
from whatsapp.client import WhatsAppAPIError
from whatsapp.configuration import WhatsAppConfiguration
from whatsapp.services import has_current_consent, send_appointment_reminder


class Command(BaseCommand):
    help = "Envía recordatorios consentidos para citas dentro de las próximas 24 horas."

    def handle(self, *args, **options):
        if not WhatsAppConfiguration.from_settings().api_ready:
            raise CommandError("WhatsApp no está configurado; no se enviaron recordatorios.")

        now = timezone.now()
        appointments = Appointment.objects.filter(
            scheduled_at__gte=now,
            scheduled_at__lte=now + timedelta(hours=24),
            status__in=(
                Appointment.Status.PENDING,
                Appointment.Status.CONFIRMED,
                Appointment.Status.RESCHEDULED,
            ),
        ).select_related("patient", "created_by")

        sent = skipped = failed = 0
        for appointment in appointments.iterator():
            if not has_current_consent(appointment.patient):
                skipped += 1
                continue
            request = SimpleNamespace(user=appointment.created_by)
            try:
                send_appointment_reminder(request, appointment)
            except WhatsAppAPIError as error:
                failed += 1
                self.stderr.write(
                    f"Cita {appointment.pk}: no se pudo enviar el recordatorio ({error.code or 'error'})."
                )
            else:
                sent += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Recordatorios procesados: {sent} enviados, {skipped} sin consentimiento, {failed} errores."
            )
        )
