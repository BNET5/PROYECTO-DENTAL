from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from patients.permissions import roles_required, visible_patients
from radiographs.models import AITransferConsent


@login_required
@roles_required("administrator", "dentist")
def ai_transfer_consent(request, patient_pk):
    patient = get_object_or_404(visible_patients(request.user), pk=patient_pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if request.POST.get("confirm_documented_consent") != "on":
            messages.error(request, "Confirma que la decisión del paciente está documentada antes de registrarla.")
        elif action not in {AITransferConsent.Action.GRANT, AITransferConsent.Action.REVOKE}:
            messages.error(request, "La acción solicitada no es válida.")
        else:
            AITransferConsent.objects.create(patient=patient, action=action, recorded_by=request.user)
            record_event(
                request,
                "ai_transfer_consent.granted" if action == AITransferConsent.Action.GRANT else "ai_transfer_consent.revoked",
                "patient",
                patient.pk,
            )
            messages.success(request, "Se registró la autorización." if action == AITransferConsent.Action.GRANT else "Se registró la revocación; no se iniciarán nuevos envíos externos.")
            return redirect("ai_transfer_consent", patient_pk=patient.pk)
    latest = AITransferConsent.objects.filter(patient=patient).first()
    return render(request, "radiographs/ai_transfer_consent.html", {"patient": patient, "latest_consent": latest})
