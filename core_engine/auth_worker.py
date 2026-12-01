"""
core_engine/auth_worker.py - Persistent Biometric Authentication Worker
Launched by VoiceAuthService.exe to keep offline AI models warm in RAM:
  - WebRTC VAD & AudioCaptureEngine (Issue 01)
  - ECAPA-TDNN ONNX SpeakerVerifier (Issue 03)
  - Offline Vosk PhraseRecognizer (Issue 04)
  - Spectral Liveness & Anti-Spoofing Filter (Issue 12)

Protocol over stdin/stdout (UTF-8 lines):
  Input : PING | VERIFY | EXIT
  Output: READY | RESULT:SUCCESS:<username> | RESULT:FAILED:<REASON>
All diagnostic logs go to stderr so stdout remains strictly machine-readable.
"""

from __future__ import annotations

import json
import os
import sys
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Redirect module loggers to stderr before importing engine classes
import logging
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] AuthWorker: %(message)s",
    datefmt="%H:%M:%S",
)

from core_engine.anti_spoofing import SpectralLivenessFilter
from core_engine.audio_capture import AudioCaptureEngine, AudioConfig, AudioResult
from core_engine.phrase_recognizer import PhraseRecognizer
from core_engine.speaker_verifier import SpeakerVerifier


class BiometricAuthWorker:
    def __init__(self, profile_path: str | None = None):
        self.profile_path = profile_path or os.path.join(BASE_DIR, "user_voiceprint.dat")
        self.recognizer = PhraseRecognizer()
        self.verifier = SpeakerVerifier()
        self.liveness_filter = SpectralLivenessFilter(sample_rate=16000)
        self.capture_engine = AudioCaptureEngine(AudioConfig(sample_rate=16000))

    def _load_profile(self) -> dict | None:
        if not os.path.exists(self.profile_path):
            return None
        with open(self.profile_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def evaluate_audio(self, captured: AudioResult) -> str:
        """Run full 4-stage biometric check on captured audio."""
        profile = self._load_profile()
        if not profile:
            return "RESULT:FAILED:NO_ENROLLED_PROFILE"

        username = str(profile.get("username", "user")).strip() or "user"
        expected_phrase = str(profile.get("passphrase", "")).strip()
        target_embedding = np.array(profile.get("embedding", []), dtype=np.float32)
        threshold = float(profile.get("threshold", 0.78))

        if len(captured.float_data) < 4800 or not captured.speech_detected:
            return "RESULT:FAILED:NO_SPEECH"

        # 1. Anti-Spoofing & Spectral Liveness Check (Issue 12)
        liveness_res = self.liveness_filter.analyze_liveness(captured.float_data, sample_rate=16000)
        if liveness_res.is_spoof:
            print(
                f"[AuthWorker] Spoof rejected: {liveness_res.reason}",
                file=sys.stderr,
                flush=True,
            )
            return "RESULT:FAILED:SPOOF_DETECTED"

        # 2. Offline Passphrase Recognition (Issue 04)
        if expected_phrase:
            phrase_res = self.recognizer.recognize(captured.pcm_bytes, target_phrase=expected_phrase)
            print(
                f"[AuthWorker] Phrase heard='{phrase_res.transcribed_text}', matched={phrase_res.matched}, conf={phrase_res.confidence:.2f}",
                file=sys.stderr,
                flush=True,
            )
            if not phrase_res.matched:
                return "RESULT:FAILED:PHRASE_MISMATCH"

        # 3. ECAPA-TDNN Speaker Identity Verification (Issue 03)
        is_verified, score = self.verifier.verify_speaker(
            captured, target_embedding, threshold=threshold
        )
        print(
            f"[AuthWorker] Speaker similarity={score:.4f} (threshold={threshold:.4f}), verified={is_verified}",
            file=sys.stderr,
            flush=True,
        )
        if not is_verified:
            return f"RESULT:FAILED:SPEAKER_MISMATCH:{score:.4f}"

        return f"RESULT:SUCCESS:{username}"

    def verify_live_microphone(self, max_duration: float = 4.5) -> str:
        """Capture from default microphone and verify."""
        try:
            captured = self.capture_engine.record_phrase(max_duration=max_duration)
            return self.evaluate_audio(captured)
        except Exception as exc:
            print(f"[AuthWorker] Capture/Verification error: {exc}", file=sys.stderr, flush=True)
            return "RESULT:FAILED:AUDIO_CAPTURE_ERROR"


def main():
    worker = BiometricAuthWorker()
    # Signal readiness once models are warm in memory
    print("READY", flush=True)

    for raw_line in sys.stdin:
        cmd = raw_line.strip().upper()
        if not cmd:
            continue
        if cmd == "PING":
            print("READY", flush=True)
        elif cmd == "VERIFY":
            result = worker.verify_live_microphone(max_duration=4.5)
            print(result, flush=True)
        elif cmd == "EXIT":
            break
        else:
            print("RESULT:FAILED:UNKNOWN_WORKER_CMD", flush=True)


if __name__ == "__main__":
    main()
