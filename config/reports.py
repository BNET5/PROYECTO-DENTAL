import csv
from datetime import date
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from appointments.models import Appointment
from patients.permissions import roles_required, visible_patients
from radiographs.models import Radiograph
from treatments.models import Treatment

REPORT_ROLES = ("administrator", "dentist")


def _period(request):
    today = timezone.localdate()
    start_default = today.replace(day=1)
    try:
        start = date.fromisoformat(request.GET.get("from", ""))
        end = date.fromisoformat(request.GET.get("to", ""))
        if start > end or (end - start).days > 366:
            raise ValueError
    except ValueError:
        start, end = start_default, today
    return start, end


def _metrics(start, end, user):
    patients = visible_patients(user)
    appointments = Appointment.objects.filter(
        patient__in=patients, scheduled_at__date__range=(start, end)
    )
    if user.role == "dentist":
        appointments = appointments.filter(dentist=user)
    appointment_rows = list(
        appointments.values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )
    appointment_counts = {row["status"]: row["total"] for row in appointment_rows}
    completed = appointment_counts.get(Appointment.Status.COMPLETED, 0)
    no_show = appointment_counts.get(Appointment.Status.NO_SHOW, 0)
    eligible = completed + no_show
    attendance_rate = round(completed * 100 / eligible, 1) if eligible else 0

    treatment_rows = list(
        Treatment.objects.filter(patient__in=patients, treatment_date__range=(start, end))
        .values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )
    treatment_counts = {row["status"]: row["total"] for row in treatment_rows}
    completed_cost = (
        Treatment.objects.filter(
            patient__in=patients,
            treatment_date__range=(start, end),
            status=Treatment.Status.COMPLETED,
        ).aggregate(total=Sum("cost"))["total"]
        or Decimal("0.00")
    )

    radiograph_rows = list(
        Radiograph.objects.filter(
            patient__in=patients, is_archived=False, uploaded_at__date__range=(start, end)
        )
        .values("analysis_status")
        .annotate(total=Count("id"))
        .order_by("analysis_status")
    )
    radiograph_counts = {row["analysis_status"]: row["total"] for row in radiograph_rows}
    return {
        "active_patients": patients.count(),
        "new_patients": patients.filter(created_at__date__range=(start, end)).count(),
        "appointments": appointment_counts,
        "appointment_total": sum(appointment_counts.values()),
        "attendance_rate": attendance_rate,
        "treatments": treatment_counts,
        "treatment_total": sum(treatment_counts.values()),
        "completed_treatment_cost": completed_cost,
        "radiographs": radiograph_counts,
        "radiograph_total": sum(radiograph_counts.values()),
    }


@login_required
@roles_required(*REPORT_ROLES)
def report_dashboard(request):
    start, end = _period(request)
    metrics = _metrics(start, end, request.user)
    metrics["appointment_rows"] = [
        (label, metrics["appointments"].get(code, 0))
        for code, label in Appointment.Status.choices
    ]
    metrics["treatment_rows"] = [
        (label, metrics["treatments"].get(code, 0))
        for code, label in Treatment.Status.choices
    ]
    metrics["radiograph_rows"] = [
        (label, metrics["radiographs"].get(code, 0))
        for code, label in Radiograph.AnalysisStatus.choices
    ]
    return render(
        request,
        "reports/dashboard.html",
        {"start": start, "end": end, "metrics": metrics},
    )


@login_required
@roles_required(*REPORT_ROLES)
def report_csv(request):
    start, end = _period(request)
    metrics = _metrics(start, end, request.user)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.write("\ufeff")
    response["Content-Disposition"] = (
        f'attachment; filename="sadir_kpi_{start.isoformat()}_{end.isoformat()}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(("Indicador", "Valor"))
    writer.writerow(("Desde", start.isoformat()))
    writer.writerow(("Hasta", end.isoformat()))
    writer.writerow(("Pacientes activos", metrics["active_patients"]))
    writer.writerow(("Pacientes nuevos", metrics["new_patients"]))
    writer.writerow(("Citas", metrics["appointment_total"]))
    writer.writerow(("Asistencia confirmada (%)", metrics["attendance_rate"]))
    writer.writerow(("Tratamientos", metrics["treatment_total"]))
    writer.writerow(("Costo de tratamientos completados (Bs)", metrics["completed_treatment_cost"]))
    writer.writerow(("Radiografías", metrics["radiograph_total"]))
    writer.writerow(("Análisis recibidos", metrics["radiographs"].get(Radiograph.AnalysisStatus.COMPLETED, 0)))
    return response
