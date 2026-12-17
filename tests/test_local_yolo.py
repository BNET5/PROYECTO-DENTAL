from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings
from PIL import Image

from ai_integration.local_yolo import LocalYOLOProvider
from ai_integration.radiograph_provider import get_radiograph_provider


class _Tensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class LocalYOLOProviderTests(SimpleTestCase):
    @override_settings(RADIOGRAPH_AI_PROVIDER="local")
    def test_local_provider_avoids_remote_inference_by_default(self):
        self.assertIsInstance(get_radiograph_provider(), LocalYOLOProvider)

    def test_inference_uses_checkpoint_resolution_and_bounded_detections(self):
        image_bytes = BytesIO()
        Image.new("RGB", (8, 8), "white").save(image_bytes, format="PNG")
        result = SimpleNamespace(
            boxes=SimpleNamespace(
                xywhn=_Tensor([[0.5, 0.5, 0.2, 0.2]]),
                cls=_Tensor([0]),
                conf=_Tensor([0.91]),
            ),
            names={0: "impacted_tooth"},
            masks=None,
        )
        model = Mock()
        model.predict.return_value = [result]
        provider = LocalYOLOProvider()

        with (
            patch("ai_integration.local_yolo.prepare_radiograph_image_bytes", return_value=image_bytes.getvalue()),
            patch.object(provider, "_get_model", return_value=model),
        ):
            predictions = provider.analyze_radiograph(object())

        self.assertEqual(predictions[0]["class"], "impacted_tooth")
        self.assertEqual(predictions[0]["box"], {"x": 0.5, "y": 0.5, "width": 0.2, "height": 0.2})
        self.assertEqual(predictions[0]["confidence"], 0.91)
        self.assertEqual(model.predict.call_args.kwargs["imgsz"], 416)
        self.assertEqual(model.predict.call_args.kwargs["max_det"], 40)

