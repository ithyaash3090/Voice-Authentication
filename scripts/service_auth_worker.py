"""
scripts/service_auth_worker.py - Persistent Headless Voice Verification Worker
Runs as a child process of VoiceAuthService (LocalSystem) to keep offline ONNX/Vosk
models warm in memory and verify captured pre-logon PCM utterances in < 300 ms.
"""

import json
import os
import sys
import time
import wave
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core_engine.anti_spoofing import SpectralLivenessFilter
from core_engine.audio_capture import AudioCaptureEngine, AudioConfig
from core_engine.phrase_recognizer import PhraseRecognizer
from core_engine.speaker_verifier import SpeakerVerifier, VoiceprintProfile
from enrollment_app.enrollment_wizard import detect_voice_overlap


def _log_diag(message: str):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    try:
        log_path = os.path.join(BASE_DIR, "service", "auth_debug.log")
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(line + "\n")
    except Exception:
        pass
    print(line, file=sys.stderr, flush=True)


class HeadlessAuthWorker:
    def __init__(self, profile_path: str):
        self.profile_path = profile_path
        self.profile_mtime = None
        self.username = ""
        self.passphrase = ""
        self.target_embedding = None
        self.target_profile = None
        self.threshold = 0.78

        self.capture_engine = AudioCaptureEngine(AudioConfig(sample_rate=16000))
        # Strict exact-phrase check combined with modulation-tolerant multi-template speaker verification
        self.recognizer = PhraseRecognizer(min_confidence=0.82)
        self.verifier = SpeakerVerifier()
        self.liveness_filter = SpectralLivenessFilter(sample_rate=16000)

    def _reload_profile_if_needed(self) -> bool:
        if not os.path.exists(self.profile_path):
            return False
        st = os.stat(self.profile_path)
        sig = (st.st_mtime_ns, st.st_size)
        if self.profile_mtime != sig or self.target_profile is None:
            with open(self.profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
            self.target_profile = VoiceprintProfile.from_dict(profile)
            self.username = self.target_profile.username.strip()
            self.passphrase = self.target_profile.passphrase.strip()
            self.target_embedding = self.target_profile.embedding_array
            self.threshold = float(self.target_profile.threshold)
            self.profile_mtime = sig
            _log_diag(
                f"PROFILE_RELOAD: user='{self.username}', templates={len(self.target_profile.template_arrays)}, "
                f"threshold={self.threshold:.2f}"
            )
        return bool(self.username and self.passphrase and self.target_profile is not None and len(self.target_profile.template_arrays) > 0)

    def verify_wav(self, wav_path: str) -> str:
        try:
            if not self._reload_profile_if_needed():
                _log_diag("REJECT: NO_PROFILE")
                return "FAIL:NO_PROFILE"

            if not os.path.exists(wav_path):
                _log_diag("REJECT: NO_SPEECH (missing wav)")
                return "FAIL:NO_SPEECH"

            with wave.open(wav_path, "rb") as wf:
                raw_pcm = wf.readframes(wf.getnframes())

            if len(raw_pcm) < 3200:
                _log_diag(f"REJECT: NO_SPEECH (raw_pcm={len(raw_pcm)} bytes)")
                return "FAIL:NO_SPEECH"

            result = self.capture_engine.process_raw_pcm(raw_pcm)
            if not result.speech_detected or len(result.float_data) < 4800:
                _log_diag(f"REJECT: NO_SPEECH (vad={result.speech_detected}, samples={len(result.float_data)})")
                return "FAIL:NO_SPEECH"

            # 1. Single speaker / overlap guard (high threshold to avoid false room-echo rejection)
            is_overlapped, ov_score = detect_voice_overlap(result.float_data, sample_rate=16000)
            if is_overlapped and ov_score > 0.65:
                _log_diag(f"REJECT: MULTI_VOICE (score={ov_score:.3f})")
                return "FAIL:MULTI_VOICE"

            # 2. Strict Offline Vosk exact-passphrase match (>= 0.82 required)
            strict_phrase_threshold = 0.82
            match_res = self.recognizer.recognize(
                result.pcm_bytes,
                target_phrase=self.passphrase,
                threshold=strict_phrase_threshold,
            )
            if not match_res.matched or match_res.confidence < strict_phrase_threshold:
                _log_diag(
                    f"REJECT: PHRASE_MISMATCH (heard='{match_res.transcribed_text}', expected='{self.passphrase}', conf={match_res.confidence:.3f})"
                )
                return "FAIL:PHRASE_MISMATCH"

            # 3. ECAPA-TDNN multi-template speaker verification (matches any enrolled modulation of owner)
            effective_threshold = min(self.threshold, 0.65)
            is_verified, sim_score = self.verifier.verify_speaker(
                result, self.target_profile, threshold=effective_threshold
            )
            if not is_verified:
                _log_diag(
                    f"REJECT: SPEAKER_MISMATCH (sim={sim_score:.4f} < {effective_threshold:.4f}, heard='{match_res.transcribed_text}')"
                )
                return "FAIL:SPEAKER_MISMATCH"

            # 4. Anti-spoofing spectral liveness filter (blocks severe brickwall speaker replays)
            liveness_res = self.liveness_filter.analyze_liveness(result.float_data, sample_rate=16000)
            if liveness_res.is_spoof and liveness_res.liveness_score < 0.35:
                _log_diag(
                    f"REJECT: SPOOF_DETECTED (score={liveness_res.liveness_score:.3f}, metrics={liveness_res.metrics})"
                )
                return "FAIL:SPOOF_DETECTED"

            tpl_count = len(self.target_profile.template_arrays)
            _log_diag(
                f"ACCEPT: user='{self.username}', heard='{match_res.transcribed_text}' ({match_res.confidence:.2f}), "
                f"phrase_conf={match_res.confidence:.2f}, templates={tpl_count}, "
                f"sim={sim_score:.4f}/{effective_threshold:.2f}, liveness={liveness_res.liveness_score:.3f}"
            )
            return f"OK:{self.username}"
        except Exception as exc:
            _log_diag(f"REJECT: SERVICE_ERROR ({exc})")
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
