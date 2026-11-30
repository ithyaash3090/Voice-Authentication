"""
Unit Tests for Issue 12: Anti-Spoofing and Spectral Liveness Filter (Phase 5A)
Verifies high-frequency spectral roll-off, phase jitter analysis, and replay attack rejection.
"""

import time
import unittest
import numpy as np
from scipy.signal import butter, lfilter

from core_engine.anti_spoofing import LivenessResult, SpectralLivenessFilter, verify_liveness


class TestAntiSpoofing(unittest.TestCase):
    def setUp(self):
        self.sample_rate = 16000
        self.duration = 1.5
        self.t = np.linspace(0, self.duration, int(self.sample_rate * self.duration), endpoint=False)
        self.filter = SpectralLivenessFilter(sample_rate=self.sample_rate)

        # Generate synthetic live human speech
        np.random.seed(99)
        glottal = (
            0.30 * np.sin(2 * np.pi * 130 * self.t)
            + 0.22 * np.sin(2 * np.pi * 260 * self.t)
            + 0.16 * np.sin(2 * np.pi * 390 * self.t)
            + 0.12 * np.sin(2 * np.pi * 520 * self.t)
            + 0.15 * np.sin(2 * np.pi * 1300 * self.t)
            + 0.12 * np.sin(2 * np.pi * 2400 * self.t)
            + 0.10 * np.sin(2 * np.pi * 3500 * self.t)
        )
        hf_fricative = 0.08 * np.random.randn(len(self.t))
        self.live_speech = (glottal + hf_fricative).astype(np.float32)

        # Generate simulated mobile phone speaker replay (cut off at 3.3 kHz)
        b, a = butter(6, 3300.0 / (self.sample_rate / 2.0), btype="low")
        self.mobile_replay = lfilter(b, a, self.live_speech).astype(np.float32)

        # Generate simulated desktop speaker replay (cut off at 3.6 kHz with saturation)
        b_desk, a_desk = butter(4, 3600.0 / (self.sample_rate / 2.0), btype="low")
        desk_filtered = lfilter(b_desk, a_desk, self.live_speech * 1.2)
        self.desktop_replay = np.tanh(desk_filtered).astype(np.float32)

    def test_live_speech_passes(self):
        """Verify authentic live speech is classified as live and returns AUTH:SUCCESS."""
        res = self.filter.analyze_liveness(self.live_speech)
        self.assertTrue(res.is_live, f"Authentic speech was falsely rejected: {res.reason}")
        self.assertFalse(res.is_spoof)
        self.assertEqual(res.ipc_status, "AUTH:SUCCESS")
        self.assertGreaterEqual(res.liveness_score, 0.50)
        self.assertGreater(res.metrics["rolloff_85_hz"], 4200.0)

    def test_mobile_speaker_replay_rejected(self):
        """Verify mobile phone speaker playback is rejected with AUTH:FAILED:SPOOF_DETECTED."""
        res = self.filter.analyze_liveness(self.mobile_replay)
        self.assertFalse(res.is_live, "Mobile phone speaker playback should be rejected as spoof!")
        self.assertTrue(res.is_spoof)
        self.assertEqual(res.ipc_status, "AUTH:FAILED:SPOOF_DETECTED")
        self.assertLess(res.metrics["rolloff_85_hz"], 4200.0)

    def test_desktop_speaker_replay_rejected(self):
        """Verify desktop speaker replay attack is flagged and rejected."""
        res = self.filter.analyze_liveness(self.desktop_replay)
        self.assertFalse(res.is_live, "Desktop speaker playback should be rejected as spoof!")
        self.assertTrue(res.is_spoof)
        self.assertEqual(res.ipc_status, "AUTH:FAILED:SPOOF_DETECTED")

    def test_convenience_verify_liveness(self):
        """Verify convenience helper function returns correct tuple."""
        is_live_true, score_live = verify_liveness(self.live_speech, sample_rate=self.sample_rate)
        self.assertTrue(is_live_true)
        self.assertGreaterEqual(score_live, 0.50)

        is_live_false, score_replay = verify_liveness(self.mobile_replay, sample_rate=self.sample_rate)
        self.assertFalse(is_live_false)
        self.assertLess(score_replay, 0.50)

    def test_audio_data_formats(self):
        """Verify filter accepts float32 numpy array, int16 numpy array, and raw PCM bytes."""
        # Int16 format
        int16_audio = (self.live_speech * 32767.0).astype(np.int16)
        res_int16 = self.filter.analyze_liveness(int16_audio)
        self.assertTrue(res_int16.is_live)

        # Raw bytes format
        raw_bytes = int16_audio.tobytes()
        res_bytes = self.filter.analyze_liveness(raw_bytes)
        self.assertTrue(res_bytes.is_live)

    def test_cpu_latency_under_50ms(self):
        """Verify Acceptance Criteria: Execution latency is under 50 ms on CPU."""
        latencies = []
        for _ in range(10):
            t0 = time.perf_counter()
            _ = self.filter.analyze_liveness(self.live_speech)
            latencies.append((time.perf_counter() - t0) * 1000.0)

        median_latency = float(np.median(latencies))
        print(f"\n[Benchmark] Spectral Liveness CPU extraction: Median={median_latency:.2f} ms")
        self.assertLess(median_latency, 50.0, f"Latency {median_latency:.2f}ms exceeds 50ms threshold!")

    def test_short_and_silent_audio_rejection(self):
        """Verify signals that are too short or near-silent fail gracefully without crashing."""
        short_audio = np.zeros(int(0.2 * self.sample_rate), dtype=np.float32)
        res_short = self.filter.analyze_liveness(short_audio)
        self.assertFalse(res_short.is_live)
        self.assertEqual(res_short.ipc_status, "AUTH:FAILED:SPOOF_DETECTED")

        silent_audio = np.zeros(int(1.5 * self.sample_rate), dtype=np.float32)
        res_silent = self.filter.analyze_liveness(silent_audio)
        self.assertFalse(res_silent.is_live)
        self.assertEqual(res_silent.ipc_status, "AUTH:FAILED:SPOOF_DETECTED")


if __name__ == "__main__":
    unittest.main()
