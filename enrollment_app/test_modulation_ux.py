"""Unit tests for 5-6 Take Modulation Prompt Cards & Signal Indicator UX (Issue 52)."""

import unittest
from enrollment_app.theme import MODULATION_PROMPTS


class TestModulationWizardUX(unittest.TestCase):
    def test_modulation_prompts_cover_all_6_takes(self):
        self.assertGreaterEqual(len(MODULATION_PROMPTS), 6)
        titles = [title for title, _ in MODULATION_PROMPTS]
        self.assertEqual(titles[0], "Normal Voice")
        self.assertEqual(titles[1], "Soft / Morning")
        for title, hint in MODULATION_PROMPTS:
            self.assertTrue(len(title.strip()) > 0)
            self.assertTrue(len(hint.strip()) > 10)


if __name__ == "__main__":
    unittest.main()
