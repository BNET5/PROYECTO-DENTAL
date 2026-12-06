import json
import urllib.error
import urllib.request

from django.conf import settings


ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
REPORT_SECTIONS = (
    "descripcion_radiografica",
    "hallazgos_patologicos",
    "diagnostico_presuntivo",
    "plan_de_tratamiento",
    "observaciones",
)


class AnthropicReportError(RuntimeError):
    pass


class AnthropicReportProvider:
    @property
    def is_configured(self):
        return bool(settings.ANTHROPIC_API_KEY.strip())

    def generate_clinical_text(self, radiograph):
        if not self.is_configured:
            raise AnthropicReportError("Claude no está configurado.")

        findings = []
        for prediction in radiograph.analysis_predictions:
            findings.append(
                {
                    "clase_reportada_por_el_modelo": prediction["class"],
                    "confianza_del_modelo_porcentaje": round(
                        prediction["confidence"] * 100, 1
                    ),
                }
            )

        prompt_data = {
            "tipo_de_radiografia": radiograph.get_radiograph_type_display(),
            "fecha_del_analisis": radiograph.analyzed_at.isoformat(),
            "senalamientos_automatizados_no_confirmados": findings,
        }
        payload = {
            "model": settings.ANTHROPIC_MODEL,
            "max_tokens": 1200,
            "system": (
                "Redacta en español una nota administrativa breve para revisión odontológica. "
                "Solo recibes etiquetas experimentales de un modelo; no has visto la radiografía. "
                "No diagnostiques, no inventes piezas FDI, anatomía, síntomas ni hallazgos. "
                "No recomiendes tratamientos. Indica que los señalamientos requieren confirmación "
                "profesional. Responde únicamente un objeto JSON con las claves exactas "
                "descripcion_radiografica, hallazgos_patologicos, diagnostico_presuntivo, "
                "plan_de_tratamiento y observaciones. En diagnostico_presuntivo y "
                "plan_de_tratamiento indica que quedan pendientes de determinación por el odontólogo."
            ),
            "messages": [
                {
                    "role": "user",
                    "content": json.dumps(prompt_data, ensure_ascii=False),
                }
            ],
        }
        request = urllib.request.Request(
            ANTHROPIC_MESSAGES_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": settings.ANTHROPIC_VERSION,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise AnthropicReportError(
                f"Anthropic rechazó la solicitud (HTTP {error.code})."
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise AnthropicReportError("No se pudo conectar con Anthropic.") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise AnthropicReportError("Anthropic devolvió una respuesta no válida.") from error

        try:
            text = "\n".join(
                block["text"]
                for block in result["content"]
                if block.get("type") == "text"
            )
            report = json.loads(text)
        except (KeyError, TypeError, json.JSONDecodeError) as error:
            raise AnthropicReportError("Claude no devolvió el formato solicitado.") from error
        if set(report) != set(REPORT_SECTIONS) or any(
            not isinstance(report[key], str)
            or not report[key].strip()
            or len(report[key]) > 1600
            for key in REPORT_SECTIONS
        ):
            raise AnthropicReportError("El texto generado no superó la validación del informe.")
        return report
