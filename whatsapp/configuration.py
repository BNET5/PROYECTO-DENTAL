import re
from dataclasses import dataclass

from django.conf import settings


@dataclass(frozen=True)
class WhatsAppConfiguration:
    api_version: str
    phone_number_id: str
    access_token: str
    app_secret: str
    verify_token: str
    appointment_template: str
    template_language: str

    @classmethod
    def from_settings(cls):
        return cls(
            api_version=settings.WHATSAPP_API_VERSION,
            phone_number_id=settings.WHATSAPP_PHONE_NUMBER_ID,
            access_token=settings.WHATSAPP_ACCESS_TOKEN,
            app_secret=settings.WHATSAPP_APP_SECRET,
            verify_token=settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN,
            appointment_template=settings.WHATSAPP_APPOINTMENT_TEMPLATE,
            template_language=settings.WHATSAPP_TEMPLATE_LANGUAGE,
        )

    @property
    def api_ready(self):
        return bool(
            re.fullmatch(r"v\d+\.\d+", self.api_version)
            and self.phone_number_id
            and self.access_token
            and self.appointment_template
        )

    @property
    def webhook_ready(self):
        return bool(self.app_secret and self.verify_token)


def normalize_phone_number(value):
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 8:
        digits = f"591{digits}"
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        raise ValueError("El teléfono no tiene un formato internacional válido.")
    return f"+{digits}"
