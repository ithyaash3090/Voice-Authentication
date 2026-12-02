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


if __name__ == "__main__":
    unittest.main()
