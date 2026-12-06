from django.utils import timezone
from django.db import transaction

try:
    from celery import shared_task
except ImportError:  # Local development can run without Redis/Celery installed.
    def shared_task(function):
        function.delay = lambda *args, **kwargs: function(*args, **kwargs)
        return function

from ai_integration.roboflow import RoboflowInferenceError, RoboflowProvider
from audit.services import record_event
from radiographs.integrity import record_analysis
from radiographs.models import Radiograph


@shared_task
def analyze_radiograph_task(radiograph_id):
    radiograph = Radiograph.objects.select_related("patient").filter(pk=radiograph_id).first()
    if not radiograph or radiograph.analysis_status != Radiograph.AnalysisStatus.PROCESSING:
        return "ignored"

    provider = RoboflowProvider()
    try:
        predictions = provider.analyze_radiograph(radiograph)
    except (RoboflowInferenceError, OSError, ValueError) as error:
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
    radiograph.analysis_error = ""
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
