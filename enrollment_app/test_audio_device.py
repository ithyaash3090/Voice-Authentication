"""
Unit and smoke tests for Issue 02: Audio Device Enumeration and Level Calculation
"""

import os
import unittest
import numpy as np
import sounddevice as sd


class TestAudioDeviceSelector(unittest.TestCase):
    def test_query_devices(self):
        """Verify sounddevice can query system audio devices."""
        devices = sd.query_devices()
        self.assertIsInstance(devices, (list, sd.DeviceList))
        if len(devices) == 0 and os.environ.get("CI"):
            self.skipTest("Headless CI runner has no audio hardware endpoints.")
        self.assertGreater(len(devices), 0, "At least one audio endpoint should exist.")

    def test_find_input_devices(self):
        """Verify device filtering isolates input-capable endpoints."""
        devices = sd.query_devices()
        input_devices = [
            dev for dev in devices if dev.get("max_input_channels", 0) > 0
        ]
        # On developer workstations with microphone hardware, this will find recording endpoints
        self.assertIsInstance(input_devices, list)

    def test_volume_rms_calculation(self):
        """Verify RMS volume calculation produces normalized [0.0, 1.0] output."""
        # Simulated silent audio frame
        silent_frame = np.zeros((1024, 1), dtype=np.float32)
        rms_silent = np.sqrt(np.mean(silent_frame**2))
        level_silent = min(1.0, float(rms_silent * 12.0))
        self.assertEqual(level_silent, 0.0)

        # Simulated speech audio frame (sine wave at 440 Hz)
        t = np.linspace(0, 1024 / 16000, 1024, endpoint=False)
        speech_frame = (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32).reshape(-1, 1)
        rms_speech = np.sqrt(np.mean(speech_frame**2))
        level_speech = min(1.0, float(rms_speech * 12.0))
        self.assertGreater(level_speech, 0.1)
        self.assertLessEqual(level_speech, 1.0)

    def test_filter_clean_input_devices_exposes_all_active_wasapi_first(self):
        """Verify filter_clean_input_devices exposes all active input devices with WASAPI first."""
        from enrollment_app.app import filter_clean_input_devices

        hostapis = [
            {"name": "MME"},
            {"name": "Windows DirectSound"},
            {"name": "Windows WASAPI"},
            {"name": "Windows WDM-KS"},
        ]
        devices = [
            {"name": "Microphone Array (Realtek)", "max_input_channels": 2, "hostapi": 0, "default_samplerate": 44100},
            {"name": "Microphone Array (Realtek)", "max_input_channels": 2, "hostapi": 1, "default_samplerate": 44100},
            {"name": "Microphone Array (Realtek)", "max_input_channels": 2, "hostapi": 2, "default_samplerate": 48000},
            {"name": "Microphone Array (Realtek)", "max_input_channels": 2, "hostapi": 3, "default_samplerate": 48000},
            {"name": "Speakers (Out)", "max_input_channels": 0, "hostapi": 2, "default_samplerate": 48000},
        ]
        names, indices = filter_clean_input_devices(devices, hostapis=hostapis, default_idx=2)
        self.assertEqual(indices, [2, 0, 1, 3])
        self.assertEqual(len(names), 4)
        self.assertIn("WASAPI", names[0])
        self.assertIn("48kHz", names[0])
        self.assertIn("[Default]", names[0])

    def test_open_resilient_input_stream_native_rate_fallback(self):
        """Verify open_resilient_input_stream falls back to device native sample rate on 16k error."""
        from unittest.mock import MagicMock, patch
        from enrollment_app.enrollment_wizard import open_resilient_input_stream

        calls = []

        def _fake_stream(**kwargs):
            calls.append(kwargs["samplerate"])
            if kwargs["samplerate"] == 16000:
                raise RuntimeError("Invalid sample rate")
            return MagicMock()

        with patch("enrollment_app.enrollment_wizard.sd.InputStream", side_effect=_fake_stream), \
             patch("enrollment_app.enrollment_wizard.sd.query_devices", return_value={"default_samplerate": 48000.0, "max_input_channels": 1}), \
             patch("enrollment_app.enrollment_wizard.find_mme_fallback_device", return_value=None):
            stream, actual_rate = open_resilient_input_stream(device_index=3, target_rate=16000)
            self.assertIsNotNone(stream)
            self.assertEqual(actual_rate, 48000)
            self.assertEqual(calls, [16000, 48000])

    def test_list_all_input_devices_exposes_all_host_apis_sorted(self):
        """Issue 49: Ensure all input mics appear with Host API tags, WASAPI/MME sorted first."""
        from enrollment_app.app import list_all_input_devices

        fake_apis = [
            {"name": "MME"},
            {"name": "Windows DirectSound"},
            {"name": "Windows WASAPI"},
            {"name": "Windows WDM-KS"},
        ]
        fake_devs = [
            {"name": "Speaker Out", "max_input_channels": 0, "hostapi": 2, "default_samplerate": 48000},
            {"name": "Mic DirectSound", "max_input_channels": 2, "hostapi": 1, "default_samplerate": 44100},
            {"name": "Mic WDM", "max_input_channels": 2, "hostapi": 3, "default_samplerate": 48000},
            {"name": "Mic MME", "max_input_channels": 2, "hostapi": 0, "default_samplerate": 44100},
            {"name": "Mic WASAPI", "max_input_channels": 2, "hostapi": 2, "default_samplerate": 48000},
        ]
        labels, indices = list_all_input_devices(fake_devs, hostapis=fake_apis, default_idx=3)
        self.assertEqual(indices, [4, 3, 1, 2])
        self.assertIn("WASAPI", labels[0])
        self.assertIn("48kHz", labels[0])
        self.assertIn("[Default]", labels[1])
        self.assertIn("DirectSound", labels[2])
        self.assertIn("WDM-KS", labels[3])


if __name__ == "__main__":
    unittest.main()
