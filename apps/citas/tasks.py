from celery import shared_task
from django.utils import timezone
from .models import Cita, Recordatorio
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings

@shared_task
def send_appointment_reminders():
    """
    Tarea periódica para enviar recordatorios 24h antes de la cita.
    """
    now = timezone.now()
    tomorrow = now + timezone.timedelta(days=1)
    
    # Citas programadas para mañana que no han recibido recordatorio
    citas = Cita.objects.filter(
        fecha_hora__date=tomorrow.date(),
        estado='PRO',
        recordatorio_enviado=False
    )
    
    for cita in citas:
        try:
            # Enviar Email
            if cita.paciente.email:
                subject = f"Recordatorio de Cita - Clínica Niño Jesús"
                message = render_to_string('citas/email_recordatorio.html', {
                    'cita': cita,
                })
                
                send_mail(
                    subject,
                    "",
                    settings.EMAIL_HOST_USER,
                    [cita.paciente.email],
                    html_message=message
                )
                
                # Registrar recordatorio
                Recordatorio.objects.create(
                    cita=cita,
                    tipo='EMAIL',
                    estado='ENV',
                    enviado_en=now
                )
                
                cita.recordatorio_enviado = True
                cita.save()
                
        except Exception as e:
            print(f"Error enviando recordatorio para cita {cita.id}: {e}")
            Recordatorio.objects.create(
                cita=cita,
                tipo='EMAIL',
                estado='FAL'
            )
