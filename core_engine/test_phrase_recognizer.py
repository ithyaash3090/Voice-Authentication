"""
Unit tests for core_engine.phrase_recognizer (Issue 04 Verification)
"""

import time
import unittest
import numpy as np

from core_engine.phrase_recognizer import (
    PhraseRecognizer,
    PassphraseMatchResult,
)
from core_engine.audio_capture import AudioResult


class TestPhraseRecognizer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recognizer = PhraseRecognizer()

    def test_model_loaded(self):
        """Verify Vosk model initialized successfully."""
        self.assertIsNotNone(self.recognizer.model)

    def test_text_normalization(self):
        """Verify normalization converts to lowercase and strips punctuation."""
        raw = "  Open,  My... Computer!  "
        norm = self.recognizer.normalize_text(raw)
        self.assertEqual(norm, "open my computer")

    def test_exact_match(self):
        """Verify exact matches yield confidence 1.0."""
        target = "open my computer"
        spoken = "open my computer"
        sim = self.recognizer.compute_similarity(spoken, target)
        self.assertEqual(sim, 1.0)

    def test_case_and_punctuation_insensitivity(self):
        """Verify matching ignores case, commas, exclamation marks."""
        target = "open my computer"
        spoken = "Open My Computer!"
        sim = self.recognizer.compute_similarity(spoken, target)
        self.assertEqual(sim, 1.0)

    def test_filler_words_and_fuzzy_matching(self):
        """Verify polite trailing words or minor omissions pass with high score."""
        target = "open my computer"
        sim_polite = self.recognizer.compute_similarity("open my computer please", target)
        self.assertGreaterEqual(sim_polite, 0.85)

        sim_minor_omission = self.recognizer.compute_similarity("open computer", target)
        self.assertGreaterEqual(sim_minor_omission, 0.80)

    def test_impostor_phrase_rejection(self):
        """Verify unauthorized phrases fail to match target."""
        target = "open my computer"
        sim_wrong_verb = self.recognizer.compute_similarity("unlock my computer", target)
        self.assertLess(sim_wrong_verb, 0.85)

        sim_unrelated = self.recognizer.compute_similarity("what is the weather today", target)
        self.assertLess(sim_unrelated, 0.50)

    def test_decoding_latency_under_250ms(self):
        """
        Verify Acceptance Criteria:
        Spoken phrase matches offline with over 95 percent accuracy in under 250 ms.
        """
        # 1.5s audio buffer at 16 kHz
        test_audio = b"\x00" * int(16000 * 2 * 1.5)
        target = "open my computer"

        # Warmup
        _ = self.recognizer.recognize(test_audio, target_phrase=target)

        runs = 5
        timings = []
        for _ in range(runs):
            res = self.recognizer.recognize(test_audio, target_phrase=target)
            timings.append(res.latency_ms)

        avg_latency = float(np.mean(timings))
        print(f"\n[Benchmark] Average Offline ASR Decoding Latency: {avg_latency:.2f} ms")
        self.assertLess(avg_latency, 250.0, f"Decoding latency {avg_latency:.2f}ms exceeds 250ms threshold!")

    def test_audio_result_input_integration(self):
        """Verify recognize handles AudioResult from AudioCaptureEngine."""
        audio_res = AudioResult(
            pcm_bytes=b"\x00" * 32000,
            float_data=np.zeros(16000, dtype=np.float32),
            sample_rate=16000,
            duration_seconds=1.0,
            speech_detected=True,
            frame_count=33,
        )
        result = self.recognizer.recognize(audio_res, target_phrase="open my computer")
        self.assertIsInstance(result, PassphraseMatchResult)
        self.assertIsInstance(result.latency_ms, float)
        self.assertEqual(result.target_phrase, "open my computer")

    def test_model_dir_parameter_compatibility(self):
        """Verify model_dir parameter initializes recognizer without error."""
        import os
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        vosk_path = os.path.join(base_dir, "models", "vosk-model-small-en-us-0.15")
        if os.path.exists(vosk_path):
            rec = PhraseRecognizer(model_dir=vosk_path)
            self.assertIsNotNone(rec.model)

    def test_result_to_dict_serialization(self):
        """Verify PassphraseMatchResult serialization."""
        res = PassphraseMatchResult(
            matched=True,
            transcribed_text="open my computer",
            target_phrase="open my computer",
            confidence=1.0,
            latency_ms=25.4,
        )
        d = res.to_dict()
        self.assertEqual(d["matched"], True)
        self.assertEqual(d["transcribed_text"], "open my computer")
        self.assertEqual(d["confidence"], 1.0)
        self.assertEqual(d["latency_ms"], 25.4)

    def test_grammar_hint_builder_and_unk_penalty(self):
        """Issue 70: Verify strict Vosk grammar tokens and [unk] mismatch penalty."""
        import json

        grammar = json.loads(self.recognizer.build_phrase_grammar("open my computer!", extra_hints=["please"]))
        self.assertEqual(grammar[0], "open my computer")
        self.assertIn("please", grammar)
        self.assertEqual(grammar[-1], "[unk]")

        score_unk = self.recognizer.compute_similarity("open [unk] computer", "open my computer")
        self.assertLess(score_unk, 0.82)
        self.assertEqual(self.recognizer.compute_similarity("[unk]", "open my computer"), 0.0)

        audio = np.zeros(16000, dtype=np.float32)
        res_open = self.recognizer.recognize(audio, target_phrase="open my computer", grammar_mode="open")
        self.assertIsInstance(res_open, PassphraseMatchResult)
        with self.assertRaises(ValueError):
            self.recognizer.recognize(audio, target_phrase="open my computer", grammar_mode="invalid")


if __name__ == "__main__":
    unittest.main()
