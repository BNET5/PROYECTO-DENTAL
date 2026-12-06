from abc import ABC, abstractmethod


class ProviderNotConfigured(RuntimeError):
    pass


class DentalAIProvider(ABC):
    provider_name = "unknown"

    def _not_configured(self):
        raise ProviderNotConfigured(
            f"{self.provider_name} no está configurado. Se requiere documentación oficial, "
            "evaluación de privacidad y credenciales autorizadas."
        )

    @abstractmethod
    def validate_connection(self):
        raise NotImplementedError

    @abstractmethod
    def submit_radiograph(self, radiograph, *, external_reference):
        raise NotImplementedError

    @abstractmethod
    def get_analysis_status(self, external_id):
        raise NotImplementedError

    @abstractmethod
    def get_analysis_result(self, external_id):
        raise NotImplementedError

    @abstractmethod
    def handle_webhook(self, payload, headers):
        raise NotImplementedError


class _UnconfiguredProvider(DentalAIProvider):
    def validate_connection(self):
        self._not_configured()

    def submit_radiograph(self, radiograph, *, external_reference):
        self._not_configured()

    def get_analysis_status(self, external_id):
        self._not_configured()

    def get_analysis_result(self, external_id):
        self._not_configured()

    def handle_webhook(self, payload, headers):
        self._not_configured()


class MedecroProvider(_UnconfiguredProvider):
    provider_name = "Medecro AI"


class PearlProvider(_UnconfiguredProvider):
    provider_name = "Pearl Second Opinion"


class VideaProvider(_UnconfiguredProvider):
    provider_name = "VideaHealth / VideaAI"
