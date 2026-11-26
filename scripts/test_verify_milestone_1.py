"""
Unit Tests for Issue 09: Milestone 1 Verification Suite
"""

import unittest
from scripts.verify_milestone_1 import Milestone1Verifier


class TestMilestone1Verification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verifier = Milestone1Verifier()

    def test_pillar1_ai_engine(self):
        """Verify AI Engine resource budget, latency, and biometric discrimination."""
        passed = self.verifier.verify_ai_engine()
        self.assertTrue(passed, "Pillar 1: AI Engine Verification failed.")

    def test_pillar2_enrollment_engine(self):
        """Verify Enrollment voiceprint averaging, schema, and biometric matching."""
        passed = self.verifier.verify_enrollment_engine()
        self.assertTrue(passed, "Pillar 2: Enrollment Engine Verification failed.")

    def test_pillar3_service_and_ipc(self):
        """Verify Windows Service Named Pipe IPC and Session 0 audio ingestion."""
        passed = self.verifier.verify_service_and_ipc()
        self.assertTrue(passed, "Pillar 3: Service & IPC Verification failed.")

    def test_pillar4_credential_provider(self):
        """Verify Credential Provider COM scaffolding and tile interface."""
        passed = self.verifier.verify_credential_provider()
        self.assertTrue(passed, "Pillar 4: Credential Provider Verification failed.")


if __name__ == "__main__":
    unittest.main()
