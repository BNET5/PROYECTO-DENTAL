"""Small, read-only HL7 FHIR R5 facade over the records SADiR currently stores."""
import hmac
from datetime import timezone as datetime_timezone
from html import escape

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from appointments.models import Appointment
from audit.models import AuditEvent
from medical_records.models import MedicalRecord
from patients.permissions import visible_patients
from patients.models import Patient


FHIR = "http://hl7.org/fhir"
CONTENT_TYPE = "application/fhir+json; charset=utf-8"


def _json(resource, status=200):
    response = JsonResponse(resource, status=status, content_type=CONTENT_TYPE)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _authenticate(request):
    configured_token = settings.FHIR_API_BEARER_TOKEN
    configured_user = settings.FHIR_API_USER_ID
    header = request.headers.get("Authorization", "")
    token = header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    if not configured_token or not configured_user or not token:
        return None
    if not hmac.compare_digest(token.encode(), configured_token.encode()):
        return None
    User = get_user_model()
    try:
        user = User.objects.get(pk=configured_user, is_active=True)
    except (User.DoesNotExist, ValueError, TypeError):
        return None
    if not (user.is_superuser or user.role in {"administrator", "dentist"}):
        return None
    return user


def _audit(user, request, action, resource_type, resource_id=""):
    AuditEvent.objects.create(
        actor=user,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        outcome="success",
    )


def _patient_resource(patient):
    name = [{"family": patient.last_name, "given": patient.first_name.split()}]
    resource = {"resourceType": "Patient", "id": str(patient.pk), "active": patient.is_active, "name": name}
    if patient.birth_date:
        resource["birthDate"] = patient.birth_date.isoformat()
    if patient.phone:
        resource["telecom"] = [{"system": "phone", "value": patient.phone}]
    return resource


def _appointment_resource(appointment):
    status = {
        Appointment.Status.PENDING: "proposed",
        Appointment.Status.CONFIRMED: "booked",
        Appointment.Status.RESCHEDULED: "booked",
        Appointment.Status.CANCELLED: "cancelled",
        Appointment.Status.COMPLETED: "fulfilled",
        Appointment.Status.NO_SHOW: "noshow",
    }.get(appointment.status, "proposed")
    return {
        "resourceType": "Appointment",
        "id": str(appointment.pk),
        "status": status,
        "start": appointment.scheduled_at.isoformat(),
        "minutesDuration": appointment.duration_minutes,
        "description": appointment.reason,
        "participant": [
            {"actor": {"reference": f"Patient/{appointment.patient_id}"}, "status": "accepted"},
            {"actor": {"display": str(appointment.dentist)}, "status": "accepted"},
        ],
    }


def _composition_resource(record):
    patient = record.patient
    fields = (
        ("Antecedentes médicos", record.medical_history),
        ("Antecedentes odontológicos", record.dental_history),
        ("Alergias", record.allergies),
        ("Medicamentos", record.medications),
        ("Motivo de consulta", record.reason_for_visit),
        ("Problema actual", record.current_problem),
        ("Examen clínico", record.clinical_exam),
        ("Plan de tratamiento", record.treatment_plan),
        ("Observaciones", record.notes),
    )
    sections = []
    for title, value in fields:
        if value.strip():
            narrative = f'<div xmlns="http://www.w3.org/1999/xhtml"><p>{escape(value)}</p></div>'
            sections.append({"title": title, "text": {"status": "generated", "div": narrative}})
    return {
        "resourceType": "Composition",
        "id": str(record.pk),
        "status": "preliminary",
        "type": {"text": "Historia clínica odontológica"},
        "subject": {"reference": f"Patient/{patient.pk}"},
        "date": record.updated_at.astimezone(datetime_timezone.utc).isoformat(),
        "author": [{"display": str(record.updated_by)}],
        "title": "Historia clínica odontológica",
        "section": sections,
    }


def _bundle(request, resource_type, resources):
    entries = [{"fullUrl": f"{request.build_absolute_uri('/fhir/')}{resource_type}/{r['id']}", "resource": r} for r in resources]
    return {
        "resourceType": "Bundle",
        "type": "searchset",
        "timestamp": timezone.now().isoformat(),
        "total": len(entries),
        "entry": entries,
    }


@csrf_exempt
def fhir_api(request, resource_type="metadata", resource_id=None):
    if request.method != "GET":
        response = _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-supported", "diagnostics": "API de solo lectura."}]}, 405)
        response["Allow"] = "GET"
        return response
    if resource_type == "metadata":
        if not settings.FHIR_API_BEARER_TOKEN or not settings.FHIR_API_USER_ID:
            return _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "unavailable", "diagnostics": "FHIR API no configurada."}]}, 503)
        return _json({
            "resourceType": "CapabilityStatement", "status": "active", "date": timezone.now().isoformat(),
            "kind": "instance", "fhirVersion": "5.0.0", "format": ["application/fhir+json"],
            "rest": [{"mode": "server", "security": {"description": "Bearer token configurado por la clínica."},
                      "resource": [{"type": name, "interaction": [{"code": "read"}, {"code": "search-type"}]}
                                   for name in ("Patient", "Appointment", "Composition")]}],
        })
    user = _authenticate(request)
    if user is None:
        response = _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "security", "diagnostics": "Credenciales FHIR inválidas o API no configurada."}]}, 401)
        response["WWW-Authenticate"] = 'Bearer realm="SADiR FHIR"'
        return response
    patients = visible_patients(user)
    resource_types = {"Patient", "Appointment", "Composition"}
    if resource_type not in resource_types:
        return _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-supported"}]}, 404)
    if resource_type == "Patient":
        queryset = patients
        if resource_id:
            queryset = queryset.filter(pk=resource_id)
        if request.GET.get("_id"):
            queryset = queryset.filter(pk=request.GET["_id"])
        resources = [_patient_resource(item) for item in queryset[:100]]
        if resource_id and not resources:
            return _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found"}]}, 404)
        _audit(user, request, "fhir.read", "Patient", resource_id or "search")
        return _json(resources[0] if resource_id else _bundle(request, resource_type, resources))
    if resource_type == "Appointment":
        queryset = Appointment.objects.filter(patient__in=patients).select_related("patient", "dentist")
        patient_id = request.GET.get("patient")
        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)
        if resource_id:
            queryset = queryset.filter(pk=resource_id)
        if request.GET.get("_id"):
            queryset = queryset.filter(pk=request.GET["_id"])
        resources = [_appointment_resource(item) for item in queryset[:100]]
        if resource_id and not resources:
            return _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found"}]}, 404)
        _audit(user, request, "fhir.read", "Appointment", resource_id or "search")
        return _json(resources[0] if resource_id else _bundle(request, resource_type, resources))
    queryset = MedicalRecord.objects.filter(patient__in=patients).select_related("patient", "updated_by")
    patient_id = request.GET.get("patient")
    if patient_id:
        queryset = queryset.filter(patient_id=patient_id)
    if resource_id:
        queryset = queryset.filter(pk=resource_id)
    if request.GET.get("_id"):
        queryset = queryset.filter(pk=request.GET["_id"])
    resources = [_composition_resource(item) for item in queryset[:100]]
    if resource_id and not resources:
        return _json({"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "not-found"}]}, 404)
    _audit(user, request, "fhir.read", "Composition", resource_id or "search")
    return _json(resources[0] if resource_id else _bundle(request, resource_type, resources))
