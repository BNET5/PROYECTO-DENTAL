from django.utils import timezone
from django.db import transaction

try:
    from celery import shared_task
except ImportError:  # Local development can run without Redis/Celery installed.
    def shared_task(function):
        function.delay = lambda *args, **kwargs: function(*args, **kwargs)
        return function

from ai_integration.local_yolo import LocalYOLOError
from ai_integration.radiograph_ensemble import RadiographEnsembleError
from ai_integration.radiograph_provider import get_radiograph_provider
from ai_integration.roboflow import RoboflowInferenceError
from audit.services import record_event
from radiographs.integrity import record_analysis
from radiographs.models import AITransferConsent, Radiograph


@shared_task
def analyze_radiograph_task(radiograph_id):
    radiograph = Radiograph.objects.select_related("patient").filter(
        pk=radiograph_id, is_archived=False, patient__is_active=True
    ).first()
    if not radiograph or radiograph.analysis_status != Radiograph.AnalysisStatus.PROCESSING:
        return "ignored"

    provider = get_radiograph_provider()
    if provider.requires_external_consent:
        consent = AITransferConsent.objects.filter(patient=radiograph.patient).first()
        if not consent or consent.action != AITransferConsent.Action.GRANT:
            radiograph.analysis_status = Radiograph.AnalysisStatus.ERROR
            radiograph.analysis_error = "Consentimiento externo no vigente."
            radiograph.save(update_fields=("analysis_status", "analysis_error"))
            record_event(None, "radiograph.ai_analysis_blocked_no_consent", "radiograph", radiograph.pk, outcome="failure")
            return "blocked_no_consent"
        record_event(None, "radiograph.ai_external_transfer", "radiograph", radiograph.pk)
    try:
        predictions = provider.analyze_radiograph(radiograph)
    except (LocalYOLOError, RoboflowInferenceError, RadiographEnsembleError, OSError, ValueError) as error:
        radiograph.analysis_status = Radiograph.AnalysisStatus.ERROR
        radiograph.analysis_error = str(error)[:80]
        radiograph.save(update_fields=("analysis_status", "analysis_error"))
        record_event(
            None,
            "radiograph.ai_analysis_failed",
            "radiograph",
            radiograph.pk,
            outcome="failure",
        )
        return "error"

    radiograph.analysis_status = Radiograph.AnalysisStatus.COMPLETED
    radiograph.analysis_predictions = predictions
    radiograph.analyzed_at = timezone.now()
    radiograph.analysis_error = getattr(provider, "partial_error", "")[:80]
    with transaction.atomic():
        radiograph.save(
            update_fields=(
                "analysis_status",
                "analysis_predictions",
                "analysis_error",
                "analyzed_at",
            )
        )
        record_analysis(radiograph)
        record_event(None, "radiograph.ai_analysis_completed", "radiograph", radiograph.pk)
    return "completed"
