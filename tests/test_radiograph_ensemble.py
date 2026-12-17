from unittest.mock import Mock

from django.test import SimpleTestCase

from ai_integration.radiograph_ensemble import (
    RadiographEnsembleError,
    RadiographEnsembleProvider,
)


class RadiographEnsembleProviderTests(SimpleTestCase):
    def setUp(self):
        self.local = Mock()
        self.local.is_configured = True
        self.local.model_id = "yolo-local:best.pt"
        self.local.analyze_radiograph.return_value = [
            {"class": "caries", "confidence": 0.7, "box": {"x": 0.5}}
        ]
        self.remote = Mock()
        self.remote.is_configured = True
        self.remote.model_id = "clinic-model/3"
        self.remote.analyze_radiograph.return_value = [
            {"class": "RA1", "confidence": 0.8, "polygon": [[1, 2], [3, 4], [5, 6]]}
        ]
        self.provider = RadiographEnsembleProvider(self.local, self.remote)

    def test_runs_both_models_and_keeps_prediction_sources_separate(self):
        predictions = self.provider.analyze_radiograph(object())

        self.assertEqual([item["provider"] for item in predictions], ["YOLO local", "Roboflow"])
        self.assertEqual([item["class"] for item in predictions], ["caries", "RA1"])
        self.local.analyze_radiograph.assert_called_once()
        self.remote.analyze_radiograph.assert_called_once()
        self.assertTrue(self.provider.requires_external_consent)

    def test_keeps_successful_results_when_one_provider_fails(self):
        self.remote.analyze_radiograph.side_effect = RuntimeError("service unavailable")

        predictions = self.provider.analyze_radiograph(object())

        self.assertEqual(len(predictions), 1)
        self.assertEqual(predictions[0]["provider"], "YOLO local")
        self.assertIn("Roboflow", self.provider.partial_error)

    def test_fails_only_when_neither_provider_returns_a_result(self):
        self.local.analyze_radiograph.side_effect = RuntimeError("weights unavailable")
        self.remote.analyze_radiograph.side_effect = RuntimeError("service unavailable")

        with self.assertRaises(RadiographEnsembleError):
            self.provider.analyze_radiograph(object())
