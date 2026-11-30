"""
scripts/benchmark_cold_boot.py - Cold Boot Latency Benchmark (Issue 16)
Measures the cold-boot startup time of:
1. Windows Background Service daemon (Named Pipe listener binding).
2. ECAPA-TDNN ONNX Speaker Verifier inference session initialization.
3. Offline Vosk Phrase Recognizer acoustic model load.
4. Total system cold-start budget (Acceptance Criteria: < 1.50 seconds).
"""

import os
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def measure_model_cold_boot() -> dict:
    """Measure neural model initialization latency (ONNX session + Vosk acoustic model)."""
    script = (
        "import time\n"
        "from core_engine.speaker_verifier import SpeakerVerifier\n"
        "from core_engine.phrase_recognizer import PhraseRecognizer\n"
        "t0 = time.perf_counter()\n"
        "v = SpeakerVerifier()\n"
        "t_onnx = (time.perf_counter() - t0) * 1000.0\n"
        "t1 = time.perf_counter()\n"
        "r = PhraseRecognizer()\n"
        "t_vosk = (time.perf_counter() - t1) * 1000.0\n"
        "t_total = t_onnx + t_vosk\n"
        "print(f'{t_onnx:.2f},{t_vosk:.2f},{t_total:.2f}')\n"
    )

    res = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, cwd=BASE_DIR)
    if res.returncode != 0:
        raise RuntimeError(f"Cold boot measurement failed: {res.stderr}")

    line = res.stdout.strip().splitlines()[-1]
    onnx_ms, vosk_ms, total_ms = map(float, line.split(","))
    return {
        "onnx_cold_ms": onnx_ms,
        "vosk_cold_ms": vosk_ms,
        "models_total_ms": total_ms,
    }


def measure_service_startup() -> dict:
    """Measure VoiceAuthService process launch and pipe listener bind time."""
    service_exe = os.path.join(BASE_DIR, "service", "VoiceAuthService.exe")
    if not os.path.exists(service_exe):
        raise FileNotFoundError(f"Service executable not found at {service_exe}")

    pipe_path = r"\\.\pipe\VoiceAuthPipe"

    t0 = time.perf_counter()
    proc = subprocess.Popen([service_exe, "--console"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    pipe_ready = False
    start_time = time.perf_counter()
    timeout_sec = 3.0

    try:
        while time.perf_counter() - start_time < timeout_sec:
            if os.path.exists(pipe_path):
                pipe_ready = True
                break
            time.sleep(0.01)

        bind_latency_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=1.0)
        except Exception:
            proc.kill()

    return {
        "pipe_ready": pipe_ready,
        "service_bind_ms": bind_latency_ms,
    }


def run_benchmark() -> bool:
    print("=" * 65)
    print("COLD BOOT BENCHMARK: STARTUP LATENCY (Issue 16)")
    print("Acceptance Criteria: Models and Service load in < 1.50 seconds")
    print("=" * 65)

    # 1. Background Service Startup
    print("[1/2] Benchmarking Windows Background Service Daemon startup...")
    srv = measure_service_startup()
    print(f"      Pipe Listener Bound : {srv['service_bind_ms']:.2f} ms (Status: {'PASS' if srv['pipe_ready'] else 'FAIL'})")

    # 2. AI Biometric Models Cold Boot
    print("\n[2/2] Benchmarking Neural Model Cold Load...")
    models = measure_model_cold_boot()
    print(f"      ECAPA-TDNN ONNX Init: {models['onnx_cold_ms']:.2f} ms")
    print(f"      Vosk ASR Acoustic   : {models['vosk_cold_ms']:.2f} ms")
    print(f"      Combined Models Load: {models['models_total_ms']:.2f} ms")

    total_pipeline_sec = (models["models_total_ms"] + srv["service_bind_ms"]) / 1000.0
    budget_sec = 1.50

    print("\n" + "=" * 65)
    print("COLD BOOT LATENCY SUMMARY")
    print("=" * 65)
    print(f"Total Cold Boot Time: {total_pipeline_sec:.3f} s (Budget: < {budget_sec:.2f} s)")
    passed = total_pipeline_sec < budget_sec and srv["pipe_ready"]
    print(f"Acceptance Criteria : {'[PASS]' if passed else '[FAIL]'}")
    print("=" * 65)

    return passed


if __name__ == "__main__":
    ok = run_benchmark()
    sys.exit(0 if ok else 1)
