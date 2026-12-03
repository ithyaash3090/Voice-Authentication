"""Unit tests for in-app setup orchestrator (Issue 33)."""

import os
import tempfile
import unittest

from core_engine.models.download_models import MODELS
from download_models import ModelDownloadManager
from enrollment_app.setup_wizard import execute_inapp_setup_pipeline
from scripts.silent_setup import SetupProgress


class TestSetupWizardPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name
        models_dir = os.path.join(self.base, "models")
        vosk_dir = os.path.join(models_dir, "vosk-model-small-en-us-0.15")
        os.makedirs(vosk_dir, exist_ok=True)
        with open(os.path.join(models_dir, "ecapa_tdnn.onnx"), "wb") as f:
            f.write(b"\x01" * (MODELS["ecapa_tdnn.onnx"]["expected_min_bytes"] + 8))
        for n in ("a", "b", "c"):
            with open(os.path.join(vosk_dir, f"{n}.txt"), "w", encoding="utf-8") as f:
                f.write("ok")

    def tearDown(self):
        self.tmp.cleanup()

    def test_execute_inapp_setup_pipeline_streams_from_0_to_100(self):
        events = []

        def fake_setup(base_dir, progress_cb=None):
            if progress_cb:
                progress_cb(SetupProgress(1, 2, 50.0, "Installing service..."))
                progress_cb(SetupProgress(2, 2, 100.0, "Registered Lock Screen tile."))
            return True, "Done"

        mgr = ModelDownloadManager(models_dir=os.path.join(self.base, "models"))
        ok, msg = execute_inapp_setup_pipeline(
            base_dir=self.base,
            on_progress=lambda pct, text, err: events.append((pct, text, err)),
            model_manager=mgr,
            setup_runner=fake_setup,
        )
        self.assertTrue(ok, msg)
        self.assertGreaterEqual(len(events), 4)
        self.assertEqual(events[-1][0], 100.0)
        self.assertFalse(any(err for _, _, err in events))


if __name__ == "__main__":
    unittest.main()
