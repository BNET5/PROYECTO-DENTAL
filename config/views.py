from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.contrib import messages
from django.http import HttpRequest
from django.shortcuts import render
from django.utils import timezone

from audit.services import record_event
from appointments.models import Appointment
from medical_records.models import MedicalRecord
from patients.permissions import visible_patients
from whatsapp.services import prepare_manual_reminder, upcoming_appointments_for


class SecureLoginView(LoginView):
    template_name = "registration/login.html"
    max_attempts = 5
    lockout_seconds = 15 * 60

    def dispatch(self, request: HttpRequest, *args, **kwargs):
        ip = request.META.get("REMOTE_ADDR", "unknown")
        username = request.POST.get("username", "").strip().casefold()[:150]
        self.cache_key = f"sadir-login:{ip}:{username}"
        locked = cache.get(self.cache_key, 0) >= self.max_attempts
        if locked:
            messages.error(request, "Cuenta bloqueada temporalmente por intentos fallidos.")
            if request.method == "POST":
                self.request = request
                return self.render_to_response(self.get_context_data())
        return super().dispatch(request, *args, **kwargs)

    def form_invalid(self, form):
        attempts = cache.get(self.cache_key, 0) + 1
        cache.set(self.cache_key, attempts, self.lockout_seconds)
        if attempts >= self.max_attempts:
            messages.error(
                self.request,
                "Demasiados intentos fallidos. Espera 15 minutos antes de volver a intentar.",
            )
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self.cache_key)
        return super().form_valid(form)


@login_required
def dashboard(request):
    record_event(request, "dashboard.viewed", "dashboard")
    visible_appointments = Appointment.objects.filter(patient__in=visible_patients(request.user))
    if request.user.role == "dentist":
        visible_appointments = visible_appointments.filter(dentist=request.user)
    today_appointments = visible_appointments.filter(
        scheduled_at__date=timezone.localdate()
    ).exclude(status=Appointment.Status.CANCELLED).select_related(
        "patient", "dentist"
    ).order_by("scheduled_at")[:6]
    upcoming_appointments = upcoming_appointments_for(request.user, days=7)
    for appointment in upcoming_appointments:
        appointment.manual_whatsapp_url, appointment.reminder_block_reason = (
            prepare_manual_reminder(appointment)
        )
        appointment.reminder_needs_consent = (
            appointment.reminder_block_reason == "Falta autorización del paciente."
        )
    context = {
        "patient_count": visible_patients(request.user).count(),
        "record_count": MedicalRecord.objects.filter(patient__in=visible_patients(request.user)).count()
        if request.user.role in {"administrator", "dentist"} or request.user.is_superuser
        else None,
        "today_appointments": today_appointments,
        "today_appointment_count": visible_appointments.filter(
            scheduled_at__date=timezone.localdate()
        ).exclude(status=Appointment.Status.CANCELLED).count(),
        "today": timezone.localdate(),
        "upcoming_appointments": upcoming_appointments,
        "upcoming_appointment_count": len(upcoming_appointments),
    }
    return render(request, "dashboard.html", context)


@login_required
def clinic_location(request):
    coordinates = "-16.4944599,-68.1746662"
    query = coordinates.replace(",", "%2C")
    return render(
        request,
        "clinic_location.html",
        {
            "map_link": f"https://www.google.com/maps/search/?api=1&query={query}",
            "map_embed": f"https://maps.google.com/maps?q={query}&z=17&output=embed",
            "clinic_zone": "24 Av. 16 de Julio",
            "coordinates": coordinates,
        },
    )
