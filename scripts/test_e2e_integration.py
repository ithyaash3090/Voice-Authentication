"""
scripts/test_e2e_integration.py - Unit test suite for Issue 15: End-to-End System Integration and Noise Robustness.
Asserts:
- FAR < 1.0%
- FRR < 5.0%
- End-to-End Lock Screen to Desktop Unlock Pipeline is verified.
"""

import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.verify_e2e_integration import E2EIntegrationVerifier


class TestE2EIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verifier = E2EIntegrationVerifier(target_f0=135.0, threshold=0.70)

    def test_impostor_rejection_far_under_1_percent(self):
        """Verify Acceptance Criteria: False Acceptance Rate (FAR) under 1 percent."""
        res = self.verifier.benchmark_impostor_rejection(num_trials=49)
        self.assertTrue(res["passed"], f"Impostor rejection benchmark failed: {res}")
        self.assertLess(res["far_percent"], 1.0, f"FAR {res['far_percent']}% exceeds 1.0% budget")
        self.assertLess(res["max_score"], 0.70, "An impostor achieved a score above the match threshold")

    def test_ambient_noise_robustness_frr_under_5_percent(self):
        """Verify Acceptance Criteria: False Rejection Rate (FRR) under 5 percent."""
        res = self.verifier.benchmark_noise_robustness(trials_per_level=10)
        self.assertTrue(res["passed"], f"Noise robustness benchmark failed: {res}")
        self.assertLess(res["overall_frr"], 5.0, f"FRR {res['overall_frr']}% exceeds 5.0% budget")

    def test_end_to_end_unlock_pipeline(self):
        """Verify end-to-end pipeline from lock screen tile selection to desktop unlock."""
        res = self.verifier.validate_end_to_end_pipeline()
        self.assertTrue(res["passed"], f"End-to-End pipeline validation failed: {res}")
        self.assertTrue(res["credential_provider"], "Credential Provider COM check failed")
        self.assertTrue(res["dpapi_vault"], "DPAPI Hardware Vault check failed")
        self.assertTrue(res["phrase_recognizer"], "Offline Vosk phrase recognizer check failed")
        self.assertTrue(res["lockout_policy"], "MFA lockout policy check failed")


if __name__ == "__main__":
    unittest.main()
