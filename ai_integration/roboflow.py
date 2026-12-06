import base64
import io
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
import numpy as np
from PIL import Image
from pydicom.errors import InvalidDicomError

from radiographs.dicom import render_dicom_preview
from radiographs.models import Radiograph

ROBOFLOW_API_URL = "https://serverless.roboflow.com"
MAX_MODEL_IMAGE_BYTES = 20 * 1024 * 1024
MAX_PREDICTIONS = 500


class RoboflowInferenceError(RuntimeError):
    pass


class RoboflowProvider:
    provider_name = "Roboflow Serverless Cloud API"

    @property
    def model_id(self):
        return settings.ROBOFLOW_MODEL_ID.strip()

    @property
    def is_configured(self):
        return bool(
            settings.ROBOFLOW_API_KEY.strip()
            and re.fullmatch(r"[A-Za-z0-9._-]+/\d+", self.model_id)
        )

    def analyze_radiograph(self, radiograph):
        if not self.is_configured:
            raise RoboflowInferenceError(
                "Falta configurar ROBOFLOW_API_KEY y ROBOFLOW_MODEL_ID."
            )
        try:
            image_bytes = prepare_radiograph_image_bytes(radiograph)
        except (
            InvalidDicomError,
            NotImplementedError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise RoboflowInferenceError(
                "No se pudo preparar la imagen para el modelo."
            ) from error
        if len(image_bytes) > MAX_MODEL_IMAGE_BYTES:
            raise RoboflowInferenceError(
                "La imagen convertida supera el límite de 20 MB de Roboflow."
            )
        endpoint = f"{ROBOFLOW_API_URL}/{urllib.parse.quote(self.model_id, safe='/')}"
        request = urllib.request.Request(
            endpoint,
            data=base64.b64encode(image_bytes),
            headers={
                "Authorization": f"Bearer {settings.ROBOFLOW_API_KEY}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise RoboflowInferenceError(
                f"Roboflow rechazó la solicitud (HTTP {error.code})."
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise RoboflowInferenceError(
                "No fue posible conectar con Roboflow."
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RoboflowInferenceError(
                "Roboflow devolvió una respuesta que no es JSON válida."
            ) from error
        return _validated_predictions(payload)


def prepare_radiograph_image_bytes(radiograph):
    if radiograph.file_format == Radiograph.FileFormat.DICOM:
        with radiograph.image.open("rb") as image_file:
            return render_dicom_preview(image_file)
    with radiograph.image.open("rb") as image_file:
        with Image.open(image_file) as image:
            image.load()
            pixels = (
                image.copy()
                if image.mode in {"1", "L", "I;16", "I;16L", "I;16B"}
                else image.convert("RGB")
            )
            sanitized_image = Image.fromarray(np.array(pixels))
            output = io.BytesIO()
            sanitized_image.save(output, format="PNG")
            return output.getvalue()


def _validated_predictions(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("predictions"), list):
        raise RoboflowInferenceError(
            "La respuesta del modelo no contiene una lista de predicciones válida."
        )
    predictions = payload["predictions"]
    if len(predictions) > MAX_PREDICTIONS:
        raise RoboflowInferenceError("La respuesta contiene demasiadas predicciones.")
    normalized = []
    for prediction in predictions:
        if not isinstance(prediction, dict):
            raise RoboflowInferenceError("La respuesta contiene una predicción no válida.")
        label = prediction.get("class")
        confidence = prediction.get("confidence")
        if not isinstance(label, str) or not label.strip():
            raise RoboflowInferenceError("Una predicción no contiene una clase válida.")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise RoboflowInferenceError("Una predicción no contiene una confianza válida.")
        confidence = float(confidence)
        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise RoboflowInferenceError("La confianza de una predicción está fuera de rango.")
        normalized_prediction = {
            "class": label[:80],
            "confidence": confidence,
        }
        coordinates = {}
        for coordinate in ("x", "y", "width", "height"):
            value = prediction.get(coordinate)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RoboflowInferenceError("La respuesta contiene coordenadas no válidas.")
            value = float(value)
            if not math.isfinite(value):
                raise RoboflowInferenceError("La respuesta contiene coordenadas no finitas.")
            coordinates[coordinate] = value
        if coordinates:
            normalized_prediction["box"] = coordinates
        polygon = prediction.get("points", prediction.get("polygon"))
        if polygon is not None:
            if not isinstance(polygon, list) or not 3 <= len(polygon) <= 500:
                raise RoboflowInferenceError("Una máscara del modelo no contiene un contorno válido.")
            validated_polygon = []
            for point in polygon:
                if isinstance(point, dict):
                    x, y = point.get("x"), point.get("y")
                elif isinstance(point, (list, tuple)) and len(point) == 2:
                    x, y = point
                else:
                    raise RoboflowInferenceError("El contorno del modelo contiene un punto no válido.")
                if any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(float(value))
                    or abs(float(value)) > 100_000
                    for value in (x, y)
                ):
                    raise RoboflowInferenceError("El contorno del modelo contiene coordenadas no válidas.")
                validated_polygon.append([float(x), float(y)])
            normalized_prediction["polygon"] = validated_polygon
        normalized.append(normalized_prediction)
    return normalized
