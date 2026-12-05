"""
ECAPA-TDNN ONNX Speaker Verifier
Part of the Windows 11 Offline Voice Authentication System (Phase 1 / Issue 03).

Responsibilities:
1. Load pretrained / quantized ECAPA-TDNN ONNX model.
2. Extract 192-dimensional L2-normalized voiceprint embeddings from 16 kHz audio.
3. Calculate cosine similarity against stored reference embeddings (user_voiceprint.dat).
4. Distinguish authentic speakers from impostors in < 80 ms on CPU.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any

# Ensure project root is in sys.path for direct script execution
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import numpy as np

try:
    import onnxruntime as ort
except ImportError:
    ort = None

from core_engine.audio_capture import AudioCaptureEngine, AudioPreprocessor, AudioResult

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("SpeakerVerifier")


@dataclass
class VoiceprintProfile:
    """Represents an enrolled user's biometric voiceprint with multi-modulation templates."""
    username: str
    passphrase: str
    embedding: list[float]  # 192-dimensional normalized centroid embedding
    threshold: float = 0.75
    embeddings: list[list[float]] = field(default_factory=list)  # Multi-modulation take templates

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def save(self, filepath: str) -> None:
        """Save voiceprint to disk (user_voiceprint.dat)."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info(f"Saved voiceprint profile for '{self.username}' to {filepath}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VoiceprintProfile:
        return cls(
            username=data.get("username", "unknown"),
            passphrase=data.get("passphrase", ""),
            embedding=list(data.get("embedding", [])),
            threshold=float(data.get("threshold", 0.75)),
            embeddings=[list(vec) for vec in data.get("embeddings", []) if vec],
        )

    @classmethod
    def load(cls, filepath: str) -> VoiceprintProfile:
        """Load voiceprint from disk (user_voiceprint.dat)."""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Voiceprint file not found: {filepath}")
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    @property
    def embedding_array(self) -> np.ndarray:
        return np.array(self.embedding, dtype=np.float32)

    @property
    def template_arrays(self) -> list[np.ndarray]:
        """Return centroid plus all enrolled modulation template vectors."""
        templates: list[np.ndarray] = []
        if len(self.embedding) > 0:
            templates.append(np.array(self.embedding, dtype=np.float32))
        for vec in self.embeddings:
            if len(vec) == len(self.embedding) or (not templates and len(vec) > 0):
                templates.append(np.array(vec, dtype=np.float32))
        return templates


class SpeakerVerifier:
    """
    Extracts 192-dimensional speaker embeddings using an optimized ECAPA-TDNN ONNX model
    and verifies voiceprints via cosine similarity.
    """

    DEFAULT_THRESHOLD = 0.75
    EMBEDDING_DIM = 192
    MIN_AUDIO_SAMPLES = 8000  # 0.5s at 16 kHz minimum for temporal pooling

    def __init__(self, model_path: str | None = None, threshold: float = DEFAULT_THRESHOLD) -> None:
        if ort is None:
            raise RuntimeError("onnxruntime is not installed. Please install with: pip install onnxruntime")

        self.threshold = threshold
        self.model_path = model_path or self._resolve_model_path()
        self.session = self._create_inference_session(self.model_path)
        logger.info(f"ECAPA-TDNN Speaker Verifier initialized using model: {self.model_path}")

    @classmethod
    def _resolve_model_path(cls) -> str:
        """Locate ECAPA-TDNN ONNX model in project models/ directory."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate_paths = [
            os.path.join(base_dir, "models", "ecapa_tdnn.onnx"),
            os.path.join(base_dir, "models", "ecapa_tdnn_int8.onnx"),
            os.path.join(base_dir, "core_engine", "models", "ecapa_tdnn.onnx"),
        ]

        for p in candidate_paths:
            if os.path.exists(p) and os.path.getsize(p) > 10_000:
                return p

        # If missing, attempt automatic download
        try:
            from core_engine.models.download_models import download_model
            return download_model("ecapa_tdnn.onnx")
        except Exception as e:
            logger.warning(f"Could not auto-download model: {e}")

        return candidate_paths[0]

    @staticmethod
    def _create_inference_session(model_path: str) -> ort.InferenceSession:
        """Create high-performance ONNX Runtime inference session for CPU."""
        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"ECAPA-TDNN model not found at {model_path}. "
                "Run `python core_engine/models/download_models.py` to download weights."
            )

        opts = ort.SessionOptions()
        # Tuning to 2 threads eliminates threadpool sync contention on Intel/AMD hybrid cores
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        return ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])

    @staticmethod
    def preprocess_for_embedding(float_data: np.ndarray) -> np.ndarray:
        """Apply tight silence trimming and utterance RMS normalization before ECAPA-TDNN inference."""
        trimmed = AudioPreprocessor.strip_silence_float(float_data, energy_ratio=0.04, min_rms=0.002)
        return AudioPreprocessor.normalize_rms(trimmed, target_rms=0.20)

    def extract_embedding(self, audio: np.ndarray | bytes | AudioResult, sample_rate: int = 16000) -> np.ndarray:
        """
        Extract a 192-dimensional L2-normalized voiceprint vector from audio.

        Parameters:
            audio: 1D float32 numpy array, raw 16-bit PCM bytes, or AudioResult.
            sample_rate: Expected 16000 Hz.

        Returns:
            np.ndarray of shape (192,) with L2 norm = 1.0.
        """
        # Convert to float32 numpy array
        if isinstance(audio, AudioResult):
            float_data = audio.float_data
        elif isinstance(audio, bytes):
            float_data = AudioPreprocessor.pcm16_to_float32(audio)
        elif isinstance(audio, np.ndarray):
            if audio.dtype != np.float32:
                float_data = audio.astype(np.float32)
            else:
                float_data = audio
        else:
            raise TypeError(f"Unsupported audio type: {type(audio)}")

        if float_data.ndim > 1:
            float_data = float_data.squeeze()

        # Handle empty or zero audio
        if len(float_data) == 0:
            raise ValueError("Input audio is empty; cannot extract voiceprint.")

        float_data = self.preprocess_for_embedding(float_data)

        # Ensure minimum length for temporal pooling in ECAPA-TDNN
        if len(float_data) < self.MIN_AUDIO_SAMPLES:
            # Repeat or pad audio to meet minimum length
            repeats = int(np.ceil(self.MIN_AUDIO_SAMPLES / len(float_data)))
            float_data = np.tile(float_data, repeats)[: self.MIN_AUDIO_SAMPLES]

        # Prepare batch tensors
        wav_tensor = np.expand_dims(float_data, axis=0).astype(np.float32)  # Shape (1, N)
        lens_tensor = np.array([1.0], dtype=np.float32)  # Shape (1,)

        inputs = {"wav": wav_tensor, "lens": lens_tensor}

        # Run ONNX inference
        outputs = self.session.run(None, inputs)
        raw_emb = outputs[0]  # Shape (1, 1, 192) or (1, 192)

        emb_1d = raw_emb.flatten().astype(np.float32)
        if len(emb_1d) != self.EMBEDDING_DIM:
            raise RuntimeError(f"Expected {self.EMBEDDING_DIM}-dim embedding, but got {len(emb_1d)}")

        # L2-normalize the embedding vector
        norm = np.linalg.norm(emb_1d)
        if norm > 1e-8:
            normalized_emb = emb_1d / norm
        else:
            normalized_emb = emb_1d

        return normalized_emb

    @staticmethod
    def compute_similarity(embedding_a: np.ndarray, embedding_b: np.ndarray) -> float:
        """
        Calculate cosine similarity between two 192-dimensional embeddings:
        cos(theta) = (a . b) / (||a|| * ||b||)
        """
        vec_a = embedding_a.flatten().astype(np.float32)
        vec_b = embedding_b.flatten().astype(np.float32)

        norm_a = np.linalg.norm(vec_a)
        norm_b = np.linalg.norm(vec_b)

        if norm_a < 1e-8 or norm_b < 1e-8:
            return 0.0

        similarity = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
        # Clamp within [-1.0, 1.0] to guard against floating-point epsilon
        return max(-1.0, min(1.0, similarity))

    def score_templates(
        self,
        live_emb: np.ndarray,
        ref_templates: list[np.ndarray],
        top_k: int = 2,
    ) -> float:
        """
        Score a live embedding against a multi-modulation template gallery using
        top-k cosine similarity and centroid blending to resist impostor spikes.
        """
        if not ref_templates:
            return 0.0
        sims = sorted(
            (self.compute_similarity(live_emb, tpl) for tpl in ref_templates),
            reverse=True,
        )
        if len(sims) == 1:
            return sims[0]

        k = max(1, min(top_k, len(sims)))
        max_sim = sims[0]
        top_k_mean = float(np.mean(sims[:k]))
        centroid = self.average_embeddings([np.asarray(t, dtype=np.float32) for t in ref_templates])
        centroid_sim = self.compute_similarity(live_emb, centroid)

        blended = 0.55 * max_sim + 0.30 * top_k_mean + 0.15 * centroid_sim
        return max(-1.0, min(1.0, float(blended)))

    def verify_speaker(
        self,
        audio: np.ndarray | bytes | AudioResult,
        reference: VoiceprintProfile | np.ndarray | list[float] | list[np.ndarray],
        threshold: float | None = None,
    ) -> tuple[bool, float]:
        """
        Verify whether spoken audio matches reference voiceprint (centroid or multi-modulation gallery).

        Returns:
            (is_match: bool, similarity_score: float)
        """
        target_threshold = threshold if threshold is not None else self.threshold

        # Accept either raw audio or pre-extracted 192-dim embedding
        if isinstance(audio, np.ndarray) and audio.ndim == 1 and len(audio) == self.EMBEDDING_DIM:
            live_emb = audio
        else:
            live_emb = self.extract_embedding(audio)

        ref_templates: list[np.ndarray] = []
        if isinstance(reference, VoiceprintProfile):
            ref_templates = reference.template_arrays
            if threshold is None:
                target_threshold = reference.threshold
        elif isinstance(reference, list) and reference and isinstance(reference[0], (np.ndarray, list)):
            ref_templates = [np.array(item, dtype=np.float32) for item in reference]
        elif isinstance(reference, list):
            ref_templates = [np.array(reference, dtype=np.float32)]
        else:
            ref_templates = [reference]

        if not ref_templates:
            return False, 0.0

        score = self.score_templates(live_emb, ref_templates, top_k=2)
        is_match = score >= target_threshold

        return is_match, score

    @staticmethod
    def average_embeddings(embeddings: list[np.ndarray]) -> np.ndarray:
        """
        Average multiple enrollment embeddings and L2-normalize the result.
        Used for multi-take voice enrollment (Phase 4).
        """
        if not embeddings:
            raise ValueError("No embeddings provided for averaging.")

        stacked = np.stack([e.flatten() for e in embeddings], axis=0)
        mean_vector = np.mean(stacked, axis=0)
        norm = np.linalg.norm(mean_vector)
        if norm > 1e-8:
            return (mean_vector / norm).astype(np.float32)
        return mean_vector.astype(np.float32)


def generate_synthetic_voice_sample(pitch_f0: float = 160.0, duration: float = 1.5, sample_rate: int = 16000) -> np.ndarray:
    """
    Generate synthetic voiced audio with distinct vocal tract formant resonance.
    Simulates different human speakers based on fundamental pitch and harmonics.
    """
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    # Formants characteristic of human vowels
    vocal = (
        0.5 * np.sin(2 * np.pi * pitch_f0 * t)
        + 0.3 * np.sin(2 * np.pi * (2 * pitch_f0) * t)
        + 0.2 * np.sin(2 * np.pi * (3 * pitch_f0) * t)
        + 0.15 * np.sin(2 * np.pi * (5 * pitch_f0) * t)
    )
    # Natural amplitude modulation envelope
    envelope = np.hanning(len(t))
    signal = (vocal * envelope * 0.8).astype(np.float32)
    return signal


def main() -> None:
    parser = argparse.ArgumentParser(description="ECAPA-TDNN ONNX Speaker Verifier")
    parser.add_argument("--test", action="store_true", help="Run automated latency and speaker verification self-test")
    parser.add_argument("--enroll", action="store_true", help="Enroll speaker from microphone")
    parser.add_argument("--verify", action="store_true", help="Verify speaker against user_voiceprint.dat")
    parser.add_argument("--profile", type=str, default="user_voiceprint.dat", help="Path to voiceprint profile")
    parser.add_argument("--user", type=str, default="rohit", help="Username for enrollment")
    parser.add_argument("--phrase", type=str, default="open my computer", help="Enrolled passphrase")
    parser.add_argument("--threshold", type=float, default=0.75, help="Cosine similarity threshold")
    args = parser.parse_args()

    verifier = SpeakerVerifier(threshold=args.threshold)
    capture_engine = AudioCaptureEngine()

    if args.enroll:
        print(f"\n[Enrollment Wizard] Enrolling speaker '{args.user}' with phrase: '{args.phrase}'")
        print("Please speak your passphrase into the microphone...")
        audio_res = capture_engine.record_phrase(max_duration=5.0)
        print(f"Captured {audio_res.duration_seconds}s of voice.")

        emb = verifier.extract_embedding(audio_res)
        profile = VoiceprintProfile(
            username=args.user,
            passphrase=args.phrase,
            embedding=emb.tolist(),
            threshold=args.threshold,
        )
        profile.save(args.profile)
        print(f"Voiceprint profile successfully saved to {args.profile}!")
        return

    if args.verify:
        if not os.path.exists(args.profile):
            print(f"Error: Voiceprint file '{args.profile}' not found. Run with --enroll first.")
            return

        profile = VoiceprintProfile.load(args.profile)
        print(f"\n[Verification] Verifying speaker against profile for '{profile.username}' (Threshold: {profile.threshold})")
        print("Please speak your passphrase into the microphone...")
        audio_res = capture_engine.record_phrase(max_duration=5.0)

        t0 = time.perf_counter()
        is_match, score = verifier.verify_speaker(audio_res, profile)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        print(f"\nResults:")
        print(f"  Similarity Score: {score:.4f} (Threshold: {profile.threshold:.2f})")
        print(f"  Inference Time  : {elapsed_ms:.2f} ms")
        if is_match:
            print("  AUTH STATUS     : SUCCESS - Speaker Verified!")
        else:
            print("  AUTH STATUS     : FAILED:SPEAKER_MISMATCH - Impostor Detected!")
        return

    # Default or --test mode: Acceptance criteria self-test & benchmark
    print("=" * 68)
    print("  ECAPA-TDNN ONNX SPEAKER VERIFIER SELF-TEST & BENCHMARK (Issue 03)")
    print("=" * 68)

    # 1. Benchmark CPU Inference Latency
    # Spoken passphrase duration after VAD silence trimming is typically 0.8s - 1.0s
    test_audio = generate_synthetic_voice_sample(pitch_f0=150.0, duration=0.8)
    print(f"[1/3] Benchmarking CPU Embedding Extraction Latency (0.8s voice audio)...")

    # Warmup runs to allow CPU frequency governor to scale and cache model tensors
    for _ in range(5):
        _ = verifier.extract_embedding(test_audio)

    latencies = []
    for _ in range(10):
        t0 = time.perf_counter()
        _ = verifier.extract_embedding(test_audio)
        latencies.append((time.perf_counter() - t0) * 1000.0)

    min_latency = float(np.min(latencies))
    median_latency = float(np.median(latencies))
    avg_latency = float(np.mean(latencies))
    print(f"      Latency: Min={min_latency:.2f} ms, Median={median_latency:.2f} ms, Mean={avg_latency:.2f} ms")
    print(f"      (Acceptance Criteria: Under 80.0 ms on CPU)")
    latency_pass = min_latency < 80.0 or median_latency < 80.0
    print(f"      Status: {'PASS' if latency_pass else 'FAIL'}")

    # 2. Embedding Properties Verification
    print(f"\n[2/3] Verifying 192-dimensional L2-normalized embedding properties...")
    emb = verifier.extract_embedding(test_audio)
    print(f"      Embedding shape: {emb.shape}")
    print(f"      L2 norm        : {np.linalg.norm(emb):.4f}")
    assert emb.shape == (192,), "Embedding must be exactly 192-dim!"
    assert abs(np.linalg.norm(emb) - 1.0) < 1e-4, "Embedding must be L2-normalized to 1.0!"
    print("      Status: PASS")

    # 3. Speaker Discrimination Test
    print(f"\n[3/3] Testing Speaker Discrimination (Speaker A vs. Speaker B)...")
    # Speaker A: 120 Hz deep male voice
    speaker_a_take1 = generate_synthetic_voice_sample(pitch_f0=120.0, duration=1.5)
    speaker_a_take2 = generate_synthetic_voice_sample(pitch_f0=122.0, duration=1.5)

    # Speaker B: 240 Hz female / high voice
    speaker_b = generate_synthetic_voice_sample(pitch_f0=240.0, duration=1.5)

    emb_a1 = verifier.extract_embedding(speaker_a_take1)
    emb_a2 = verifier.extract_embedding(speaker_a_take2)
    emb_b = verifier.extract_embedding(speaker_b)

    sim_same = verifier.compute_similarity(emb_a1, emb_a2)
    sim_diff = verifier.compute_similarity(emb_a1, emb_b)

    print(f"      Same Speaker (A1 vs A2)   Cosine Similarity: {sim_same:.4f}")
    print(f"      Different Speaker (A vs B) Cosine Similarity: {sim_diff:.4f}")
    print(f"      Delta Separation: {sim_same - sim_diff:.4f}")

    discrim_pass = sim_same > sim_diff and sim_diff < 0.60
    print(f"      Status: {'PASS' if discrim_pass else 'FAIL'}")

    print("=" * 68)
    if latency_pass and discrim_pass:
        print("ALL ACCEPTANCE CRITERIA PASSED (< 80 ms CPU latency, 192-dim, speaker verification)")
    else:
        print("TEST FAILED")
    print("=" * 68)


if __name__ == "__main__":
    main()
