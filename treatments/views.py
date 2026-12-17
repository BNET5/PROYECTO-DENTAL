from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from patients.models import Patient
from patients.permissions import roles_required, visible_patients
from treatments.forms import TreatmentForm
from treatments.models import Treatment

CLINICAL_ROLES = ("administrator", "dentist")


@login_required
@roles_required(*CLINICAL_ROLES)
def treatment_list(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    treatments = Treatment.objects.filter(patient=patient).select_related("professional")
    record_event(request, "treatment.list_viewed", "patient", patient.pk)
    return render(
        request,
        "treatments/treatment_list.html",
        {"patient": patient, "treatments": treatments},
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def treatment_create(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    if request.method == "POST":
        form = TreatmentForm(request.POST, patient=patient)
        if form.is_valid():
            with transaction.atomic():
                treatment = form.save(commit=False)
                treatment.professional = request.user
                treatment.save()
                record_event(request, "treatment.created", "treatment", treatment.pk)
            messages.success(request, "Tratamiento registrado.")
            return redirect("treatment_list", patient_pk=patient.pk)
    else:
        form = TreatmentForm(patient=patient)
    return render(
        request,
        "treatments/treatment_form.html",
        {"patient": patient, "form": form},
    )
