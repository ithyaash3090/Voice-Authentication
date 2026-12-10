"""Unit tests for Windows System Tray integration in enrollment_app."""

import ctypes
import struct
import unittest
from unittest.mock import patch
import zlib


class TestTrayIcon(unittest.TestCase):
    def test_microphone_tray_png_and_hicon(self):
        from enrollment_app.tray_icon import build_microphone_tray_png, create_tray_hicon

        png = build_microphone_tray_png(32)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        w, h, bpp, ctype = struct.unpack(">IIBB", png[16:26])
        self.assertEqual((w, h, bpp, ctype), (32, 32, 8, 6))

        pos = 8
        idat = None
        while pos < len(png):
            length, tag = struct.unpack(">I4s", png[pos:pos + 8])
            if tag == b"IDAT":
                idat = png[pos + 8:pos + 8 + length]
                break
            pos += 12 + length
        self.assertIsNotNone(idat)
        pixels = zlib.decompress(idat)
        self.assertEqual(len(pixels), 32 * (1 + 32 * 4))
        self.assertEqual(tuple(pixels[1:5]), (0, 0, 0, 0))  # Transparent corner

        hicon = create_tray_hicon(32)
        self.assertTrue(bool(hicon))
        ctypes.windll.user32.DestroyIcon(hicon)

    def test_notifyicondata_x64_struct_size_and_lifecycle(self):
        from enrollment_app.tray_icon import (
            IDM_ENROLL,
            IDM_EXIT,
            IDM_OPEN,
            NIM_ADD,
            NIM_DELETE,
            VoiceAuthTrayIcon,
            _NOTIFYICONDATAW,
        )

        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(_NOTIFYICONDATAW), 976)

        events = []
        tray_calls = []

        def fake_shell_notify(msg, lp_nid):
            tray_calls.append(msg)
            return True

        tray = VoiceAuthTrayIcon(
            on_open=lambda: events.append("open"),
            on_enroll=lambda: events.append("enroll"),
            on_exit=lambda: events.append("exit"),
        )
        with patch.object(ctypes.windll.shell32, "Shell_NotifyIconW", side_effect=fake_shell_notify):
            started = tray.start()
            self.assertTrue(started)
            self.assertTrue(tray.icon_registered)
            self.assertIn(NIM_ADD, tray_calls)

            tray._dispatch_action(IDM_OPEN)
            tray._dispatch_action(IDM_ENROLL)
            tray._dispatch_action(IDM_EXIT)
            self.assertEqual(events, ["open", "enroll", "exit"])

            tray.stop()
            self.assertFalse(tray.icon_registered)
            self.assertIn(NIM_DELETE, tray_calls)

    def test_enrollment_app_hide_restore_and_cleanup(self):
        from enrollment_app.app import EnrollmentApp
        from enrollment_app.tray_icon import NIM_DELETE

        tray_msgs = []

        def fake_shell_notify(msg, lp_nid):
            tray_msgs.append(msg)
            return True

        with patch.object(ctypes.windll.shell32, "Shell_NotifyIconW", side_effect=fake_shell_notify):
            app = EnrollmentApp(enable_tray=True)
            app.update_idletasks()
            app.update()
            try:
                self.assertIsNotNone(app.tray_controller)
                self.assertTrue(app.tray_controller.icon_registered)
                # G-Helper style: starts hidden in the tray, not cluttering the desktop
                self.assertEqual(app.state(), "withdrawn")

                app.toggle_tray_window()
                app.update_idletasks()
                self.assertNotEqual(app.state(), "withdrawn")

                app.toggle_tray_window()
                app.update_idletasks()
                self.assertEqual(app.state(), "withdrawn")

                app.restore_from_tray()
                app.update_idletasks()
                self.assertNotEqual(app.state(), "withdrawn")
            finally:
                tray_ref = app.tray_controller
                app.destroy()
                if tray_ref is not None:
                    self.assertFalse(tray_ref.icon_registered)
                    self.assertIn(NIM_DELETE, tray_msgs)

    def test_ensure_admin_elevation_relaunches_when_not_admin(self):
        from enrollment_app import app as app_mod

        with patch.object(app_mod, "is_user_admin", return_value=False):
            with patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=42) as mock_exec:
                with patch.dict("os.environ", {}, clear=False):
                    relaunched = app_mod.ensure_admin_elevation(["--tab", "setup"])
                    self.assertTrue(relaunched)
                    mock_exec.assert_called_once()
                    args = mock_exec.call_args[0]
                    self.assertEqual(args[1], "runas")

        with patch.object(app_mod, "is_user_admin", return_value=True):
            with patch.object(ctypes.windll.shell32, "ShellExecuteW") as mock_exec:
                self.assertFalse(app_mod.ensure_admin_elevation([]))
                mock_exec.assert_not_called()

    def test_ensure_admin_elevation_enforces_admin_even_in_tray_mode(self):
        from enrollment_app import app as app_mod

        with patch.object(app_mod, "is_user_admin", return_value=False):
            with patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=42) as mock_exec:
                with patch.dict("os.environ", {}, clear=False):
                    self.assertTrue(app_mod.ensure_admin_elevation(["--tray"]))
                    self.assertTrue(app_mod.ensure_admin_elevation(["--minimized"]))
                    self.assertEqual(mock_exec.call_count, 2)


if __name__ == "__main__":
    unittest.main()
