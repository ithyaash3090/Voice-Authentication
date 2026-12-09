"""Unit tests for standalone VoiceAuth.exe packager (Issue 36)."""

import os
import tempfile
import unittest

from scripts.build_desktop_exe import (
    build_desktop_executable,
    build_pyinstaller_command,
    generate_fluent_ico,
)


class TestDesktopExeBundler(unittest.TestCase):
    def test_generate_fluent_ico_creates_valid_icon(self):
        with tempfile.TemporaryDirectory() as tmp:
            ico = generate_fluent_ico(os.path.join(tmp, "assets", "voiceauth.ico"))
            self.assertTrue(os.path.isfile(ico))
            self.assertGreater(os.path.getsize(ico), 1000)

    def test_build_pyinstaller_command_flags_noconsole_and_windowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = build_pyinstaller_command(output_dir=tmp)
            self.assertIn("--windowed", cmd)
            self.assertIn("--noconsole", cmd)
            self.assertIn("--uac-admin", cmd)
            self.assertIn("VoiceAuth", cmd)
            self.assertTrue(cmd[-1].endswith(os.path.join("enrollment_app", "app.py")))

    def test_dry_run_generates_icon_and_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, msg = build_desktop_executable(output_dir=tmp, dry_run=True)
            self.assertTrue(ok)
            self.assertIn("PyInstaller", msg)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "assets", "voiceauth.ico")))


if __name__ == "__main__":
    unittest.main()
