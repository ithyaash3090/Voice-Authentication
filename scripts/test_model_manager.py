"""Unit tests for embedded ModelDownloadManager (Issue 30)."""

import os
import tempfile
import unittest

from core_engine.models.download_models import MODELS
from download_models import ModelDownloadManager, compute_sha256, verify_models_installed


class TestModelDownloadManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.models_dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_cached_models_skip_download_and_compute_sha256(self):
        onnx_path = os.path.join(self.models_dir, "ecapa_tdnn.onnx")
        with open(onnx_path, "wb") as f:
            f.write(b"\x01" * (MODELS["ecapa_tdnn.onnx"]["expected_min_bytes"] + 16))

        vosk_dir = os.path.join(self.models_dir, "vosk-model-small-en-us-0.15")
        os.makedirs(vosk_dir, exist_ok=True)
        for name in ("am", "conf", "graph"):
            with open(os.path.join(vosk_dir, f"{name}.txt"), "w", encoding="utf-8") as f:
                f.write("ok")

        events = []
        mgr = ModelDownloadManager(models_dir=self.models_dir)
        ok, hashes = mgr.ensure_models_ready(progress_cb=events.append)

        self.assertTrue(ok)
        self.assertTrue(verify_models_installed(models_dir=self.models_dir, quiet=True))
        self.assertEqual(hashes["ecapa_tdnn.onnx"], compute_sha256(onnx_path))
        self.assertEqual(hashes["vosk-model-small-en-us-0.15"], "directory-verified")
        self.assertTrue(any(e.status == "cached" for e in events))
        self.assertAlmostEqual(events[-1].percent, 100.0, delta=0.1)


if __name__ == "__main__":
    unittest.main()
