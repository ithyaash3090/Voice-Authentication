"""
Verification CLI tool: Authenticates live voice against enrolled user_voiceprint.dat
Checks:
1. Exact passphrase match using PhraseRecognizer (Vosk offline ASR).
2. Single-voice verification / overlap detection.
3. Speaker identity cosine similarity against enrolled ECAPA-TDNN embedding.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import numpy as np

from core_engine.audio_capture import AudioCaptureEngine, AudioConfig
from core_engine.anti_spoofing import SpectralLivenessFilter
from core_engine.phrase_recognizer import PhraseRecognizer
from core_engine.speaker_verifier import SpeakerVerifier, VoiceprintProfile
from enrollment_app.enrollment_wizard import detect_voice_overlap, speak_voice_prompt, stop_voice_prompt


def speak_sync(text: str):
    """Speak voice guidance synchronously so speech finishes before microphone recording starts."""
    stop_voice_prompt()
    try:
        clean_text = text.replace("'", "").replace('"', "").replace("`", "")
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{clean_text}')"
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass


def run_verification(profile_path: str = "user_voiceprint.dat", device_index: int | None = None) -> bool:
    if not os.path.exists(profile_path):
        print(f"Error: Profile '{profile_path}' not found. Please enroll first.")
        return False

    with open(profile_path, "r", encoding="utf-8") as f:
        profile = json.load(f)

    profile_obj = VoiceprintProfile.from_dict(profile)
    target_user = profile_obj.username
    expected_phrase = profile_obj.passphrase
    threshold = min(float(profile_obj.threshold), 0.65)

    print("=" * 60)
    print("VOICE AUTHENTICATION VERIFIER")
    print("=" * 60)
    print(f"Enrolled User     : {target_user}")
    print(f"Expected Phrase   : '{expected_phrase}'")
    print(f"Match Threshold   : {threshold}")
    print("=" * 60)

    # Initialize engines
    print("[1/4] Loading offline models (Vosk ASR, ECAPA-TDNN, and Anti-Spoofing Filter)...")
    recognizer = PhraseRecognizer()
    verifier = SpeakerVerifier()
    liveness_filter = SpectralLivenessFilter(sample_rate=16000)
    capture_engine = AudioCaptureEngine(AudioConfig(sample_rate=16000))

    # Silent visual prompt only - do not speak the passphrase over speakers
    prompt_msg = "Ready to authenticate."
    print(f"\n{prompt_msg} Please speak your passphrase clearly into the microphone.")

    print("\nRecording for 4 seconds... Speak now!")
    result = capture_engine.record_phrase(max_duration=4.0, device_index=device_index)

    if len(result.float_data) < 8000:
        msg = "No speech detected. Please speak clearly into the microphone."
        print(f"REJECTED: {msg}")
        speak_voice_prompt(msg)
        return False

    # Check 1: Single voice overlap detection
    print("\n[Check 1/4] Checking audio purity and competing voices...")
    is_overlapped, overlap_score = detect_voice_overlap(result.float_data, sample_rate=16000)
    if is_overlapped:
        msg = "Authentication failed. Only one voice should be present. Please speak alone."
        print(f"REJECTED: Competing voices or overlap detected (score: {overlap_score:.2f}).")
        speak_voice_prompt(msg)
        return False
    print("  PASSED: Single voice confirmed.")

    # Check 2: Strict Exact Passphrase recognition
    print("\n[Check 2/4] Checking exact spoken passphrase...")
    match_res = recognizer.recognize(result.pcm_bytes, target_phrase=expected_phrase, threshold=0.82)
    heard_text = match_res.transcribed_text or "unrecognized speech"
    print(f"  Heard text: '{heard_text}'")

    if not match_res.matched:
        msg = f"Authentication failed. Say the exact same phrase for confirmation: {expected_phrase}"
        print(f"REJECTED: Passphrase mismatch. Expected '{expected_phrase}', heard '{heard_text}' (score: {match_res.confidence:.2f}).")
        speak_voice_prompt(msg)
        return False
    print(f"  PASSED: Passphrase confirmed (confidence: {match_res.confidence:.2f}).")

    # Check 3: Multi-Modulation Voice Identity verification
    print(f"\n[Check 3/4] Checking speaker voice biometric identity ({len(profile_obj.template_arrays)} modulation templates)...")
    is_verified, score = verifier.verify_speaker(result, profile_obj, threshold=threshold)
    print(f"  Similarity score: {score:.4f} (Threshold: {threshold:.4f})")

    if not is_verified:
        msg = "Access denied. Voice biometric identity did not match enrolled profile."
        print(f"\nREJECTED: {msg}")
        speak_voice_prompt(msg)
        return False
    print("  PASSED: Speaker identity confirmed.")

    # Check 4: Anti-Spoofing & Spectral Liveness Filter
    print("\n[Check 4/4] Verifying acoustic liveness (anti-replay filter)...")
    liveness_res = liveness_filter.analyze_liveness(result.float_data, sample_rate=16000)
    print(f"  Liveness score : {liveness_res.liveness_score:.3f} (Threshold: {liveness_filter.liveness_threshold:.2f})")
    print(f"  Spectral Roll-off: {liveness_res.metrics.get('rolloff_85_hz', 0.0):.0f} Hz")
    if liveness_res.is_spoof:
        msg = "Access denied. Replay attack or synthetic loudspeaker playback detected."
        print(f"\nREJECTED: {msg} ({liveness_res.reason})")
        speak_voice_prompt("Replay attack detected. Live voice required.")
        return False
    print("  PASSED: Live authentic human voice confirmed.")

    msg = f"Access granted. Welcome, {target_user}."
    print(f"\nSUCCESS: {msg}")
    speak_voice_prompt(msg)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Authenticate against enrolled user voiceprint profile.")
    parser.add_argument("--profile", default="user_voiceprint.dat", help="Path to user_voiceprint.dat")
    parser.add_argument("--device", type=int, default=None, help="Input audio device index")
    args = parser.parse_args()

    success = run_verification(profile_path=args.profile, device_index=args.device)
    sys.exit(0 if success else 1)
