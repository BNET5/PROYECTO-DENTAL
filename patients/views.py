from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from patients.forms import PatientForm
from patients.models import Patient
from patients.permissions import roles_required, visible_patients
from whatsapp.services import has_current_consent, latest_consent

PATIENT_ROLES = ("administrator", "dentist", "receptionist")


@login_required
@roles_required(*PATIENT_ROLES)
def patient_list(request):
    query = request.GET.get("q", "").strip()
    patients = visible_patients(request.user)
    if query:
        patients = patients.filter(
            models_q_first_name(query)
        )
    return render(request, "patients/patient_list.html", {"patients": patients, "query": query})


def models_q_first_name(query):
    from django.db.models import Q

    return Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(
        document_number__icontains=query
    ) | Q(phone__icontains=query)


@login_required
@roles_required(*PATIENT_ROLES)
def patient_create(request):
    if request.method == "POST":
        form = PatientForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                patient = form.save(commit=False)
                patient.created_by = request.user
                patient.save()
                if request.user.role == "dentist":
                    patient.assigned_dentists.add(request.user)
                record_event(request, "patient.created", "patient", patient.pk)
            messages.success(request, "Paciente registrado.")
            return redirect("patient_detail", pk=patient.pk)
    else:
        form = PatientForm()
    return render(request, "patients/patient_form.html", {"form": form})


@login_required
@roles_required(*PATIENT_ROLES)
def patient_detail(request, pk):
    patient = get_object_or_404(visible_patients(request.user), pk=pk)
    record_event(request, "patient.viewed", "patient", patient.pk)
    return render(
        request,
        "patients/patient_detail.html",
        {
            "patient": patient,
            "whatsapp_consent": latest_consent(patient),
            "has_whatsapp_consent": has_current_consent(patient),
        },
    )


@login_required
@roles_required(*PATIENT_ROLES)
def patient_edit(request, pk):
    patient = get_object_or_404(visible_patients(request.user), pk=pk)
    if request.method == "POST":
        form = PatientForm(request.POST, instance=patient)
        if form.is_valid():
            with transaction.atomic():
                form.save()
                record_event(request, "patient.updated", "patient", patient.pk)
            messages.success(request, "Datos del paciente actualizados.")
            return redirect("patient_detail", pk=patient.pk)
    else:
        form = PatientForm(instance=patient)
    return render(request, "patients/patient_form.html", {"form": form, "patient": patient})
