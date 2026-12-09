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

    def test_step_views_expose_next_navigation_callbacks(self):
        import ctypes
        from unittest.mock import patch
        from enrollment_app.app import EnrollmentApp

        with patch.object(ctypes.windll.shell32, "Shell_NotifyIconW", return_value=True):
            app = EnrollmentApp(start_minimized=True, enable_tray=False)
            app.update_idletasks()
            try:
                app.show_view("setup")
                setup_view = app._views["setup"]
                self.assertEqual(setup_view.next_btn.winfo_manager(), "")
                setup_view._on_next_clicked()
                self.assertEqual(app._active_key, "enroll")

                enroll_view = app._views["enroll"]
                self.assertEqual(enroll_view.next_button.winfo_manager(), "")
                enroll_view._on_next_clicked()
                self.assertEqual(app._active_key, "security")

                sec_view = app._views["security"]
                self.assertEqual(sec_view.next_btn.winfo_manager(), "")
                sec_view._on_next_clicked()
                self.assertEqual(app._active_key, "overview")
            finally:
                app.destroy()

    def test_reset_takes_button_clears_progress_and_restores_take_1(self):
        import ctypes
        from unittest.mock import patch
        from enrollment_app.app import EnrollmentApp

        with patch.object(ctypes.windll.shell32, "Shell_NotifyIconW", return_value=True):
            app = EnrollmentApp(start_minimized=False, enable_tray=False)
            app.show_view("enroll")
            app.update_idletasks()
            app.update()
            try:
                ev = app._views["enroll"]
                self.assertTrue(ev.reset_takes_button.winfo_ismapped())
                ev.engine.takes.append([0.1] * 8000)
                ev.reset_takes_button.invoke()
                app.update_idletasks()
                self.assertEqual(len(ev.engine.takes), 0)
                self.assertEqual(ev.record_button.cget("text"), "Record Take 1")
                self.assertEqual(ev.passphrase_entry.cget("state"), "normal")
            finally:
                app.destroy()


if __name__ == "__main__":
    unittest.main()
