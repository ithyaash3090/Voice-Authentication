"""Unit tests for Auto-Detect Working Microphone helper (Issue 54)."""

import os
import unittest
from scripts.lockscreen_diagnostics import probe_best_working_mic


class TestMicAutoDetect(unittest.TestCase):
    def test_probe_best_working_mic_finds_working_device_or_skips_ci(self):
        import sounddevice as sd
        if len(sd.query_devices()) == 0 and os.environ.get("CI"):
            self.skipTest("No audio endpoints in headless CI")
        res = probe_best_working_mic()
        self.assertIsNotNone(res.detail)
        if any(d.get("max_input_channels", 0) > 0 for d in sd.query_devices()):
            self.assertTrue(res.ok, res.detail)
            self.assertIsNotNone(res.device_index)

    def test_probe_empty_candidates_fails_gracefully(self):
        res = probe_best_working_mic(candidate_indices=[])
        self.assertFalse(res.ok)


if __name__ == "__main__":
    unittest.main()
