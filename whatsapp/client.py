import json
import urllib.error
import urllib.request

from whatsapp.configuration import WhatsAppConfiguration


class WhatsAppAPIError(RuntimeError):
    def __init__(self, message, code=""):
        super().__init__(message)
        self.code = str(code)


def send_template_message(recipient, template_name, language, parameters):
    config = WhatsAppConfiguration.from_settings()
    if not config.api_ready:
        raise WhatsAppAPIError(
            "WhatsApp no está configurado. Faltan credenciales o una plantilla aprobada de Meta."
        )
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient.lstrip("+"),
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": value} for value in parameters],
                }
            ],
        },
    }
    request = urllib.request.Request(
        f"https://graph.facebook.com/{config.api_version}/{config.phone_number_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {config.access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        try:
            error_body = json.loads(error.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            error_body = {}
        meta_error = error_body.get("error", {})
        message = meta_error.get("message", "Meta rechazó la solicitud.")
        code = meta_error.get("code", "")
        raise WhatsAppAPIError(
            f"Meta devolvió HTTP {error.code}"
            f"{f' (código {code})' if code else ''}: {message}",
            code=code or error.code,
        ) from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise WhatsAppAPIError(
            f"No se pudo conectar con Meta: {error.reason if hasattr(error, 'reason') else error}",
            code="network_error",
        ) from error
    messages = response_data.get("messages", [])
    if not messages or not messages[0].get("id"):
        raise WhatsAppAPIError("Meta respondió sin un identificador de mensaje.", code="invalid_response")
    return messages[0]["id"]
