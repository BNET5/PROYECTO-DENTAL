from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from medical_records.forms import MedicalRecordForm
from medical_records.models import CLINICAL_FIELDS, MedicalRecord, MedicalRecordVersion
from patients.models import Patient
from patients.permissions import roles_required, visible_patients

CLINICAL_ROLES = ("administrator", "dentist")


@login_required
@roles_required(*CLINICAL_ROLES)
def record_detail(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    record = MedicalRecord.objects.filter(patient=patient).first()
    record_event(request, "medical_record.viewed", "medical_record", record.pk if record else patient.pk)
    return render(
        request,
        "medical_records/record_detail.html",
        {"patient": patient, "record": record, "versions": record.versions.all() if record else []},
    )


@login_required
@roles_required(*CLINICAL_ROLES)
def record_edit(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    record = MedicalRecord.objects.filter(patient=patient).first()
    original_snapshot = (
        {field: getattr(record, field) for field in CLINICAL_FIELDS.names} if record else None
    )
    if request.method == "POST":
        form = MedicalRecordForm(request.POST, instance=record)
        if form.is_valid():
            with transaction.atomic():
                if record:
                    MedicalRecordVersion.objects.create(
                        record=record,
                        changed_by=request.user,
                        snapshot=original_snapshot,
                    )
                else:
                    record = form.save(commit=False)
                    record.patient = patient
                    record.created_by = request.user
                record = form.save(commit=False)
                record.patient = patient
                record.updated_by = request.user
                record.save()
                record_event(request, "medical_record.saved", "medical_record", record.pk)
            messages.success(request, "Historia clínica guardada.")
            return redirect("record_detail", patient_pk=patient.pk)
    else:
        form = MedicalRecordForm(instance=record)
    return render(
        request,
        "medical_records/record_form.html",
        {"patient": patient, "form": form, "is_edit": record is not None},
    )
