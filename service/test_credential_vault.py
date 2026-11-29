"""
Unit tests for Issue 13: DPAPI Hardware Credential Encryption and Secure Storage.
Validates DPAPI hardware isolation, biometric approval enforcement, and IPC commands.
"""

import os
import subprocess
import unittest

SERVICE_DIR = os.path.dirname(os.path.abspath(__file__))
TEST_RUNNER_EXE = os.path.join(SERVICE_DIR, "VaultTestRunner.exe")
TEST_RUNNER_CS = os.path.join(SERVICE_DIR, "VaultTestRunner.cs")
VAULT_CS = os.path.join(SERVICE_DIR, "CredentialVault.cs")
CSC_PATH = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"


class TestCredentialVault(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Compile VaultTestRunner.exe
        cmd = [
            CSC_PATH,
            "/nologo",
            "/target:exe",
            f"/out:{TEST_RUNNER_EXE}",
            "/r:System.Security.dll",
            "/r:System.dll",
            VAULT_CS,
            TEST_RUNNER_CS,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Failed to compile VaultTestRunner: {res.stderr}")

    def test_dpapi_vault_hardware_isolation_and_authorization(self):
        """Execute the native DPAPI test harness covering encryption, isolation, and access control."""
        res = subprocess.run([TEST_RUNNER_EXE], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Vault test failed with output:\n{res.stdout}\n{res.stderr}")
        self.assertIn("7/7 tests passed", res.stdout)

    def test_source_files_exist(self):
        """Confirm required vault architecture files exist."""
        self.assertTrue(os.path.exists(VAULT_CS))
        self.assertTrue(os.path.exists(os.path.join(SERVICE_DIR, "VoiceAuthService.exe")))


if __name__ == "__main__":
    unittest.main()
