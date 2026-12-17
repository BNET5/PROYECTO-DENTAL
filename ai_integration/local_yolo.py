"""Local experimental inference using the project's trained YOLO checkpoint."""

import importlib.util
import io
import threading
from pathlib import Path

from django.conf import settings
from PIL import Image

from ai_integration.roboflow import prepare_radiograph_image_bytes


class LocalYOLOError(RuntimeError):
    pass


_model = None
_model_path = None
_lock = threading.RLock()


class LocalYOLOProvider:
    provider_name = "YOLO local experimental"
    requires_external_consent = False

    @property
    def weights_path(self):
        configured_path = Path(settings.YOLO_LOCAL_WEIGHTS)
        return configured_path if configured_path.is_absolute() else settings.BASE_DIR / configured_path

    @property
    def model_id(self):
        return f"yolo-local:{self.weights_path.name}"

    @property
    def is_configured(self):
        return self.weights_path.is_file() and importlib.util.find_spec("ultralytics") is not None

    def _get_model(self):
        global _model, _model_path
        if not self.weights_path.is_file():
            raise LocalYOLOError("No se encontró el archivo de pesos YOLO local.")
        if importlib.util.find_spec("ultralytics") is None:
            raise LocalYOLOError("Falta instalar la dependencia ultralytics.")
        with _lock:
            if _model is None or _model_path != self.weights_path:
                try:
                    from ultralytics import YOLO

                    _model = YOLO(str(self.weights_path))
                    _model_path = self.weights_path
                except Exception as error:
                    raise LocalYOLOError("No se pudieron cargar los pesos YOLO locales.") from error
            return _model

    def analyze_radiograph(self, radiograph):
        try:
            image_bytes = prepare_radiograph_image_bytes(radiograph)
            with Image.open(io.BytesIO(image_bytes)) as image:
                image.load()
                source = image.convert("RGB")
            model = self._get_model()
            with _lock:
                results = model.predict(
                    source=source,
                    conf=settings.YOLO_LOCAL_CONFIDENCE,
                    # The SADiR checkpoint was trained at 416 px. Matching its
                    # input size avoids needless CPU work and preserves the
                    # scale used during training.
                    imgsz=416,
                    max_det=40,
                    device="cpu",
                    verbose=False,
                )
        except LocalYOLOError:
            raise
        except Exception as error:
            raise LocalYOLOError("Falló la inferencia YOLO local.") from error

        if not results or results[0].boxes is None:
            return []
        result = results[0]
        boxes = result.boxes.xywhn.cpu().tolist()
        classes = result.boxes.cls.cpu().tolist()
        confidences = result.boxes.conf.cpu().tolist()
        names = result.names
        predictions = []
        for index, (box, class_id, confidence) in enumerate(zip(boxes, classes, confidences)):
            class_id = int(class_id)
            label = names.get(class_id, f"clase_{class_id}") if isinstance(names, dict) else names[class_id]
            prediction = {
                "class": str(label)[:80],
                "confidence": float(confidence),
                "box": {"x": float(box[0]), "y": float(box[1]), "width": float(box[2]), "height": float(box[3])},
            }
            if result.masks is not None and index < len(result.masks.xy):
                polygon = result.masks.xy[index].tolist()
                if len(polygon) >= 3:
                    prediction["polygon"] = [[float(x), float(y)] for x, y in polygon[:500]]
            predictions.append(prediction)
        return predictions
