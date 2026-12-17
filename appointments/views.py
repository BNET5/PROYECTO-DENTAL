import calendar
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from appointments.forms import AppointmentForm
from appointments.models import Appointment
from audit.services import record_event
from patients.permissions import roles_required

APPOINTMENT_ROLES = ("administrator", "dentist", "receptionist")
MONTH_NAMES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
WEEKDAYS = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")


@login_required
@roles_required(*APPOINTMENT_ROLES)
def appointment_list(request):
    today = timezone.localdate()
    year, month = _requested_month(request.GET.get("month"), today)
    month_start = today.replace(year=year, month=month, day=1)
    next_month = (
        month_start.replace(year=year + 1, month=1)
        if month == 12
        else month_start.replace(month=month + 1)
    )
    previous_month = (
        month_start.replace(year=year - 1, month=12)
        if month == 1
        else month_start.replace(month=month - 1)
    )
    selected_date = _requested_date(
        request.GET.get("date"),
        month_start,
        today,
    )

    appointments = Appointment.objects.select_related("patient", "dentist")
    if request.user.role == "dentist":
        appointments = appointments.filter(dentist=request.user, patient__assigned_dentists=request.user)
    month_appointments = list(
        appointments
        .filter(scheduled_at__date__gte=month_start, scheduled_at__date__lt=next_month)
        .exclude(status=Appointment.Status.CANCELLED)
        .order_by("scheduled_at")
    )
    appointments_by_date = {}
    for appointment in month_appointments:
        local_date = timezone.localtime(appointment.scheduled_at).date()
        appointments_by_date.setdefault(local_date, []).append(appointment)

    weeks = []
    for week_dates in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month):
        weeks.append(
            [
                {
                    "date": day,
                    "date_iso": day.isoformat(),
                    "in_month": day.month == month,
                    "is_today": day == today,
                    "is_selected": day == selected_date,
                    "appointments": appointments_by_date.get(day, []),
                }
                for day in week_dates
            ]
        )

    selected_appointments = appointments_by_date.get(selected_date, [])
    return render(
        request,
        "appointments/appointment_list.html",
        {
            "weeks": weeks,
            "weekdays": WEEKDAYS,
            "selected_date": selected_date,
            "selected_date_label": (
                f"{selected_date.day} de {MONTH_NAMES[selected_date.month - 1]} "
                f"de {selected_date.year}"
            ),
            "month_label": f"{MONTH_NAMES[month - 1].capitalize()} {year}",
            "month_param": month_start.strftime("%Y-%m"),
            "previous_month_param": previous_month.strftime("%Y-%m"),
            "next_month_param": next_month.strftime("%Y-%m"),
            "today_month_param": today.strftime("%Y-%m"),
            "today_iso": today.isoformat(),
            "selected_appointments": selected_appointments,
            "month_appointment_count": len(month_appointments),
            "day_appointment_count": len(selected_appointments),
            "today_appointment_count": appointments.filter(scheduled_at__date=today)
            .exclude(status=Appointment.Status.CANCELLED)
            .count(),
        },
    )


def _requested_month(value, today):
    try:
        parsed = datetime.strptime(value or "", "%Y-%m").date()
    except ValueError:
        return today.year, today.month
    return parsed.year, parsed.month


def _requested_date(value, month_start, today):
    try:
        selected_date = datetime.strptime(value or "", "%Y-%m-%d").date()
    except ValueError:
        selected_date = today if month_start.year == today.year and month_start.month == today.month else month_start
    if selected_date.year != month_start.year or selected_date.month != month_start.month:
        return month_start
    return selected_date


@login_required
@roles_required(*APPOINTMENT_ROLES)
def appointment_create(request):
    if request.method == "POST":
        form = AppointmentForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                appointment = form.save(commit=False)
                appointment.created_by = request.user
                appointment.save()
                _assign_dentist_to_patient(request, appointment.patient, appointment.dentist)
                record_event(request, "appointment.created", "appointment", appointment.pk)
            messages.success(request, "Cita registrada.")
            return redirect("appointment_list")
    else:
        form = AppointmentForm(initial=_appointment_initial(request.GET.get("date")), user=request.user)
    return render(request, "appointments/appointment_form.html", {"form": form})


@login_required
@roles_required(*APPOINTMENT_ROLES)
def appointment_edit(request, pk):
    appointments = Appointment.objects.select_related("patient", "dentist")
    if request.user.role == "dentist":
        appointments = appointments.filter(dentist=request.user, patient__assigned_dentists=request.user)
    appointment = get_object_or_404(appointments, pk=pk)
    if request.method == "POST":
        form = AppointmentForm(request.POST, instance=appointment, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                _assign_dentist_to_patient(request, updated.patient, updated.dentist)
                record_event(
                    request,
                    "appointment.updated",
                    "appointment",
                    updated.pk,
                )
            messages.success(request, "Cita actualizada.")
            return redirect("appointment_list")
    else:
        form = AppointmentForm(instance=appointment, user=request.user)
    return render(
        request,
        "appointments/appointment_form.html",
        {"form": form, "appointment": appointment},
    )


def _appointment_initial(value):
    try:
        selected_date = datetime.strptime(value or "", "%Y-%m-%d").date()
    except ValueError:
        return {}
    return {"scheduled_at": f"{selected_date.isoformat()}T09:00"}


def _assign_dentist_to_patient(request, patient, dentist):
    if not patient.assigned_dentists.filter(pk=dentist.pk).exists():
        patient.assigned_dentists.add(dentist)
        record_event(request, "patient.dentist_assigned", "patient", patient.pk)
