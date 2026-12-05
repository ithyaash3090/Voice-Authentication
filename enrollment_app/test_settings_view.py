"""
Unit tests for SettingsRepairView & execute_repair_action wiring (Issue 47).
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from enrollment_app.settings_view import execute_repair_action


class TestSettingsRepairViewActions(unittest.TestCase):
    def test_restart_service_action(self):
        with patch("enrollment_app.settings_view.restart_service_silent", return_value=(True, "restarted")) as m:
            ok, msg = execute_repair_action("restart_service", base_dir=BASE_DIR)
        self.assertTrue(ok)
        self.assertEqual(msg, "restarted")
        m.assert_called_once()

    def test_enable_and_disable_lockscreen_actions(self):
        with patch("enrollment_app.settings_view.register_provider_silent", return_value=(True, "enabled")) as en, \
             patch("enrollment_app.settings_view.unregister_provider_silent", return_value=(True, "disabled")) as dis:
            ok1, msg1 = execute_repair_action("enable_lockscreen", base_dir=BASE_DIR)
            ok2, msg2 = execute_repair_action("disable_lockscreen", base_dir=BASE_DIR)
        self.assertTrue(ok1 and ok2)
        self.assertEqual(msg1, "enabled")
        self.assertEqual(msg2, "disabled")
        en.assert_called_once()
        dis.assert_called_once()

    def test_diagnostics_action_formats_report(self):
        fake_item = MagicMock(label="Pipe", status_code="PASS", detail="READY")
        fake_report = MagicMock(ready_for_lockscreen=True, items=[fake_item])
        with patch("enrollment_app.settings_view.run_preflight_diagnostics", return_value=fake_report):
            ok, msg = execute_repair_action("diagnostics", base_dir=BASE_DIR)
        self.assertTrue(ok)
        self.assertIn("READY for Win + L", msg)
        self.assertIn("Pipe: PASS - READY", msg)

    def test_unknown_action_returns_false(self):
        ok, msg = execute_repair_action("nonexistent_action", base_dir=BASE_DIR)
        self.assertFalse(ok)
        self.assertIn("Unknown repair action", msg)


if __name__ == "__main__":
    unittest.main()
