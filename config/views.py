from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from audit.services import record_event
from appointments.models import Appointment
from medical_records.models import MedicalRecord
from patients.models import Patient


@login_required
def dashboard(request):
    record_event(request, "dashboard.viewed", "dashboard")
    today_appointments = Appointment.objects.filter(
        scheduled_at__date=timezone.localdate()
    ).exclude(status=Appointment.Status.CANCELLED).select_related(
        "patient", "dentist"
    ).order_by("scheduled_at")[:6]
    context = {
        "patient_count": Patient.objects.filter(is_active=True).count(),
        "record_count": MedicalRecord.objects.count()
        if request.user.role in {"administrator", "dentist"} or request.user.is_superuser
        else None,
        "today_appointments": today_appointments,
        "today_appointment_count": Appointment.objects.filter(
            scheduled_at__date=timezone.localdate()
        ).exclude(status=Appointment.Status.CANCELLED).count(),
        "today": timezone.localdate(),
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
