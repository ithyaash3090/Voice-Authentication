"""
scripts/test_issue16_release.py - Unit test suite for Issue 16: Cold Boot Benchmark, Model Downloader, and Deployment Scripts
"""

import os
import subprocess
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from download_models import verify_models_installed
from scripts.benchmark_cold_boot import measure_model_cold_boot, measure_service_startup


class TestIssue16Release(unittest.TestCase):
    def test_download_models_integrity(self):
        """Verify download_models.py successfully detects and verifies offline models."""
        self.assertTrue(verify_models_installed(), "Offline models integrity check failed")

    def test_cold_boot_latency_under_1_5s(self):
        """Verify cold boot initialization of models and background service completes in < 1.50s."""
        srv = measure_service_startup()
        self.assertTrue(srv["pipe_ready"], "Background service pipe listener failed to bind")

        models = measure_model_cold_boot()
        total_time_sec = (models["models_total_ms"] + srv["service_bind_ms"]) / 1000.0
        self.assertLess(total_time_sec, 1.50, f"Cold boot latency {total_time_sec:.3f}s exceeds 1.50s budget")

    def test_deployment_scripts_exist_and_valid(self):
        """Verify install_service.bat and register_provider.bat exist with administrator checks."""
        install_bat = os.path.join(BASE_DIR, "install_service.bat")
        register_bat = os.path.join(BASE_DIR, "register_provider.bat")

        self.assertTrue(os.path.exists(install_bat), "install_service.bat missing")
        self.assertTrue(os.path.exists(register_bat), "register_provider.bat missing")

        with open(install_bat, "r", encoding="utf-8") as f:
            install_content = f.read()
            self.assertIn("net session", install_content)
            self.assertIn("sc create", install_content)
            self.assertIn("VoiceAuthService", install_content)

        with open(register_bat, "r", encoding="utf-8") as f:
            register_content = f.read()
            self.assertIn("net session", register_content)
            self.assertIn("reg add", register_content)
            self.assertIn("{B8A4620A-82E5-4C3D-88F4-44F4E25518D0}", register_content)


if __name__ == "__main__":
    unittest.main()
