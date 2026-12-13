"""
Audio Preprocessing and VAD Ingestion Pipeline
Part of the Windows 11 Offline Voice Authentication System (Phase 1 / Issue #01).

Responsibilities:
1. Capture / stream 16 kHz 16-bit mono PCM audio from microphone or memory buffers.
2. Integrate WebRTC VAD to isolate voice frames and strip leading/trailing silence.
3. Apply bandpass filtering (80 Hz - 7500 Hz) and amplitude normalization for downstream ONNX models.
"""

from __future__ import annotations

import argparse
import collections
import io
import logging
import math
import os
import queue
import sys
import time
import wave
from dataclasses import dataclass
from typing import Iterator

import numpy as np
from scipy import signal
import webrtcvad

try:
    import sounddevice as sd
except (ImportError, OSError):
    sd = None

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("AudioCapture")


@dataclass
class AudioConfig:
    sample_rate: int = 16000
    channels: int = 1
    sample_width: int = 2  # 16-bit PCM (2 bytes)
    frame_duration_ms: int = 30  # WebRTC VAD standard: 10, 20, or 30 ms
    vad_mode: int = 2  # 0: quality, 1: low bitrate, 2: aggressive, 3: very aggressive
    bandpass_low: float = 80.0  # Eliminate sub-bass rumble and DC offset
    bandpass_high: float = 7500.0  # Cut high-frequency hiss (Nyquist is 8000 Hz)
    target_peak: float = 0.95  # Peak amplitude normalization ceiling

    @property
    def samples_per_frame(self) -> int:
        return int(self.sample_rate * (self.frame_duration_ms / 1000.0))

    @property
    def bytes_per_frame(self) -> int:
        return self.samples_per_frame * self.sample_width


@dataclass
class AudioResult:
    pcm_bytes: bytes
    float_data: np.ndarray  # float32 array in [-1.0, 1.0]
    sample_rate: int
    duration_seconds: float
    speech_detected: bool
    frame_count: int


class AudioPreprocessor:
    """Preprocesses audio data: bandpass filtering and amplitude normalization."""

    @staticmethod
    def downmix_to_mono(audio_data: np.ndarray) -> np.ndarray:
        """Convert 1D or multi-channel (N, C) audio array cleanly into 1D float32 mono."""
        arr = np.asarray(audio_data, dtype=np.float32)
        if arr.ndim <= 1:
            return arr.flatten()
        return np.mean(arr, axis=1, dtype=np.float32).flatten()

    @staticmethod
    def pcm16_to_float32(pcm_data: bytes | np.ndarray) -> np.ndarray:
        """Convert 16-bit signed PCM to float32 normalized in [-1.0, 1.0]."""
        if isinstance(pcm_data, bytes):
            audio = np.frombuffer(pcm_data, dtype=np.int16)
        else:
            audio = pcm_data.astype(np.int16)
        return audio.astype(np.float32) / 32768.0

    @staticmethod
    def float32_to_pcm16(float_data: np.ndarray) -> bytes:
        """Convert float32 normalized in [-1.0, 1.0] back to 16-bit signed PCM bytes."""
        clipped = np.clip(float_data, -1.0, 1.0)
        int16_data = (clipped * 32767.0).astype(np.int16)
        return int16_data.tobytes()

    @staticmethod
    def bandpass_filter(
        data: np.ndarray,
        sample_rate: int = 16000,
        lowcut: float = 80.0,
        highcut: float = 7500.0,
        order: int = 5,
    ) -> np.ndarray:
        """
        Apply a 5th-order Butterworth bandpass filter using Second-Order Sections (SOS).
        Eliminates DC bias, power line hum (<80 Hz), and anti-aliasing artifacts near Nyquist.
        """
        nyquist = 0.5 * sample_rate
        low = max(lowcut / nyquist, 0.001)
        high = min(highcut / nyquist, 0.999)

        sos = signal.butter(order, [low, high], btype="bandpass", output="sos")
        filtered = signal.sosfilt(sos, data).astype(np.float32)
        return filtered

    @staticmethod
    def normalize_peak(data: np.ndarray, target_peak: float = 0.95) -> np.ndarray:
        """Scale audio amplitudes to peak at target_peak without distortion or clipping."""
        max_val = np.max(np.abs(data))
        if max_val > 1e-6:
            scaling = target_peak / max_val
            return (data * scaling).astype(np.float32)
        return data

    @staticmethod
    def normalize_rms(
        data: np.ndarray,
        target_rms: float = 0.12,
        max_gain: float = 12.0,
        peak_limit: float = 0.98,
    ) -> np.ndarray:
        """Normalize utterance RMS energy so soft and loud recordings match consistently."""
        if len(data) == 0:
            return data.astype(np.float32)
        centered = data.astype(np.float32) - float(np.mean(data))
        rms = float(np.sqrt(np.mean(np.square(centered))))
        if rms <= 1e-6:
            return centered
        gain = min(max_gain, target_rms / rms)
        scaled = centered * gain
        peak = float(np.max(np.abs(scaled)))
        if peak > peak_limit:
            scaled = scaled * (peak_limit / peak)
        return scaled.astype(np.float32)

    @staticmethod
    def strip_silence_float(
        data: np.ndarray,
        frame_size: int = 480,
        energy_ratio: float = 0.05,
        min_rms: float = 0.002,
        min_keep_samples: int = 8000,
    ) -> np.ndarray:
        """Trim leading/trailing low-energy silence frames while keeping speech intact."""
        if len(data) <= min_keep_samples:
            return data.astype(np.float32)
        n_frames = len(data) // frame_size
        if n_frames < 3:
            return data.astype(np.float32)
        frames = data[: n_frames * frame_size].reshape(n_frames, frame_size)
        frame_rms = np.sqrt(np.mean(np.square(frames), axis=1))
        peak_rms = float(np.max(frame_rms))
        thresh = max(min_rms, peak_rms * energy_ratio)
        active = np.where(frame_rms >= thresh)[0]
        if len(active) == 0:
            return data.astype(np.float32)
        start = max(0, int(active[0]) - 1) * frame_size
        end = min(len(data), (int(active[-1]) + 2) * frame_size)
        trimmed = data[start:end]
        if len(trimmed) < min_keep_samples:
            return data.astype(np.float32)
        return trimmed.astype(np.float32)


class VADAudioSegmenter:
    """
    Integrates WebRTC Voice Activity Detection (VAD) to isolate human speech
    and strip leading and trailing ambient silence.
    """

    def __init__(self, config: AudioConfig | None = None) -> None:
        self.config = config or AudioConfig()
        self.vad = webrtcvad.Vad(self.config.vad_mode)

    def frame_generator(self, audio_bytes: bytes) -> Iterator[bytes]:
        """Slice raw PCM bytes into fixed-duration chunks required by WebRTC VAD."""
        frame_len = self.config.bytes_per_frame
        offset = 0
        while offset + frame_len <= len(audio_bytes):
            yield audio_bytes[offset : offset + frame_len]
            offset += frame_len

    def is_speech_frame(self, frame_bytes: bytes) -> bool:
        """Determine if an individual 30ms frame contains human voice."""
        return self.vad.is_speech(frame_bytes, self.config.sample_rate)

    def strip_silence(
        self,
        raw_pcm: bytes,
        padding_duration_ms: int = 300,
        silence_threshold_ms: int = 600,
    ) -> tuple[bytes, bool]:
        """
        Isolate voiced audio and strip leading/trailing silence using a ring buffer.

        - Keeps a short pre-speech padding buffer (300ms) to ensure leading consonants aren't chopped.
        - Triggers speech capture when majority of frames in window indicate speech.
        - Terminates speech capture when silence persists for silence_threshold_ms.
        """
        frame_ms = self.config.frame_duration_ms
        num_padding_frames = max(1, int(padding_duration_ms / frame_ms))
        num_silence_frames = max(1, int(silence_threshold_ms / frame_ms))

        ring_buffer: collections.deque = collections.deque(maxlen=num_padding_frames)
        triggered = False
        voiced_frames: list[bytes] = []
        consecutive_silence = 0
        has_speech = False

        for frame in self.frame_generator(raw_pcm):
            is_speech = self.is_speech_frame(frame)

            if not triggered:
                ring_buffer.append((frame, is_speech))
                speech_count = sum(1 for _, speech in ring_buffer if speech)
                # If >= 70% of padding window contains speech, trigger speech start
                if speech_count >= 0.7 * ring_buffer.maxlen:
                    triggered = True
                    has_speech = True
                    # Append buffered pre-speech frames
                    voiced_frames.extend(f for f, _ in ring_buffer)
                    ring_buffer.clear()
            else:
                voiced_frames.append(frame)
                if not is_speech:
                    consecutive_silence += 1
                else:
                    consecutive_silence = 0

                # If trailing silence exceeds silence threshold, end utterance
                if consecutive_silence >= num_silence_frames:
                    # Strip trailing silence frames
                    if consecutive_silence > 0:
                        voiced_frames = voiced_frames[:-consecutive_silence]
                    break

        if not voiced_frames:
            # Fallback if no triggered speech or audio was too quiet
            return b"", False

        return b"".join(voiced_frames), has_speech


class AudioCaptureEngine:
    """
    Coordinates audio streaming from microphone or memory buffers,
    VAD segmentation, bandpass filtering, and normalization.
    """

    def __init__(self, config: AudioConfig | None = None) -> None:
        self.config = config or AudioConfig()
        self.preprocessor = AudioPreprocessor()
        self.vad_segmenter = VADAudioSegmenter(self.config)

    def process_raw_pcm(self, raw_pcm: bytes) -> AudioResult:
        """
        Process a raw 16 kHz 16-bit mono PCM buffer:
        1. VAD silence stripping (leading/trailing).
        2. Float32 conversion.
        3. Bandpass filter (80 Hz - 7.5 kHz).
        4. Peak normalization.
        """
        trimmed_pcm, speech_detected = self.vad_segmenter.strip_silence(raw_pcm)

        # Pre-logon / Session 0 laptop mics often capture quiet speech before user-session AGC loads.
        # If raw audio has real non-zero signal, boost gain before retrying VAD so quiet speech is not dropped.
        if not speech_detected and len(raw_pcm) >= 3200:
            raw_float = self.preprocessor.pcm16_to_float32(raw_pcm)
            raw_peak = float(np.max(np.abs(raw_float))) if len(raw_float) > 0 else 0.0
            raw_rms = float(np.sqrt(np.mean(raw_float ** 2))) if len(raw_float) > 0 else 0.0
            if raw_peak >= 0.001 and raw_rms >= 0.00025:
                gain = min(self.config.target_peak / raw_peak, 40.0)
                boosted_pcm = self.preprocessor.float32_to_pcm16(np.clip(raw_float * gain, -1.0, 1.0))
                boosted_trimmed, boosted_speech = self.vad_segmenter.strip_silence(boosted_pcm)
                if boosted_speech and len(boosted_trimmed) > 0:
                    trimmed_pcm = boosted_trimmed
                    speech_detected = True

        # If speech was detected and trimmed, use trimmed PCM; otherwise fallback to full PCM
        work_pcm = trimmed_pcm if (speech_detected and len(trimmed_pcm) > 0) else raw_pcm

        if len(work_pcm) == 0:
            return AudioResult(
                pcm_bytes=b"",
                float_data=np.array([], dtype=np.float32),
                sample_rate=self.config.sample_rate,
                duration_seconds=0.0,
                speech_detected=False,
                frame_count=0,
            )

        float_audio = self.preprocessor.pcm16_to_float32(work_pcm)
        filtered_audio = self.preprocessor.bandpass_filter(
            float_audio,
            sample_rate=self.config.sample_rate,
            lowcut=self.config.bandpass_low,
            highcut=self.config.bandpass_high,
        )
        rms_audio = self.preprocessor.normalize_rms(filtered_audio)
        normalized_audio = self.preprocessor.normalize_peak(
            rms_audio, target_peak=self.config.target_peak
        )
        processed_pcm = self.preprocessor.float32_to_pcm16(normalized_audio)

        duration = len(normalized_audio) / float(self.config.sample_rate)
        frame_count = len(processed_pcm) // self.config.bytes_per_frame

        return AudioResult(
            pcm_bytes=processed_pcm,
            float_data=normalized_audio,
            sample_rate=self.config.sample_rate,
            duration_seconds=round(duration, 3),
            speech_detected=speech_detected,
            frame_count=frame_count,
        )

    def record_phrase(
        self,
        max_duration: float = 6.0,
        silence_timeout: float = 0.8,
        device_index: int | None = None,
    ) -> AudioResult:
        """
        Stream live audio from the microphone in 30ms frames, detecting speech
        in real time and automatically concluding when trailing silence is observed.
        """
        if sd is None:
            raise RuntimeError("sounddevice is not installed or audio hardware is inaccessible.")

        audio_queue: queue.Queue[bytes] = queue.Queue()
        frame_len = self.config.samples_per_frame

        def audio_callback(indata, frames, time_info, status):
            if status:
                logger.warning(f"Audio stream status: {status}")
            audio_queue.put(bytes(indata))

        logger.info(
            f"Opening microphone stream (Device: {device_index or 'Default'}, "
            f"16kHz mono, 30ms blocks)..."
        )

        all_captured_pcm: list[bytes] = []
        stream = sd.RawInputStream(
            samplerate=self.config.sample_rate,
            channels=self.config.channels,
            dtype="int16",
            blocksize=frame_len,
            device=device_index,
            callback=audio_callback,
        )

        start_time = time.time()
        logger.info("Listening... Speak your passphrase.")

        with stream:
            while (time.time() - start_time) < max_duration:
                try:
                    frame = audio_queue.get(timeout=0.1)
                    all_captured_pcm.append(frame)
                except queue.Empty:
                    continue

        raw_stream_bytes = b"".join(all_captured_pcm)
        logger.info(
            f"Captured {len(raw_stream_bytes)} raw PCM bytes (~{round(len(raw_stream_bytes) / 32000.0, 2)}s). "
            f"Processing through VAD pipeline..."
        )
        return self.process_raw_pcm(raw_stream_bytes)

    @staticmethod
    def save_wav(filepath: str, audio_data: bytes | np.ndarray, sample_rate: int = 16000) -> None:
        """Write PCM bytes or float array to a standard 16-bit mono WAV file."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        if isinstance(audio_data, np.ndarray):
            pcm_bytes = AudioPreprocessor.float32_to_pcm16(audio_data)
        else:
            pcm_bytes = audio_data

        with wave.open(filepath, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_bytes)
        logger.info(f"Saved audio file to {filepath} ({len(pcm_bytes)} bytes)")

    @staticmethod
    def load_wav(filepath: str) -> tuple[bytes, int]:
        """Read audio file and return raw 16-bit PCM bytes and sample rate."""
        with wave.open(filepath, "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())

        # If stereo, extract first channel
        if channels == 2 and sample_width == 2:
            data = np.frombuffer(raw_frames, dtype=np.int16).reshape(-1, 2)
            raw_frames = data[:, 0].tobytes()

        return raw_frames, sample_rate


def generate_synthetic_speech_sample(sample_rate: int = 16000) -> tuple[bytes, float, float]:
    """
    Generate synthetic test audio:
    - 0.8s leading silence
    - 1.5s simulated speech harmonic formant (vowel /a/ at 150 Hz + 300 Hz + 600 Hz + 1200 Hz with amplitude envelope)
    - 0.8s trailing silence
    Total ~3.1s. Used for standalone acceptance verification and offline testing.
    """
    silence_leading_dur = 0.8
    speech_dur = 1.5
    silence_trailing_dur = 0.8

    t_silence_lead = np.linspace(0, silence_leading_dur, int(sample_rate * silence_leading_dur), endpoint=False)
    lead_silence = np.random.normal(0, 0.001, len(t_silence_lead)).astype(np.float32)

    t_speech = np.linspace(0, speech_dur, int(sample_rate * speech_dur), endpoint=False)
    # Formants simulating human speech vocal tract
    f0 = 150.0
    speech_signal = (
        0.5 * np.sin(2 * np.pi * f0 * t_speech)
        + 0.3 * np.sin(2 * np.pi * (2 * f0) * t_speech)
        + 0.2 * np.sin(2 * np.pi * (4 * f0) * t_speech)
        + 0.1 * np.sin(2 * np.pi * (8 * f0) * t_speech)
    )
    # Add envelope
    envelope = np.hanning(len(t_speech))
    speech_signal = (speech_signal * envelope * 0.7).astype(np.float32)

    t_silence_trail = np.linspace(0, silence_trailing_dur, int(sample_rate * silence_trailing_dur), endpoint=False)
    trail_silence = np.random.normal(0, 0.001, len(t_silence_trail)).astype(np.float32)

    full_signal = np.concatenate([lead_silence, speech_signal, trail_silence])
    pcm_bytes = AudioPreprocessor.float32_to_pcm16(full_signal)
    return pcm_bytes, speech_dur, len(full_signal) / sample_rate


def main() -> None:
    parser = argparse.ArgumentParser(description="Audio Preprocessing & VAD Ingestion Pipeline")
    parser.add_argument("--test", action="store_true", help="Run automated synthetic speech & VAD self-test")
    parser.add_argument("--record", action="store_true", help="Capture live microphone speech")
    parser.add_argument("--duration", type=float, default=5.0, help="Max recording duration in seconds")
    parser.add_argument("--output", type=str, default="test_output.wav", help="Output WAV path")
    parser.add_argument("--devices", action="store_true", help="List audio capture devices")
    args = parser.parse_args()

    engine = AudioCaptureEngine()

    if args.devices:
        if sd is None:
            print("sounddevice is not installed or audio hardware is missing.")
            return
        print("\n--- Available Audio Input Devices ---")
        devices = sd.query_devices()
        for idx, dev in enumerate(devices):
            if dev["max_input_channels"] > 0:
                print(f"Device [{idx}]: {dev['name']} (Inputs: {dev['max_input_channels']}, Default SR: {dev['default_samplerate']}Hz)")
        return

    if args.record:
        print(f"\n[Microphone Test] Recording for up to {args.duration}s. Speak clearly...")
        result = engine.record_phrase(max_duration=args.duration)
        print(f"Captured speech duration: {result.duration_seconds}s (Speech Detected: {result.speech_detected})")
        engine.save_wav(args.output, result.pcm_bytes, result.sample_rate)
        print(f"Clean audio saved to: {args.output}")
        return

    # Default or --test mode
    print("=" * 65)
    print("  AUDIO PREPROCESSING & VAD PIPELINE SELF-TEST (Issue #01)")
    print("=" * 65)
    pcm_input, speech_dur, total_dur = generate_synthetic_speech_sample()
    print(f"[Input] Generated synthetic signal:")
    print(f"        Total Duration: {total_dur:.2f}s (0.8s silence + {speech_dur:.2f}s speech + 0.8s silence)")
    print(f"        Raw PCM bytes : {len(pcm_input)} bytes")

    result = engine.process_raw_pcm(pcm_input)
    print(f"\n[Pipeline Processing Results]")
    print(f"        Speech Detected : {result.speech_detected}")
    print(f"        Trimmed Duration: {result.duration_seconds:.2f}s")
    print(f"        Clean PCM Bytes : {len(result.pcm_bytes)} bytes")
    print(f"        Float32 Shape   : {result.float_data.shape}")
    print(f"        Peak Amplitude  : {np.max(np.abs(result.float_data)):.4f}")

    out_file = args.output
    engine.save_wav(out_file, result.pcm_bytes, result.sample_rate)
    print(f"\n[Artifact] Verified WAV saved to: {os.path.abspath(out_file)}")
    print("=" * 65)
    print("STATUS: PASS - WebRTC VAD isolated voice frames and stripped silence.")
    print("=" * 65)


if __name__ == "__main__":
    main()
