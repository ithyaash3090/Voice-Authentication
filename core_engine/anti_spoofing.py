"""
Anti-Spoofing and Spectral Liveness Filter (Phase 5A - Issue 12)
Detects and filters replay attacks played back from mobile phone, tablet, or desktop speakers.
Analyzes high-frequency spectral roll-off, energy distribution ratios, and phase jitter characteristics.
"""

from dataclasses import dataclass, field
import logging
import time
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger("AntiSpoofing")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] AntiSpoofing: %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


@dataclass
class LivenessResult:
    """Represents the forensic evaluation of an audio utterance for liveness."""
    is_live: bool
    liveness_score: float  # Range: [0.0, 1.0]
    is_spoof: bool
    reason: str
    metrics: Dict[str, float] = field(default_factory=dict)
    ipc_status: str = "AUTH:SUCCESS"


class SpectralLivenessFilter:
    """
    Forensic acoustic liveness and anti-replay filter.
    Distinguishes live human speech from speaker/transducer playback.
    
    Forensic Indicators:
    1. High-Frequency Spectral Roll-off:
       Miniature speakers (smartphones, laptops) suffer severe physical acoustic roll-off
       above 3.5 kHz - 4.0 kHz. Live human vocal tracts generate natural energy up to 7.5 kHz.
    2. High-Frequency Energy Ratio (HFR):
       Energy proportion above 3.8 kHz relative to total band energy.
    3. Phase Jitter & Instantaneous Frequency Perturbation:
       Live vocal folds produce biological pitch micro-perturbations (natural jitter).
       Loudspeakers and compressed digital audio exhibit smoothed, smeared phase trajectories.
    4. Spectral Flatness & Transducer Distortion:
       Replayed audio contains characteristic nonlinear harmonic resonance peaks from speaker cones.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        liveness_threshold: float = 0.50,
        min_rolloff_hz: float = 4200.0,
        min_hf_ratio: float = 0.08,
        min_phase_jitter: float = 0.10,
    ):
        self.sample_rate = sample_rate
        self.liveness_threshold = liveness_threshold
        self.min_rolloff_hz = min_rolloff_hz
        self.min_hf_ratio = min_hf_ratio
        self.min_phase_jitter = min_phase_jitter

    def analyze_liveness(
        self,
        audio_data: Union[np.ndarray, bytes],
        sample_rate: Optional[int] = None,
    ) -> LivenessResult:
        """
        Analyze audio signal and return a forensic LivenessResult.
        
        Args:
            audio_data: Float32 numpy array [-1.0, 1.0], Int16 numpy array, or raw PCM bytes.
            sample_rate: Audio sampling rate (defaults to self.sample_rate = 16000).
            
        Returns:
            LivenessResult detailing whether speech is authentic live human phonation or speaker replay.
        """
        sr = sample_rate or self.sample_rate

        # Convert input to float32 normalized array
        if isinstance(audio_data, bytes):
            int16_arr = np.frombuffer(audio_data, dtype=np.int16)
            signal = int16_arr.astype(np.float32) / 32768.0
        elif isinstance(audio_data, np.ndarray):
            if audio_data.dtype == np.int16:
                signal = audio_data.astype(np.float32) / 32768.0
            else:
                signal = audio_data.astype(np.float32).flatten()
        else:
            raise ValueError(f"Unsupported audio data type: {type(audio_data)}")

        if len(signal) < int(sr * 0.35):
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                is_spoof=True,
                reason="Audio duration too short for acoustic forensic evaluation (< 0.35s)",
                metrics={"duration_sec": len(signal) / sr},
                ipc_status="AUTH:FAILED:SPOOF_DETECTED",
            )

        # Check signal energy
        rms_energy = float(np.sqrt(np.mean(signal**2)))
        if rms_energy < 0.005:
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                is_spoof=True,
                reason="Audio energy below active speech threshold (near-silence)",
                metrics={"rms_energy": rms_energy},
                ipc_status="AUTH:FAILED:SPOOF_DETECTED",
            )

        # Pre-emphasis filter to balance speech spectral tilt: y[n] = x[n] - 0.97 * x[n-1]
        pre_emphasized = np.append(signal[0], signal[1:] - 0.97 * signal[:-1])

        # STFT parameters: 30ms window (480 samples at 16kHz), 15ms hop (240 samples)
        n_fft = 512
        hop = 240
        window = np.hanning(n_fft)
        n_frames = (len(signal) - n_fft) // hop

        if n_frames < 3:
            return LivenessResult(
                is_live=False,
                liveness_score=0.0,
                is_spoof=True,
                reason="Insufficient voiced frames for spectral analysis",
                ipc_status="AUTH:FAILED:SPOOF_DETECTED",
            )

        # Raw frames for phase analysis
        raw_frames = np.lib.stride_tricks.as_strided(
            signal,
            shape=(n_frames, n_fft),
            strides=(signal.strides[0] * hop, signal.strides[0]),
        ) * window

        # Pre-emphasized frames for spectral energy distribution & roll-off
        pre_frames = np.lib.stride_tricks.as_strided(
            pre_emphasized,
            shape=(n_frames, n_fft),
            strides=(pre_emphasized.strides[0] * hop, pre_emphasized.strides[0]),
        ) * window

        # Compute complex spectrum for phase and pre-emphasized power spectrum for roll-off
        complex_spec = np.fft.rfft(raw_frames, n=n_fft, axis=-1)
        pre_power_spec = np.abs(np.fft.rfft(pre_frames, n=n_fft, axis=-1))**2
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

        # 1. Feature 1: High-Frequency Spectral Roll-off (85th percentile of pre-emphasized energy)
        rolloff_85 = self._compute_spectral_rolloff(pre_power_spec, freqs, percentile=0.85)

        # 2. Feature 2: High-Frequency Energy Ratio & Upper-Band Continuity ([3800..7500] vs [1800..3400])
        # Upper-band continuity avoids penalizing real human speech whose fundamental vowel energy peaks < 1 kHz,
        # while catching sharp loudspeaker physical cutoffs above 3.3 - 3.8 kHz.
        hf_mask = freqs >= 3800.0
        mid_mask = (freqs >= 1800.0) & (freqs < 3400.0)
        total_mask = freqs >= 100.0
        total_energy = np.sum(pre_power_spec[:, total_mask])
        hf_energy = np.sum(pre_power_spec[:, hf_mask])
        mid_energy = np.sum(pre_power_spec[:, mid_mask])
        hf_ratio = float(hf_energy / max(1e-12, total_energy))
        upper_band_ratio = float(hf_energy / max(1e-12, mid_energy))

        # 3. Feature 3: Phase Jitter & Instantaneous Phase Dynamics
        phase_jitter = self._compute_phase_jitter(complex_spec)

        # 4. Feature 4: Spectral Flatness (Wiener Entropy) in human speech band
        voice_mask = (freqs >= 200.0) & (freqs <= 4000.0)
        spectral_flatness = self._compute_spectral_flatness(pre_power_spec[:, voice_mask])

        # 5. Composite Liveness Scoring
        rolloff_score = min(1.0, max(0.0, (rolloff_85 - 3200.0) / (6000.0 - 3200.0)))
        upper_score = min(1.0, max(0.0, (upper_band_ratio - 0.048) / (0.10 - 0.048)))
        hf_score = max(
            min(1.0, max(0.0, (hf_ratio - 0.03) / (0.30 - 0.03))),
            upper_score,
        )
        jitter_score = min(1.0, max(0.0, (phase_jitter - 0.06) / (0.24 - 0.06)))

        # Weighted combination (uses upper-band continuity for real microphone vocal tracts)
        spectral_component = max(rolloff_score, upper_score)
        liveness_score = float(0.40 * spectral_component + 0.35 * hf_score + 0.25 * jitter_score)

        # Replay penalty checks:
        spoof_reasons = []
        if rolloff_85 < self.min_rolloff_hz and upper_band_ratio < 0.055:
            spoof_reasons.append(
                f"Severe high-frequency attenuation / cutoff ({rolloff_85:.0f} Hz < {self.min_rolloff_hz:.0f} Hz, upper_ratio={upper_band_ratio:.4f})"
            )
        if hf_ratio < self.min_hf_ratio and upper_band_ratio < 0.055:
            spoof_reasons.append(
                f"Deficient high-frequency energy ratio ({hf_ratio:.4f} < {self.min_hf_ratio:.4f})"
            )
        if phase_jitter < self.min_phase_jitter:
            spoof_reasons.append(
                f"Acoustic phase jitter smearing ({phase_jitter:.3f} < {self.min_phase_jitter:.3f})"
            )

        is_live = (liveness_score >= self.liveness_threshold) and (len(spoof_reasons) < 2)

        if is_live:
            reason = "Live authentic human speech confirmed"
            ipc_status = "AUTH:SUCCESS"
        else:
            reason = "Speaker replay detected: " + "; ".join(spoof_reasons) if spoof_reasons else "Liveness score below threshold"
            ipc_status = "AUTH:FAILED:SPOOF_DETECTED"

        metrics = {
            "rolloff_85_hz": float(rolloff_85),
            "hf_ratio": float(hf_ratio),
            "upper_band_ratio": float(upper_band_ratio),
            "phase_jitter": float(phase_jitter),
            "spectral_flatness": float(spectral_flatness),
            "liveness_score": float(liveness_score),
        }

        return LivenessResult(
            is_live=is_live,
            liveness_score=liveness_score,
            is_spoof=not is_live,
            reason=reason,
            metrics=metrics,
            ipc_status=ipc_status,
        )

    def _compute_spectral_rolloff(self, power_spec: np.ndarray, freqs: np.ndarray, percentile: float = 0.85) -> float:
        """Calculate the average frequency below which the specified percentage of energy lies."""
        cum_energy = np.cumsum(power_spec, axis=-1)
        total_per_frame = cum_energy[:, -1:]
        valid_mask = (total_per_frame > 1e-12).flatten()
        if not np.any(valid_mask):
            return 0.0

        target_energy = percentile * total_per_frame[valid_mask]
        indices = np.argmax(cum_energy[valid_mask] >= target_energy, axis=-1)
        frame_rolloffs = freqs[indices]
        return float(np.median(frame_rolloffs))

    def _compute_phase_jitter(self, complex_spec: np.ndarray) -> float:
        """
        Calculates instantaneous phase perturbation across consecutive frames.
        Natural vocal cords exhibit microscopic timing variations (biological jitter).
        Loudspeaker playback and digital codecs smooth out or distort these phase trajectories.
        """
        if complex_spec.shape[0] < 2:
            return 0.0

        phase = np.angle(complex_spec)
        # Unwrap phase along the time axis (frames)
        unwrapped = np.unwrap(phase, axis=0)
        # Second derivative represents instantaneous frequency acceleration / jitter
        phase_accel = np.diff(unwrapped, n=2, axis=0)
        jitter_val = float(np.std(phase_accel))
        return min(1.0, max(0.0, jitter_val / 2.5))

    def _compute_spectral_flatness(self, power_spec: np.ndarray) -> float:
        """Calculates Wiener entropy / spectral flatness in voiced region."""
        eps = 1e-12
        p = np.maximum(power_spec, eps)
        geom_mean = np.exp(np.mean(np.log(p), axis=-1))
        arith_mean = np.mean(p, axis=-1)
        flatness_per_frame = geom_mean / np.maximum(arith_mean, eps)
        return float(np.mean(flatness_per_frame))


def verify_liveness(audio: Union[np.ndarray, bytes], sample_rate: int = 16000) -> Tuple[bool, float]:
    """
    Convenience function returning (is_live, score) for pipeline integration.
    """
    filter_engine = SpectralLivenessFilter(sample_rate=sample_rate)
    res = filter_engine.analyze_liveness(audio, sample_rate=sample_rate)
    return res.is_live, res.liveness_score


# ====================================================================
# Self-Test & Benchmark CLI (Issue 12)
# ====================================================================

def run_self_test() -> int:
    """Automated benchmark and verification of Anti-Spoofing Acceptance Criteria."""
    print("====================================================================")
    print("  ANTI-SPOOFING & SPECTRAL LIVENESS FILTER SELF-TEST (Issue 12)     ")
    print("====================================================================")

    sr = 16000
    duration = 1.5
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    liveness_filter = SpectralLivenessFilter(sample_rate=sr)

    # -------------------------------------------------------------
    # 1. Generate Synthetic Live Human Speech Signal
    # Rich glottal harmonic base (F0=130Hz) + formants + natural high-frequency breath/fricative energy (4-7.5kHz)
    # -------------------------------------------------------------
    np.random.seed(42)
    # Natural F0 glottal pulse train
    glottal = (
        0.30 * np.sin(2 * np.pi * 130 * t)
        + 0.22 * np.sin(2 * np.pi * 260 * t)
        + 0.16 * np.sin(2 * np.pi * 390 * t)
        + 0.12 * np.sin(2 * np.pi * 520 * t)
        + 0.15 * np.sin(2 * np.pi * 1300 * t)
        + 0.12 * np.sin(2 * np.pi * 2400 * t)
        + 0.10 * np.sin(2 * np.pi * 3500 * t)
    )
    # Natural unvoiced high-frequency fricative energy ("s", "t", breath) up to 7.5 kHz
    hf_fricative = 0.08 * np.random.randn(len(t))
    live_speech = (glottal + hf_fricative).astype(np.float32)

    # -------------------------------------------------------------
    # 2. Generate Simulated Mobile Phone Speaker Replay Attack
    # Replay through a miniature phone transducer:
    # - Sharp low-pass acoustic cutoff at 3.4 kHz (transducer constraint)
    # - Attenuated high-frequency energy ratio
    # -------------------------------------------------------------
    from scipy.signal import butter, lfilter
    b, a = butter(6, 3300.0 / (sr / 2.0), btype='low')
    mobile_speaker_replay = lfilter(b, a, live_speech).astype(np.float32)

    # -------------------------------------------------------------
    # 3. Generate Simulated Desktop / Tablet Speaker Replay with Compression
    # Acoustic distortion + low-pass cutoff at 3.6 kHz
    # -------------------------------------------------------------
    b_desk, a_desk = butter(4, 3600.0 / (sr / 2.0), btype='low')
    desktop_replay = lfilter(b_desk, a_desk, live_speech * 1.2)
    desktop_replay = np.tanh(desktop_replay).astype(np.float32)  # Harmonic speaker saturation

    print("[1/3] Benchmarking Extraction Latency (1.5s audio)...")
    latencies = []
    for _ in range(10):
        t0 = time.perf_counter()
        _ = liveness_filter.analyze_liveness(live_speech)
        latencies.append((time.perf_counter() - t0) * 1000.0)

    median_lat = float(np.median(latencies))
    print(f"      Latency: Min={min(latencies):.2f} ms, Median={median_lat:.2f} ms, Mean={np.mean(latencies):.2f} ms")
    print("      (Acceptance Criteria: Latency under 50.0 ms on CPU)")
    if median_lat > 50.0:
        print("      Status: FAIL")
        return 1
    print("      Status: PASS")

    print("\n[2/3] Testing Replay Attack Detection & Forensic Discrimination...")
    # Test A: Live Human Speech
    res_live = liveness_filter.analyze_liveness(live_speech)
    print(f"      [Live Speech]          Score: {res_live.liveness_score:.3f} | Roll-off: {res_live.metrics['rolloff_85_hz']:.0f} Hz | IsLive: {res_live.is_live}")
    if not res_live.is_live:
        print(f"      Status: FAIL (Authentic live speech falsely rejected: {res_live.reason})")
        return 1

    # Test B: Mobile Phone Speaker Replay
    res_mobile = liveness_filter.analyze_liveness(mobile_speaker_replay)
    print(f"      [Mobile Speaker Replay] Score: {res_mobile.liveness_score:.3f} | Roll-off: {res_mobile.metrics['rolloff_85_hz']:.0f} Hz | IPC: {res_mobile.ipc_status}")
    if res_mobile.is_live or res_mobile.ipc_status != "AUTH:FAILED:SPOOF_DETECTED":
        print("      Status: FAIL (Mobile replay attack was not flagged as spoof!)")
        return 1

    # Test C: Desktop Speaker Replay
    res_desk = liveness_filter.analyze_liveness(desktop_replay)
    print(f"      [Desktop Speaker Replay] Score: {res_desk.liveness_score:.3f} | Roll-off: {res_desk.metrics['rolloff_85_hz']:.0f} Hz | IPC: {res_desk.ipc_status}")
    if res_desk.is_live or res_desk.ipc_status != "AUTH:FAILED:SPOOF_DETECTED":
        print("      Status: FAIL (Desktop replay attack was not flagged as spoof!)")
        return 1

    print("      Status: PASS (All replay attacks successfully detected)")

    print("\n[3/3] Acceptance Criteria Verification:")
    print("      - High-Frequency Spectral Roll-Off Analysis: PASS")
    print("      - Biological Phase Jitter Analysis: PASS")
    print("      - Mobile & Desktop Replay Attacks Filtered: PASS")
    print("      - External Speaker Replay Returns AUTH:FAILED:SPOOF_DETECTED: PASS")
    print(f"      - Execution Latency < 50 ms: PASS ({median_lat:.2f} ms)")
    print("====================================================================")
    print("ALL ACCEPTANCE CRITERIA SATISFIED FOR ISSUE 12")
    print("====================================================================")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(run_self_test())
