from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseNotAllowed
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from odontograms.assistant import build_assistance
from odontograms.constants import FDI_TEETH
from odontograms.forms import OdontogramFindingForm
from odontograms.models import OdontogramFinding
from patients.models import Patient
from patients.permissions import roles_required, visible_patients

CLINICAL_ROLES = ("administrator", "dentist")


@login_required
@roles_required(*CLINICAL_ROLES)
def odontogram_detail(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    findings = OdontogramFinding.objects.filter(patient=patient).select_related("recorded_by")
    latest_by_tooth = {}
    for finding in findings:
        latest_by_tooth.setdefault(finding.tooth_number, finding)

    def chart_row(label, quadrant, reverse=False):
        numbers = [
            tooth_number
            for tooth_number, _ in FDI_TEETH
            if int(tooth_number[0]) == quadrant
        ]
        if reverse:
            numbers.reverse()
        return {
            "label": label,
            "teeth": [
                {
                    "number": number,
                    "has_finding": number in latest_by_tooth,
                    "latest_finding": latest_by_tooth.get(number),
                }
                for number in numbers
            ],
        }

    permanent_rows = (
        chart_row("Superior · lado derecho", 1, reverse=True),
        chart_row("Superior · lado izquierdo", 2),
        chart_row("Inferior · lado derecho", 4, reverse=True),
        chart_row("Inferior · lado izquierdo", 3),
    )
    primary_rows = (
        chart_row("Superior · lado derecho", 5, reverse=True),
        chart_row("Superior · lado izquierdo", 6),
        chart_row("Inferior · lado derecho", 8, reverse=True),
        chart_row("Inferior · lado izquierdo", 7),
    )
    record_event(request, "odontogram.viewed", "patient", patient.pk)
    return render(
        request,
        "odontograms/odontogram_detail.html",
        {
            "patient": patient,
            "findings": findings,
            "permanent_rows": permanent_rows,
            "primary_rows": primary_rows,
        },
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def finding_create(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    if request.method == "POST":
        form = OdontogramFindingForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                finding = form.save(commit=False)
                finding.patient = patient
                finding.recorded_by = request.user
                finding.save()
                record_event(request, "odontogram.finding_created", "odontogram_finding", finding.pk)
            messages.success(request, "Hallazgo odontológico registrado.")
            return redirect("odontogram_detail", patient_pk=patient.pk)
    else:
        selected_tooth = request.GET.get("tooth", "")
        valid_teeth = {number for number, _ in FDI_TEETH}
        form = OdontogramFindingForm(
            initial={"tooth_number": selected_tooth}
            if selected_tooth in valid_teeth
            else None
        )
    return render(
        request,
        "odontograms/finding_form.html",
        {"patient": patient, "form": form},
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def odontogram_assistant(request, patient_pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    try:
        guidance = build_assistance(
            request.POST.get("tooth_number", ""),
            request.POST.get("topic", ""),
        )
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    record_event(request, "odontogram.assistance_requested", "patient", patient.pk)
    return JsonResponse(guidance)
