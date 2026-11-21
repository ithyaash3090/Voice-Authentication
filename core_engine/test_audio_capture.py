"""
Unit tests for core_engine.audio_capture (Issue #01 Verification)
"""

import os
import unittest
import numpy as np

from core_engine.audio_capture import (
    AudioConfig,
    AudioPreprocessor,
    VADAudioSegmenter,
    AudioCaptureEngine,
    generate_synthetic_speech_sample,
)


class TestAudioCapturePipeline(unittest.TestCase):
    def setUp(self):
        self.config = AudioConfig(sample_rate=16000, frame_duration_ms=30)
        self.preprocessor = AudioPreprocessor()
        self.segmenter = VADAudioSegmenter(self.config)
        self.engine = AudioCaptureEngine(self.config)

    def test_pcm16_float32_conversion_roundtrip(self):
        """Verify lossless / faithful conversion between 16-bit PCM and float32."""
        original_floats = np.array([-1.0, -0.5, 0.0, 0.5, 0.99], dtype=np.float32)
        pcm_bytes = self.preprocessor.float32_to_pcm16(original_floats)
        recovered_floats = self.preprocessor.pcm16_to_float32(pcm_bytes)

        self.assertEqual(len(pcm_bytes), len(original_floats) * 2)
        np.testing.assert_allclose(original_floats, recovered_floats, atol=1e-4)

    def test_bandpass_filter(self):
        """Verify bandpass filter heavily suppresses 20 Hz DC/sub-bass hum while preserving 1 kHz voice band."""
        t = np.linspace(0, 1.0, 16000, endpoint=False)
        sub_bass_20hz = np.sin(2 * np.pi * 20 * t).astype(np.float32)
        voice_1000hz = np.sin(2 * np.pi * 1000 * t).astype(np.float32)

        # 1. Test 20 Hz alone - should be heavily attenuated (> 20 dB reduction)
        filtered_20hz = self.preprocessor.bandpass_filter(sub_bass_20hz, sample_rate=16000, lowcut=80.0, highcut=7500.0)
        rms_in_20 = np.sqrt(np.mean(sub_bass_20hz[2000:]**2))
        rms_out_20 = np.sqrt(np.mean(filtered_20hz[2000:]**2))
        attenuation_ratio_20 = rms_out_20 / rms_in_20
        self.assertLess(attenuation_ratio_20, 0.05, "20 Hz sub-bass should be attenuated by at least 95%")

        # 2. Test 1000 Hz alone - should pass with near unity gain (> 90% preserved)
        filtered_1000hz = self.preprocessor.bandpass_filter(voice_1000hz, sample_rate=16000, lowcut=80.0, highcut=7500.0)
        rms_in_1k = np.sqrt(np.mean(voice_1000hz[2000:]**2))
        rms_out_1k = np.sqrt(np.mean(filtered_1000hz[2000:]**2))
        pass_ratio_1k = rms_out_1k / rms_in_1k
        self.assertGreater(pass_ratio_1k, 0.90, "1000 Hz speech band should pass unattenuated")

    def test_peak_normalization(self):
        """Verify audio normalizes to target peak amplitude."""
        quiet_signal = np.array([0.1, -0.2, 0.15], dtype=np.float32)
        normalized = self.preprocessor.normalize_peak(quiet_signal, target_peak=0.95)
        self.assertAlmostEqual(float(np.max(np.abs(normalized))), 0.95, places=4)

    def test_vad_frame_slicing(self):
        """Verify WebRTC VAD requires exact 480-sample / 960-byte 30ms frames."""
        dummy_pcm = b"\x00" * 960 * 5  # 5 frames
        frames = list(self.segmenter.frame_generator(dummy_pcm))
        self.assertEqual(len(frames), 5)
        for f in frames:
            self.assertEqual(len(f), 960)

    def test_vad_speech_detection_and_silence_stripping(self):
        """Verify VAD detects speech in synthetic sample and trims leading/trailing silence."""
        pcm_data, speech_dur, total_dur = generate_synthetic_speech_sample(16000)
        self.assertGreater(total_dur, speech_dur)

        trimmed_pcm, speech_detected = self.segmenter.strip_silence(pcm_data)
        self.assertTrue(speech_detected, "WebRTC VAD should detect speech frames.")
        self.assertGreater(len(trimmed_pcm), 0)
        # Trimmed audio length should be shorter than full 3.1s audio with silence
        self.assertLess(len(trimmed_pcm), len(pcm_data))

    def test_end_to_end_engine_pipeline(self):
        """Verify complete pipeline returns expected AudioResult dataclass."""
        pcm_data, speech_dur, total_dur = generate_synthetic_speech_sample(16000)
        result = self.engine.process_raw_pcm(pcm_data)

        self.assertTrue(result.speech_detected)
        self.assertGreater(result.duration_seconds, 0.5)
        self.assertLessEqual(result.duration_seconds, total_dur)
        self.assertEqual(result.sample_rate, 16000)
        self.assertEqual(len(result.float_data), len(result.pcm_bytes) // 2)

    def test_wav_file_io(self):
        """Verify WAV save and load round-trip."""
        test_wav = "test_temp_roundtrip.wav"
        try:
            pcm_data, _, _ = generate_synthetic_speech_sample(16000)
            self.engine.save_wav(test_wav, pcm_data, 16000)
            loaded_pcm, sr = self.engine.load_wav(test_wav)

            self.assertEqual(sr, 16000)
            self.assertEqual(len(loaded_pcm), len(pcm_data))
        finally:
            if os.path.exists(test_wav):
                os.remove(test_wav)


if __name__ == "__main__":
    unittest.main()
