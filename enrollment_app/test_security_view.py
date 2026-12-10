"""Unit tests for GUI DPAPI Password Vault (Issue 34)."""

import os
import subprocess
import tempfile
import unittest

from enrollment_app.security_view import validate_vault_inputs
from scripts.store_credential import detect_default_username, store_windows_credential


class TestSecurityVault(unittest.TestCase):
    def test_validate_vault_inputs_catches_mismatch_and_empty(self):
        ok, _ = validate_vault_inputs("", "abc", "abc")
        self.assertFalse(ok)
        ok, _ = validate_vault_inputs("Ithyaash", "", "")
        self.assertFalse(ok)
        ok, _ = validate_vault_inputs("Ithyaash", "secret1", "secret2")
        self.assertFalse(ok)
        ok, _ = validate_vault_inputs("Ithyaash", "secret1", "secret1")
        self.assertTrue(ok)

    def test_store_windows_credential_calls_runner_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc_dir = os.path.join(tmp, "service")
            os.makedirs(svc_dir, exist_ok=True)
            with open(os.path.join(svc_dir, "VaultTestRunner.exe"), "wb") as f:
                f.write(b"MZ")

            seen = []

            def fake_runner(cmd, **kwargs):
                seen.append((cmd, kwargs))
                return subprocess.CompletedProcess(cmd, 0, stdout="SUCCESS: Vault encrypted", stderr="")

            ok, msg = store_windows_credential("Ithyaash", "pw123", base_dir=tmp, runner=fake_runner)
            self.assertTrue(ok, msg)
            self.assertEqual(seen[0][0][1:], ["store", "Ithyaash", "pw123"])
            self.assertIsInstance(detect_default_username(tmp), str)

    def test_verify_password_blocks_wrong_password_before_saving(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            with patch("scripts.store_credential.verify_windows_password", return_value=(False, "Wrong password / PIN rejected")):
                ok, msg = store_windows_credential("Prem", "1234", base_dir=tmp, verify_password=True)
                self.assertFalse(ok)
                self.assertIn("PIN", msg)

    def test_validate_and_store_windows_hello_pin_mode(self):
        ok, _ = validate_vault_inputs("Prem", "123", "123", credential_type="pin")
        self.assertFalse(ok)
        ok, _ = validate_vault_inputs("Prem", "1234", "1235", credential_type="pin")
        self.assertFalse(ok)
        ok, _ = validate_vault_inputs("Prem", "1234", "1234", credential_type="pin")
        self.assertTrue(ok)

        with tempfile.TemporaryDirectory() as tmp:
            svc_dir = os.path.join(tmp, "service")
            os.makedirs(svc_dir, exist_ok=True)
            with open(os.path.join(svc_dir, "VaultTestRunner.exe"), "wb") as f:
                f.write(b"MZ")

            def fake_runner(cmd, **kwargs):
                return subprocess.CompletedProcess(cmd, 0, stdout="SUCCESS: Vault encrypted", stderr="")

            ok, msg = store_windows_credential("Prem", "1234", base_dir=tmp, runner=fake_runner, verify_password=False)
            self.assertTrue(ok, msg)


if __name__ == "__main__":
    unittest.main()
