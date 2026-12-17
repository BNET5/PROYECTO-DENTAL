from django.conf import settings

from ai_integration.local_yolo import LocalYOLOProvider
from ai_integration.radiograph_ensemble import RadiographEnsembleProvider
from ai_integration.roboflow import RoboflowProvider


def get_radiograph_provider():
    if settings.RADIOGRAPH_AI_PROVIDER == "roboflow":
        provider = RoboflowProvider()
        provider.requires_external_consent = True
        return provider
    if settings.RADIOGRAPH_AI_PROVIDER == "ensemble":
        return RadiographEnsembleProvider()
    return LocalYOLOProvider()
