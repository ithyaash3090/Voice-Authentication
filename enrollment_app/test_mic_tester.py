"""Unit tests for Pre-Enrollment Live Microphone Test & VU Gate (Issue 50)."""

import unittest
import numpy as np

from enrollment_app.mic_tester import evaluate_mic_signal


class TestMicPreTester(unittest.TestCase):
    def test_silent_audio_fails_pretest(self):
        silent = np.zeros(16000, dtype=np.float32)
        res = evaluate_mic_signal(silent, sample_rate=16000)
        self.assertFalse(res.ok)
        self.assertEqual(res.status_code, "MUTED_OR_SILENT")

    def test_weak_audio_flagged_too_quiet(self):
        t = np.linspace(0, 1.0, 16000, endpoint=False)
        quiet = (0.01 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
        res = evaluate_mic_signal(quiet, sample_rate=16000)
        self.assertFalse(res.ok)
        self.assertEqual(res.status_code, "TOO_QUIET")

    def test_clear_speech_passes_pretest(self):
        t = np.linspace(0, 1.0, 16000, endpoint=False)
        speech = (0.25 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
        res = evaluate_mic_signal(speech, sample_rate=16000)
        self.assertTrue(res.ok)
        self.assertEqual(res.status_code, "SIGNAL_OK")
        self.assertGreaterEqual(res.peak_amplitude, 0.2)


if __name__ == "__main__":
    unittest.main()
