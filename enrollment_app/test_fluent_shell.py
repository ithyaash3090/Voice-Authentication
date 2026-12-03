"""Unit tests for the Fluent Desktop App Shell (Issue 32)."""

import unittest

from enrollment_app.app import NAV_ITEMS, query_input_devices
from enrollment_app.theme import PALETTE


class TestFluentShell(unittest.TestCase):
    def test_theme_palette_tokens_present(self):
        for key in ("bg_window", "bg_sidebar", "bg_card", "accent", "success", "warning", "danger"):
            self.assertIn(key, PALETTE)
            self.assertTrue(PALETTE[key].startswith("#"))

    def test_navigation_items_include_all_core_tabs(self):
        keys = [k for k, _ in NAV_ITEMS]
        self.assertEqual(keys, ["overview", "setup", "enroll", "security", "settings"])

    def test_query_input_devices_returns_aligned_lists(self):
        names, indices = query_input_devices()
        self.assertEqual(len(names), len(indices))


if __name__ == "__main__":
    unittest.main()
