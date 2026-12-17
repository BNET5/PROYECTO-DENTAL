from ai_integration.local_yolo import LocalYOLOProvider
from ai_integration.roboflow import RoboflowProvider


class RadiographEnsembleError(RuntimeError):
    pass


class RadiographEnsembleProvider:
    provider_name = "YOLO local + Roboflow Cloud"

    def __init__(self, local_provider=None, remote_provider=None):
        self.local_provider = local_provider or LocalYOLOProvider()
        self.remote_provider = remote_provider or RoboflowProvider()
        self.partial_error = ""

    @property
    def requires_external_consent(self):
        return bool(self.remote_provider.is_configured)

    @property
    def is_configured(self):
        return bool(self.local_provider.is_configured or self.remote_provider.is_configured)

    @property
    def model_id(self):
        local_id = self.local_provider.model_id if self.local_provider.is_configured else "no configurado"
        remote_id = self.remote_provider.model_id if self.remote_provider.is_configured else "no configurado"
        return f"YOLO={local_id}; Roboflow={remote_id}"[:160]

    def analyze_radiograph(self, radiograph):
        results = []
        failures = []
        completed = 0
        providers = (
            ("YOLO local", self.local_provider),
            ("Roboflow", self.remote_provider),
        )
        for label, provider in providers:
            if not provider.is_configured:
                failures.append(f"{label}: proveedor no configurado")
                continue
            try:
                predictions = provider.analyze_radiograph(radiograph)
            except Exception as error:
                failures.append(f"{label}: {error}")
                continue
            completed += 1
            for prediction in predictions:
                result = dict(prediction)
                result["provider"] = label
                results.append(result)

        self.partial_error = "; ".join(failures)[:80]
        if completed == 0:
            raise RadiographEnsembleError(
                self.partial_error or "Ningún proveedor pudo analizar la radiografía."
            )
        return results
