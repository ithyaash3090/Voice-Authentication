"""
core_engine/test_auth_worker.py - Unit tests for BiometricAuthWorker (End-to-End Pipeline)
"""

import json
import os
import tempfile
import unittest
import numpy as np

from core_engine.audio_capture import AudioPreprocessor, AudioResult
from core_engine.auth_worker import BiometricAuthWorker
from core_engine.speaker_verifier import generate_synthetic_voice_sample


class TestBiometricAuthWorker(unittest.TestCase):
    def test_worker_rejects_missing_profile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            missing = os.path.join(tmpdir, "nonexistent.dat")
            worker = BiometricAuthWorker(profile_path=missing)
            audio = generate_synthetic_voice_sample(pitch_f0=140.0, duration=1.2)
            captured = AudioResult(
                pcm_bytes=AudioPreprocessor.float32_to_pcm16(audio),
                float_data=audio,
                duration_seconds=1.2,
                speech_detected=True,
                sample_rate=16000,
                frame_count=40,
            )
            res = worker.evaluate_audio(captured)
            self.assertEqual(res, "RESULT:FAILED:NO_ENROLLED_PROFILE")

    def test_worker_rejects_no_speech_and_spoof(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            profile_path = os.path.join(tmpdir, "voiceprint.dat")
            worker = BiometricAuthWorker(profile_path=profile_path)
            emb = worker.verifier.extract_embedding(
                generate_synthetic_voice_sample(pitch_f0=140.0, duration=1.2)
            )
            with open(profile_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "username": "Rohit",
                        "passphrase": "",
                        "embedding": emb.tolist(),
                        "threshold": 0.78,
                    },
                    f,
                )

            # Silent / no speech
            silent = np.zeros(1600, dtype=np.float32)
            cap_silent = AudioResult(
                pcm_bytes=AudioPreprocessor.float32_to_pcm16(silent),
                float_data=silent,
                duration_seconds=0.1,
                speech_detected=False,
                sample_rate=16000,
                frame_count=3,
            )
            self.assertEqual(worker.evaluate_audio(cap_silent), "RESULT:FAILED:NO_SPEECH")

            # Low-pass filtered speaker replay (cut off at 3.2 kHz -> spoof)
            t = np.linspace(0, 1.5, 24000, endpoint=False)
            live = (
                0.35 * np.sin(2 * np.pi * 140 * t)
                + 0.25 * np.sin(2 * np.pi * 280 * t)
            ).astype(np.float32)
            cap_spoof = AudioResult(
                pcm_bytes=AudioPreprocessor.float32_to_pcm16(live),
                float_data=live,
                duration_seconds=1.5,
                speech_detected=True,
                sample_rate=16000,
                frame_count=50,
            )
            self.assertEqual(worker.evaluate_audio(cap_spoof), "RESULT:FAILED:SPOOF_DETECTED")


if __name__ == "__main__":
    unittest.main()
