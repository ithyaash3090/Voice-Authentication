"""Unit tests for Windows 11 single-click installer script & packager (Issue 37)."""

import os
import tempfile
import unittest

from scripts.build_release_bundle import BASE_DIR, build_bundle, build_installer_command


class TestInstallerBundle(unittest.TestCase):
    def test_inno_setup_script_contains_shortcuts_and_autolaunch(self):
        iss_path = os.path.join(BASE_DIR, "installer", "VoiceAuth.iss")
        self.assertTrue(os.path.isfile(iss_path))
        with open(iss_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("OutputBaseFilename=VoiceAuth-Setup", content)
        self.assertNotIn("{autodesktop}", content)
        self.assertIn("{userstartup}", content)
        self.assertIn("postinstall", content)
        self.assertIn("VoiceAuth.exe", content)

    def test_build_installer_command_outputs_iscc_invocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = build_installer_command(output_dir=tmp)
            self.assertEqual(cmd[0], "ISCC.exe")
            self.assertTrue(cmd[1].startswith("/O"))
            self.assertTrue(cmd[2].endswith("VoiceAuth.iss"))

    def test_release_bundle_contains_only_installer_and_readme_without_bloat(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = build_bundle(output_dir=tmp, require_binaries=False)
            with zipfile.ZipFile(zip_path, "r") as zf:
                names = set(zf.namelist())
            self.assertIn("VoiceAuthentication/README.md", names)
            if os.name == "nt":
                self.assertEqual(
                    names,
                    {"VoiceAuthentication/VoiceAuth-Setup.exe", "VoiceAuthentication/README.md"},
                )
            for blocked in ("ISSUES.md", "COLLABORATOR.md", "test_installer_bundle.py"):
                self.assertFalse(any(n.endswith(blocked) for n in names), f"Unexpected dev file: {blocked}")


if __name__ == "__main__":
    unittest.main()
