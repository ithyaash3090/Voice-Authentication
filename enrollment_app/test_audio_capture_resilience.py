"""Unit tests for resilient multi-channel and native-rate audio capture (Issue 51)."""

import unittest
import numpy as np

from core_engine.audio_capture import AudioPreprocessor
from enrollment_app.enrollment_wizard import downmix_channels_to_mono, open_resilient_input_stream, resample_audio_to_16k


class TestAudioCaptureResilience(unittest.TestCase):
    def test_downmix_to_mono_4ch_array(self):
        stereo_or_quad = np.array([[0.2, 0.4, 0.6, 0.8], [0.0, 0.2, 0.4, 0.6]], dtype=np.float32)
        mono_core = AudioPreprocessor.downmix_to_mono(stereo_or_quad)
        mono_wiz = downmix_channels_to_mono(stereo_or_quad)
        np.testing.assert_allclose(mono_core, [0.5, 0.3], atol=1e-5)
        np.testing.assert_allclose(mono_wiz, [0.5, 0.3], atol=1e-5)

    def test_resample_48k_to_16k_preserves_duration(self):
        sig_48k = np.sin(np.linspace(0, 20 * np.pi, 48000, endpoint=False)).astype(np.float32)
        sig_16k = resample_audio_to_16k(sig_48k, src_rate=48000, target_rate=16000)
        self.assertEqual(len(sig_16k), 16000)

    def test_open_resilient_stream_real_mme_or_directsound_fallback(self):
        import sounddevice as sd
        if len(sd.query_devices()) == 0:
            self.skipTest("No audio endpoints in CI")
        stream, sr = open_resilient_input_stream(None, target_rate=16000)
        try:
            self.assertGreater(sr, 0)
        finally:
            stream.close()


if __name__ == "__main__":
    unittest.main()
