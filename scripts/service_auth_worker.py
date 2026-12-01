"""
scripts/service_auth_worker.py - Persistent Headless Voice Verification Worker
Runs as a child process of VoiceAuthService (LocalSystem) to keep offline ONNX/Vosk
models warm in memory and verify captured pre-logon PCM utterances in < 300 ms.
"""

import json
import os
import sys
import wave
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core_engine.anti_spoofing import SpectralLivenessFilter
from core_engine.audio_capture import AudioCaptureEngine, AudioConfig
from core_engine.phrase_recognizer import PhraseRecognizer
from core_engine.speaker_verifier import SpeakerVerifier
from enrollment_app.enrollment_wizard import detect_voice_overlap


class HeadlessAuthWorker:
    def __init__(self, profile_path: str):
        self.profile_path = profile_path
        self.profile_mtime = None
        self.username = ""
        self.passphrase = ""
        self.target_embedding = None
        self.threshold = 0.78

        self.capture_engine = AudioCaptureEngine(AudioConfig(sample_rate=16000))
        self.recognizer = PhraseRecognizer()
        self.verifier = SpeakerVerifier()
        self.liveness_filter = SpectralLivenessFilter(sample_rate=16000)

    def _reload_profile_if_needed(self) -> bool:
        if not os.path.exists(self.profile_path):
            return False
        mtime = os.path.getmtime(self.profile_path)
        if self.profile_mtime != mtime or self.target_embedding is None:
            with open(self.profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
            self.username = str(profile.get("username", "")).strip()
            self.passphrase = str(profile.get("passphrase", "")).strip()
            self.target_embedding = np.array(profile.get("embedding", []), dtype=np.float32)
            self.threshold = float(profile.get("threshold", 0.78))
            self.profile_mtime = mtime
        return bool(self.username and self.passphrase and self.target_embedding is not None and self.target_embedding.size > 0)

    def verify_wav(self, wav_path: str) -> str:
        try:
            if not self._reload_profile_if_needed():
                return "FAIL:NO_PROFILE"

            if not os.path.exists(wav_path):
                return "FAIL:NO_SPEECH"

            with wave.open(wav_path, "rb") as wf:
                raw_pcm = wf.readframes(wf.getnframes())

            if len(raw_pcm) < 3200:
                return "FAIL:NO_SPEECH"

            result = self.capture_engine.process_raw_pcm(raw_pcm)
            if not result.speech_detected or len(result.float_data) < 8000:
                return "FAIL:NO_SPEECH"

            # 1. Single speaker / overlap guard
            is_overlapped, _ = detect_voice_overlap(result.float_data, sample_rate=16000)
            if is_overlapped:
                return "FAIL:MULTI_VOICE"

            # 2. Offline Vosk passphrase match
            match_res = self.recognizer.recognize(result.pcm_bytes, target_phrase=self.passphrase)
            if not match_res.matched:
                return "FAIL:PHRASE_MISMATCH"

            # 3. ECAPA-TDNN speaker embedding verification
            is_verified, _ = self.verifier.verify_speaker(
                result, self.target_embedding, threshold=self.threshold
            )
            if not is_verified:
                return "FAIL:SPEAKER_MISMATCH"

            # 4. Anti-spoofing spectral liveness filter
            liveness_res = self.liveness_filter.analyze_liveness(result.float_data, sample_rate=16000)
            if liveness_res.is_spoof:
                return "FAIL:SPOOF_DETECTED"

            return f"OK:{self.username}"
        except Exception:
            return "FAIL:SERVICE_ERROR"


def main():
    default_profile = os.path.join(BASE_DIR, "user_voiceprint.dat")
    worker = HeadlessAuthWorker(profile_path=default_profile)
    sys.stdout.write("READY\n")
    sys.stdout.flush()

    while True:
        line = sys.stdin.readline()
        if not line:
            break
        cmd = line.strip()
        if not cmd:
            continue
        if cmd == "EXIT":
            break
        if cmd == "PING":
            sys.stdout.write("PONG\n")
            sys.stdout.flush()
            continue
        if cmd.startswith("VERIFY:"):
            wav_path = cmd[len("VERIFY:"):].strip()
            outcome = worker.verify_wav(wav_path)
            sys.stdout.write(outcome + "\n")
            sys.stdout.flush()
        else:
            sys.stdout.write("FAIL:UNKNOWN_CMD\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
