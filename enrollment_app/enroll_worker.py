"""
enrollment_app/enroll_worker.py - On-Demand Audio & AI Enrollment Worker
Invoked as a short-lived subprocess by the native C# VoiceAuth.exe desktop app
so ONNX/Vosk/Python memory (250+ MB) is completely freed when idle in the tray.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def _emit(obj: dict) -> None:
    print(json.dumps(obj), flush=True)


def cmd_list_mics() -> int:
    from enrollment_app.app import query_input_devices
    from enrollment_app.mic_config import resolve_preferred_device_index

    names, indices = query_input_devices()
    selected = resolve_preferred_device_index(names, indices)
    _emit({"ok": True, "devices": names, "indices": indices, "selected_index": selected})
    return 0


def cmd_test_mic(device_index: int | None, device_name: str = "") -> int:
    import numpy as np
    from enrollment_app.enrollment_wizard import record_audio_resilient
    from enrollment_app.mic_config import save_preferred_device

    audio = record_audio_resilient(device_index, duration_sec=2.0)
    if len(audio) == 0:
        _emit({"ok": False, "peak": 0.0, "rms": 0.0, "msg": "No audio captured from microphone."})
        return 0
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio))))
    ok = peak >= 0.004
    if ok and device_index is not None:
        save_preferred_device(device_index, device_name)
    msg = (
        f"Microphone verified (peak {peak:.2f}, RMS {rms:.3f} at 16000 Hz)."
        if ok
        else f"Signal too weak (peak {peak:.4f}). Check mic mute or pick another device."
    )
    _emit({"ok": ok, "peak": peak, "rms": rms, "msg": msg})
    return 0


def cmd_auto_detect() -> int:
    import numpy as np
    from enrollment_app.app import query_input_devices
    from enrollment_app.enrollment_wizard import record_audio_resilient
    from enrollment_app.mic_config import save_preferred_device

    names, indices = query_input_devices()
    best_idx = None
    best_name = ""
    best_peak = 0.0
    for name, idx in zip(names, indices):
        if idx is None:
            continue
        try:
            audio = record_audio_resilient(idx, duration_sec=0.8)
            peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
            if peak > best_peak:
                best_peak = peak
                best_idx = idx
                best_name = name
        except Exception:
            continue
    if best_idx is not None and best_peak >= 0.004:
        save_preferred_device(best_idx, best_name)
        _emit({"ok": True, "device_index": best_idx, "name": best_name, "peak": best_peak})
    else:
        _emit({"ok": False, "msg": "No active microphone signal detected. Speak during auto-detect."})
    return 0


def cmd_record_take(take: int, phrase: str, device_index: int | None, session_dir: str) -> int:
    import numpy as np
    from enrollment_app.enrollment_wizard import (
        EnrollmentEngine,
        detect_voice_overlap,
        record_audio_resilient,
    )

    os.makedirs(session_dir, exist_ok=True)
    clean_phrase = " ".join((phrase or "").strip().split())
    if len(clean_phrase) < 3:
        _emit({"type": "result", "ok": False, "msg": "Enter a passphrase of at least 3 characters."})
        return 0

    def _on_chunk(level: float, progress: float) -> None:
        _emit({"type": "level", "rms": round(level, 4), "progress": round(progress, 4)})

    audio = record_audio_resilient(device_index, duration_sec=2.8, on_chunk=_on_chunk)
    if len(audio) < 6400 or float(np.max(np.abs(audio))) < 0.008:
        _emit({"type": "result", "ok": False, "msg": f"Take {take}: Too quiet / no speech detected. Speak clearly."})
        return 0

    overlap, ratio = detect_voice_overlap(audio, sample_rate=16000)
    if overlap:
        _emit({"type": "result", "ok": False, "msg": f"Take {take}: Background speech/overlap detected ({ratio:.2f}). Retry in quiet spot."})
        return 0

    # Check phrase match via Vosk offline recognizer if available
    try:
        from core_engine.phrase_recognizer import PhraseRecognizer

        rec = PhraseRecognizer(model_path=os.path.join(BASE_DIR, "models", "vosk-model-small-en-us-0.15"))
        matched, heard, conf = rec.verify_phrase(audio, clean_phrase, sample_rate=16000)
        if not matched:
            _emit({"type": "result", "ok": False, "msg": f"Take {take}: Phrase mismatch (heard '{heard}'). Say '{clean_phrase}'."})
            return 0
    except Exception:
        pass

    # Check consistency against previously saved takes in this session
    engine = EnrollmentEngine(target_takes=5, consistency_threshold=0.55)
    for t_idx in range(1, 6):
        if t_idx == take:
            continue
        p = os.path.join(session_dir, f"take_{t_idx}.npy")
        if os.path.isfile(p):
            try:
                engine.add_take(np.load(p), sample_rate=16000)
            except Exception:
                pass
    engine.add_take(audio, sample_rate=16000)
    ok_cons, sims = engine.validate_consistency()
    if len(engine.takes) >= 2 and not ok_cons:
        _emit({"type": "result", "ok": False, "msg": f"Take {take}: Voiceprint didn't match earlier takes (min sim {min(sims):.2f}). Retry."})
        return 0

    np.save(os.path.join(session_dir, f"take_{take}.npy"), audio)
    completed = [i for i in range(1, 6) if os.path.isfile(os.path.join(session_dir, f"take_{i}.npy"))]
    _emit({
        "type": "result",
        "ok": True,
        "msg": f"Take {take} captured cleanly ({len(completed)}/5 complete).",
        "completed_takes": completed,
    })
    return 0


def cmd_finalize(phrase: str, session_dir: str) -> int:
    import numpy as np
    from enrollment_app.enrollment_wizard import EnrollmentEngine

    clean_phrase = " ".join((phrase or "").strip().split())
    engine = EnrollmentEngine(target_takes=5, consistency_threshold=0.55)
    for i in range(1, 6):
        p = os.path.join(session_dir, f"take_{i}.npy")
        if not os.path.isfile(p):
            _emit({"ok": False, "msg": f"Missing Take {i}. Record all 5 takes first."})
            return 0
        engine.add_take(np.load(p), sample_rate=16000)

    out_path = os.path.join(BASE_DIR, "user_voiceprint.dat")
    owner = os.environ.get("USERNAME", "owner")
    engine.export_voiceprint(phrase=clean_phrase, out_path=out_path, username=owner)
    _emit({"ok": True, "msg": f"Voiceprint saved for '{owner}' at {out_path}."})
    return 0


def cmd_live_test(device_index: int | None) -> int:
    from enrollment_app.enrollment_wizard import (
        record_audio_resilient,
        verify_live_audio_against_profile,
    )

    def _on_chunk(level: float, progress: float) -> None:
        _emit({"type": "level", "rms": round(level, 4), "progress": round(progress, 4)})

    audio = record_audio_resilient(device_index, duration_sec=2.8, on_chunk=_on_chunk)
    res = verify_live_audio_against_profile(audio, profile_path=os.path.join(BASE_DIR, "user_voiceprint.dat"))
    _emit({"type": "result", **res})
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="On-demand VoiceAuth enrollment/audio worker")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-mics")

    p_test = sub.add_parser("test-mic")
    p_test.add_argument("--device-index", type=int, default=None)
    p_test.add_argument("--device-name", default="")

    sub.add_parser("auto-detect")

    p_rec = sub.add_parser("record-take")
    p_rec.add_argument("--take", type=int, required=True)
    p_rec.add_argument("--phrase", required=True)
    p_rec.add_argument("--device-index", type=int, default=None)
    p_rec.add_argument("--session-dir", default=os.path.join(tempfile.gettempdir(), "voiceauth_enroll"))

    p_fin = sub.add_parser("finalize")
    p_fin.add_argument("--phrase", required=True)
    p_fin.add_argument("--session-dir", default=os.path.join(tempfile.gettempdir(), "voiceauth_enroll"))

    p_live = sub.add_parser("live-test")
    p_live.add_argument("--device-index", type=int, default=None)

    args = parser.parse_args()
    if args.cmd == "list-mics":
        return cmd_list_mics()
    if args.cmd == "test-mic":
        return cmd_test_mic(args.device_index, args.device_name)
    if args.cmd == "auto-detect":
        return cmd_auto_detect()
    if args.cmd == "record-take":
        return cmd_record_take(args.take, args.phrase, args.device_index, args.session_dir)
    if args.cmd == "finalize":
        return cmd_finalize(args.phrase, args.session_dir)
    if args.cmd == "live-test":
        return cmd_live_test(args.device_index)
    return 1


if __name__ == "__main__":
    sys.exit(main())
