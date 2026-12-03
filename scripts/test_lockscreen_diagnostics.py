"""Unit tests for scripts/lockscreen_diagnostics.py (Issue 31)."""

import json
import os
import tempfile
import unittest

from scripts.lockscreen_diagnostics import (
    check_models,
    check_vault,
    check_voiceprint,
    probe_named_pipe,
)


class TestLockscreenDiagnostics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_artifacts_reported_cleanly(self):
        self.assertEqual(check_models(self.base).status_code, "MODELS_MISSING")
        self.assertEqual(check_voiceprint(self.base).status_code, "VOICEPRINT_MISSING")
        self.assertEqual(check_vault(self.base).status_code, "VAULT_MISSING")

    def test_valid_artifacts_pass(self):
        models_dir = os.path.join(self.base, "models")
        vosk_dir = os.path.join(models_dir, "vosk-model-small-en-us-0.15")
        os.makedirs(vosk_dir, exist_ok=True)
        with open(os.path.join(models_dir, "ecapa_tdnn.onnx"), "wb") as f:
            f.write(b"onnx")
        for n in ("a", "b", "c"):
            with open(os.path.join(vosk_dir, f"{n}.txt"), "w", encoding="utf-8") as f:
                f.write("ok")

        os.makedirs(os.path.join(self.base, "service"), exist_ok=True)
        with open(os.path.join(self.base, "service", "vault.dat"), "wb") as f:
            f.write(b"X" * 64)

        with open(os.path.join(self.base, "user_voiceprint.dat"), "w", encoding="utf-8") as f:
            json.dump({"username": "tester", "passphrase": "open sesame", "embedding": [0.1] * 192}, f)

        self.assertTrue(check_models(self.base).ok)
        self.assertTrue(check_voiceprint(self.base).ok)
        self.assertTrue(check_vault(self.base).ok)

    def test_missing_pipe_returns_pipe_not_found(self):
        item = probe_named_pipe(r"\\.\pipe\NonExistentVoiceAuthPipeTest999")
        self.assertFalse(item.ok)
        self.assertEqual(item.status_code, "PIPE_NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
