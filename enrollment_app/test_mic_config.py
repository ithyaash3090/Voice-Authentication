"""Unit tests for persistent microphone profile sync (Issue 53)."""

import os
import tempfile
import unittest

from enrollment_app.mic_config import (
    MicProfile,
    load_mic_profile,
    resolve_preferred_device_index,
    save_mic_profile,
)


class TestMicConfigPersistence(unittest.TestCase):
    def test_save_load_and_resolve_preferred_mic_by_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "mic_config.json")
            save_mic_profile(
                MicProfile(
                    device_index=18,
                    device_label="[18] Microphone Array (Realtek(R) Audio) (WASAPI)",
                    host_api="WASAPI",
                    sample_rate=48000,
                    tested_ok=True,
                ),
                config_path=cfg,
            )
            loaded = load_mic_profile(cfg)
            self.assertIsNotNone(loaded)
            self.assertTrue(loaded.tested_ok)
            self.assertEqual(loaded.sample_rate, 48000)

            # Even if device index shifted after reboot, label prefix matches cleanly
            chosen = resolve_preferred_device_index(
                ["[0] Headset Mic", "[5] Microphone Array (Realtek(R) Audio)"],
                [0, 5],
                config_path=cfg,
            )
            self.assertEqual(chosen, 5)


if __name__ == "__main__":
    unittest.main()
