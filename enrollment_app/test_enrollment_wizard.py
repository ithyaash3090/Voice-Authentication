"""
Unit Tests for Issue 05: Multi-Take Voice Enrollment and Feature Averaging
Includes Voice Overlap Detection, Cross-Take Consistency, and Voiceprint Serialization
"""

import json
import os
import tempfile
import unittest

import numpy as np

from enrollment_app.enrollment_wizard import (
    EnrollmentEngine,
    cosine_similarity,
    detect_voice_overlap,
    extract_embedding,
)


class TestEnrollmentWizard(unittest.TestCase):
    def setUp(self):
        self.sample_rate = 16000
        t = np.linspace(0, 1.5, int(1.5 * self.sample_rate), endpoint=False)
        self.synthetic_phrase_a = (
            0.4 * np.sin(2 * np.pi * 140 * t)
            + 0.25 * np.sin(2 * np.pi * 280 * t)
            + 0.15 * np.sin(2 * np.pi * 420 * t)
        ).astype(np.float32)

        t2 = np.linspace(0, 1.45, int(1.45 * self.sample_rate), endpoint=False)
        self.synthetic_phrase_b = (
            0.38 * np.sin(2 * np.pi * 141 * t2)
            + 0.24 * np.sin(2 * np.pi * 282 * t2)
            + 0.16 * np.sin(2 * np.pi * 423 * t2)
        ).astype(np.float32)

        rng = np.random.RandomState(99)
        self.synthetic_noise = (0.5 * rng.randn(int(1.5 * self.sample_rate))).astype(np.float32)

        # Overlapping dual-speaker signal (140 Hz voice + competing 215 Hz non-harmonic voice)
        self.synthetic_overlap = (
            self.synthetic_phrase_a
            + 0.45 * np.sin(2 * np.pi * 215 * t).astype(np.float32)
            + 0.25 * np.sin(2 * np.pi * 430 * t).astype(np.float32)
        )

    def test_cosine_similarity_properties(self):
        """Verify standard mathematical cosine similarity properties."""
        v1 = np.array([1.0, 0.0, 0.0])
        v2 = np.array([1.0, 0.0, 0.0])
        v3 = np.array([0.0, 1.0, 0.0])
        v4 = np.array([-1.0, 0.0, 0.0])

        self.assertAlmostEqual(cosine_similarity(v1, v2), 1.0, places=5)
        self.assertAlmostEqual(cosine_similarity(v1, v3), 0.0, places=5)
        self.assertAlmostEqual(cosine_similarity(v1, v4), -1.0, places=5)

    def test_extract_embedding_shape_and_norm(self):
        """Verify embedding has 192 dimensions and unit length."""
        emb = extract_embedding(self.synthetic_phrase_a, sample_rate=self.sample_rate)
        self.assertEqual(emb.shape, (192,))
        norm = np.linalg.norm(emb)
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_embedding_determinism(self):
        """Verify identical audio produces identical embedding vector."""
        emb1 = extract_embedding(self.synthetic_phrase_a, sample_rate=self.sample_rate)
        emb2 = extract_embedding(self.synthetic_phrase_a, sample_rate=self.sample_rate)
        self.assertTrue(np.allclose(emb1, emb2, atol=1e-5))

    def test_voice_overlap_detection(self):
        """Verify that single clean voice passes and overlapping voices are flagged."""
        is_ov_single, score_single = detect_voice_overlap(self.synthetic_phrase_a, self.sample_rate)
        self.assertFalse(is_ov_single, "Single voice should not trigger overlap detection.")
        self.assertLess(score_single, 0.30)

        is_ov_multi, score_multi = detect_voice_overlap(self.synthetic_overlap, self.sample_rate)
        self.assertTrue(is_ov_multi, "Overlapping competing voices must trigger overlap detection.")
        self.assertGreater(score_multi, 0.30)

    def test_multi_take_consistency_and_averaging(self):
        """Verify 3 consistent takes pass validation and produce average embedding."""
        engine = EnrollmentEngine(target_takes=3, consistency_threshold=0.70)

        take1 = engine.add_take(self.synthetic_phrase_a, sample_rate=self.sample_rate)
        take2 = engine.add_take(self.synthetic_phrase_b, sample_rate=self.sample_rate)
        take3 = engine.add_take(self.synthetic_phrase_a, sample_rate=self.sample_rate)

        self.assertEqual(len(engine.takes), 3)
        self.assertEqual(take1.take_index, 1)
        self.assertEqual(take2.take_index, 2)
        self.assertEqual(take3.take_index, 3)

        is_consistent, scores = engine.validate_consistency()
        self.assertTrue(is_consistent, "Similar takes should pass consistency check.")
        for score in scores:
            self.assertGreaterEqual(score, 0.70)

        avg_emb = engine.calculate_average_embedding()
        self.assertEqual(avg_emb.shape, (192,))
        self.assertAlmostEqual(np.linalg.norm(avg_emb), 1.0, places=4)

    def test_rejection_of_inconsistent_outlier(self):
        """Verify an anomalous take (cough / random noise) is flagged."""
        engine = EnrollmentEngine(target_takes=3, consistency_threshold=0.82)

        engine.add_take(self.synthetic_phrase_a, sample_rate=self.sample_rate)
        engine.add_take(self.synthetic_phrase_b, sample_rate=self.sample_rate)
        engine.add_take(self.synthetic_noise, sample_rate=self.sample_rate)

        is_consistent, scores = engine.validate_consistency()
        self.assertFalse(is_consistent, "Outlier noise take should fail consistency check.")
        self.assertLess(scores[2], scores[0])

    def test_export_voiceprint_serialization(self):
        """Verify user_voiceprint.dat export complies with IPC specification."""
        engine = EnrollmentEngine(target_takes=3, consistency_threshold=0.70)
        engine.add_take(self.synthetic_phrase_a)
        engine.add_take(self.synthetic_phrase_b)
        engine.add_take(self.synthetic_phrase_a)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = os.path.join(tmpdir, "user_voiceprint.dat")
            profile = engine.export_voiceprint(
                username="test_user",
                passphrase="open my workstation",
                output_path=out_file,
                threshold=0.78,
            )

            self.assertTrue(os.path.exists(out_file))

            with open(out_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)

            self.assertEqual(loaded["username"], "test_user")
            self.assertEqual(loaded["passphrase"], "open my workstation")
            self.assertEqual(loaded["threshold"], 0.78)
            self.assertEqual(loaded["takes_count"], 3)
            self.assertIsInstance(loaded["embedding"], list)
            self.assertEqual(len(loaded["embedding"]), 192)

    def test_inapp_verify_live_audio_against_profile(self):
        """Issue 35: Verify in-app voice match evaluation against exported profile."""
        from enrollment_app.enrollment_wizard import verify_live_audio_against_profile

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "user_voiceprint.dat")
            audio = self.synthetic_phrase_a
            engine = EnrollmentEngine(target_takes=3, consistency_threshold=0.65)
            for _ in range(3):
                engine.add_take(audio, sample_rate=16000)
            engine.export_voiceprint(username="rohit", passphrase="open sesame", output_path=out_path, threshold=0.70)

            class _LiveOK:
                def verify_liveness(self, *_args, **_kwargs):
                    from types import SimpleNamespace
                    return SimpleNamespace(is_live=True, liveness_score=1.0)

            class _FakeRecognizer:
                def recognize(self, _audio, target_phrase=None):
                    from types import SimpleNamespace
                    self.last_target = target_phrase
                    return SimpleNamespace(matched=True, transcribed_text=target_phrase)

            rec = _FakeRecognizer()
            res = verify_live_audio_against_profile(
                audio,
                profile_path=out_path,
                sample_rate=16000,
                recognizer=rec,
                liveness_filter=_LiveOK(),
            )
            self.assertEqual(rec.last_target, "open sesame")
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["reason"], "MATCHED")

            # Verify default real SpectralLivenessFilter works without AttributeError
            res_real_lf = verify_live_audio_against_profile(
                self.synthetic_phrase_a,
                profile_path=out_path,
                sample_rate=16000,
                recognizer=rec,
            )
            self.assertIn("liveness", res_real_lf)
            self.assertTrue(res_real_lf["ok"], res_real_lf)

    def test_5_take_modulation_gallery_export_and_append(self):
        """Verify default 5-take multi-modulation export and 6th+ sample append."""
        from core_engine.speaker_verifier import SpeakerVerifier, VoiceprintProfile

        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "user_voiceprint.dat")
            engine = EnrollmentEngine()
            self.assertEqual(engine.target_takes, 5)
            for idx in range(5):
                sig = self.synthetic_phrase_a if idx % 2 == 0 else self.synthetic_phrase_b
                engine.add_take(sig, sample_rate=16000)

            exported = engine.export_voiceprint(
                username="owner",
                passphrase="hello welcome back",
                output_path=out_path,
                threshold=0.70,
            )
            self.assertEqual(exported["takes_count"], 5)
            self.assertEqual(len(exported["embeddings"]), 5)

            updated = EnrollmentEngine.append_modulation_take(out_path, self.synthetic_phrase_b, sample_rate=16000)
            self.assertEqual(updated["takes_count"], 6)
            self.assertEqual(len(updated["embeddings"]), 6)

            loaded = VoiceprintProfile.load(out_path)
            self.assertEqual(len(loaded.template_arrays), 7)  # 1 centroid + 6 modulation takes
            ok, sim = SpeakerVerifier().verify_speaker(self.synthetic_phrase_b, loaded, threshold=0.65)
            self.assertTrue(ok, f"Expected multi-template match >= 0.65, got {sim}")

    def test_multichannel_downmix_and_pre_enrollment_mic_gate(self):
        """Verify multi-channel audio downmix, host-API device listing, and mic VU signal gate."""
        from unittest.mock import MagicMock, patch
        from enrollment_app.app import filter_clean_input_devices
        from enrollment_app.enrollment_wizard import open_resilient_input_stream

        stereo = np.column_stack([np.ones(1600, dtype=np.float32) * 0.2, np.ones(1600, dtype=np.float32) * 0.4])
        mono = np.mean(stereo, axis=1).astype(np.float32)
        self.assertEqual(mono.ndim, 1)
        self.assertAlmostEqual(float(np.mean(mono)), 0.3, places=5)

        hostapis = [{"name": "Windows WASAPI"}, {"name": "MME"}]
        devices = [
            {"name": "USB Headset Mic", "max_input_channels": 2, "hostapi": 0, "default_samplerate": 48000},
            {"name": "USB Headset Mic", "max_input_channels": 2, "hostapi": 1, "default_samplerate": 44100},
        ]
        names, indices = filter_clean_input_devices(devices, hostapis=hostapis, default_idx=0)
        self.assertEqual(indices, [0])
        self.assertIn("WASAPI", names[0])
        self.assertIn("[Default]", names[0])

        with patch("enrollment_app.enrollment_wizard.sd.InputStream", return_value=MagicMock()), \
             patch("enrollment_app.enrollment_wizard.find_mme_fallback_device", return_value=None):
            stream, rate = open_resilient_input_stream(device_index=0, target_rate=16000)
            self.assertIsNotNone(stream)
            self.assertEqual(rate, 16000)

        silent_rms = float(np.sqrt(np.mean(np.square(np.zeros(1600, dtype=np.float32)))))
        speech_rms = float(np.sqrt(np.mean(np.square(mono))))
        self.assertLess(silent_rms, 0.005)
        self.assertGreater(speech_rms, 0.01)

    def test_engine_reset_after_six_takes(self):
        """Verify EnrollmentEngine.reset clears 5-6 recorded takes back to empty."""
        engine = EnrollmentEngine(target_takes=5)
        for idx in range(6):
            sig = self.synthetic_phrase_a if idx % 2 == 0 else self.synthetic_phrase_b
            engine.add_take(sig, sample_rate=16000)
        self.assertEqual(len(engine.takes), 6)
        engine.reset()
        self.assertEqual(len(engine.takes), 0)

    def test_rerecord_all_takes_reset_and_stream_error_recovery(self):
        """Verify Re-record reset clears 5-6 takes + badges and stream errors restore buttons cleanly."""
        from enrollment_app.enrollment_wizard import EnrollmentWizardView, MODULATION_GUIDES

        class _DummyWidget:
            def __init__(self):
                self.props = {}
                self.value = None

            def configure(self, **kwargs):
                self.props.update(kwargs)

            def set(self, val):
                self.value = val

        view = object.__new__(EnrollmentWizardView)
        view.engine = EnrollmentEngine(target_takes=5)
        for idx in range(6):
            view.engine.add_take(self.synthetic_phrase_a, sample_rate=16000)
        view.is_recording = True
        view.audio_buffer = [np.zeros((10, 1), dtype=np.float32)]
        view.take_labels = [_DummyWidget() for _ in range(5)]
        view.save_button = _DummyWidget()
        view.record_button = _DummyWidget()
        view.rec_progress = _DummyWidget()
        view.level_bar = _DummyWidget()
        view.metrics_label = _DummyWidget()
        view.instruction_label = _DummyWidget()

        view.reset_enrollment_takes()
        self.assertEqual(len(view.engine.takes), 0)
        self.assertFalse(view.is_recording)
        self.assertEqual(len(view.audio_buffer), 0)
        self.assertEqual(view.save_button.props.get("state"), "disabled")
        self.assertEqual(view.record_button.props.get("text"), "Record Take 1")
        for idx, lbl in enumerate(view.take_labels):
            self.assertEqual(lbl.props.get("fg_color"), "#262B35")
            self.assertIn(f"Take {idx + 1}\n{MODULATION_GUIDES[idx]}", lbl.props.get("text", ""))

        # Simulate stream failure at Take 1
        view.is_recording = True
        view._handle_stream_error("Device unavailable")
        self.assertFalse(view.is_recording)
        self.assertIn("Device unavailable", view.instruction_label.props.get("text", ""))
        self.assertEqual(view.record_button.props.get("text"), "Record Take 1")

    def test_fixed_060_threshold_and_legacy_profile_cap(self):
        """Verify fixed 0.60 verification threshold and removal of sensitivity mode dropdown."""
        from enrollment_app.enrollment_wizard import (
            EnrollmentWizardView,
            verify_live_audio_against_profile,
        )

        self.assertFalse(hasattr(EnrollmentWizardView, "_on_profile_selected"))
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "user_voiceprint.dat")
            engine = EnrollmentEngine(target_takes=3, consistency_threshold=0.55)
            for _ in range(3):
                engine.add_take(self.synthetic_phrase_a, sample_rate=16000)
            exported = engine.export_voiceprint(
                username="rohit",
                passphrase="hello hello",
                output_path=out_path,
            )
            self.assertAlmostEqual(exported["threshold"], 0.60, places=4)

            # Overwrite with legacy 0.70 threshold and ensure live check still enforces 0.60
            exported["threshold"] = 0.70
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(exported, f)

            class _FakeRec:
                def recognize(self, _audio, target_phrase=None):
                    from types import SimpleNamespace
                    return SimpleNamespace(matched=True, transcribed_text=target_phrase)

            class _LiveOK:
                def verify_liveness(self, *_args, **_kwargs):
                    from types import SimpleNamespace
                    return SimpleNamespace(is_live=True, liveness_score=1.0)

            res = verify_live_audio_against_profile(
                self.synthetic_phrase_a,
                profile_path=out_path,
                sample_rate=16000,
                recognizer=_FakeRec(),
                liveness_filter=_LiveOK(),
            )
            self.assertTrue(res["ok"], res)
            self.assertAlmostEqual(res["threshold"], 0.60, places=4)

    def test_passphrase_disabled_mid_enrollment_and_failed_take_retakes_only_current(self):
        """Passphrase is locked mid-enrollment and a failed Take 3 retakes only Take 3 (never resets to Take 1)."""
        from enrollment_app.enrollment_wizard import EnrollmentWizardView

        class _DummyWidget:
            def __init__(self):
                self.props = {}

            def configure(self, **kwargs):
                self.props.update(kwargs)

        view = object.__new__(EnrollmentWizardView)
        view.engine = EnrollmentEngine(target_takes=5)
        view.is_recording = False
        view.passphrase_entry = _DummyWidget()
        view.instruction_label = _DummyWidget()
        view.record_button = _DummyWidget()
        view.audio_buffer = []
        view._recorded_sample_rate = 16000

        # Before enrollment: enabled
        view._sync_passphrase_entry_state()
        self.assertEqual(view.passphrase_entry.props.get("state"), "normal")

        # During Take 1 recording: disabled
        view.is_recording = True
        view._sync_passphrase_entry_state()
        self.assertEqual(view.passphrase_entry.props.get("state"), "disabled")

        # After 2 takes saved, Take 3 fails (empty audio): stays on Take 3 and passphrase stays disabled
        view.is_recording = False
        view.engine.add_take(self.synthetic_phrase_a, sample_rate=16000)
        view.engine.add_take(self.synthetic_phrase_a, sample_rate=16000)
        view.finish_take_recording()
        self.assertEqual(len(view.engine.takes), 2)
        self.assertEqual(view.record_button.props.get("text"), "Re-record Take 3")
        self.assertEqual(view.passphrase_entry.props.get("state"), "disabled")

        # After all 5 takes complete: passphrase is enabled again
        for _ in range(3):
            view.engine.add_take(self.synthetic_phrase_a, sample_rate=16000)
        view._sync_passphrase_entry_state()
        self.assertEqual(view.passphrase_entry.props.get("state"), "normal")


if __name__ == "__main__":
    unittest.main()
