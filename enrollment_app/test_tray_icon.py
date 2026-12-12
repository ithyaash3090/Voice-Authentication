"""Unit tests for Windows System Tray integration in enrollment_app."""

import ctypes
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
import zlib


class TestTrayIcon(unittest.TestCase):
    def _run_loop_with_fakes(self, *, initial_add_failures, test_mode, message_hook=None):
        """Drive the real _run_loop with mocked Win32/threads/sleep for deterministic tests."""
        from enrollment_app import tray_icon as tray_mod
        from enrollment_app.tray_icon import NIM_ADD, VoiceAuthTrayIcon

        hwnd = 0x4444
        taskbar_msg = 0xC123
        captured = {"hwnd": hwnd, "taskbar_msg": taskbar_msg}
        nim_adds = [0]

        def shell_notify(msg, _lp_nid):
            if msg == NIM_ADD:
                nim_adds[0] += 1
                return nim_adds[0] > initial_add_failures
            return True

        shell32 = MagicMock()
        shell32.Shell_NotifyIconW.side_effect = shell_notify

        user32 = MagicMock()
        user32.RegisterWindowMessageW.return_value = taskbar_msg
        user32.RegisterClassExW.return_value = 1
        user32.CreateWindowExW.return_value = hwnd
        user32.CreateIconFromResourceEx.return_value = 0x1234
        user32.DefWindowProcW.return_value = 0
        user32.GetMessageW.return_value = 0

        kernel32 = MagicMock()
        kernel32.GetModuleHandleW.return_value = 1

        class FakeThread:
            def __init__(self, target=None, daemon=None, name=None):
                self.target = target

            def start(self):
                captured["retry_target"] = self.target

        real_wndproc_type = tray_mod._WNDPROC

        class CapturingWndProc:
            def __new__(cls, func):
                captured["wndproc"] = func
                return real_wndproc_type(func)

        fake_os = SimpleNamespace(environ={"VOICEAUTH_TEST_MODE": "1"} if test_mode else {})
        sleep_mock = MagicMock()

        tray = VoiceAuthTrayIcon()

        def fake_get_message(_msg_ref, _hwnd, _lo, _hi):
            if message_hook is not None:
                message_hook(captured, tray)
            return 0

        user32.GetMessageW.side_effect = fake_get_message

        with patch.object(
            tray_mod.ctypes, "windll",
            SimpleNamespace(user32=user32, kernel32=kernel32, shell32=shell32),
        ), patch.object(tray_mod, "_WNDPROC", CapturingWndProc), patch.object(
            tray_mod, "threading", SimpleNamespace(Thread=FakeThread)
        ), patch.object(tray_mod, "os", fake_os, create=True), patch.object(
            tray_mod, "time", SimpleNamespace(sleep=sleep_mock), create=True
        ):
            tray._run_loop()

        return tray, captured, nim_adds, sleep_mock

    def test_boot_nim_add_retry_registers_icon(self):
        observed = {}

        def message_hook(captured, tray):
            retry_target = captured["retry_target"]
            self.assertIsNotNone(retry_target)
            retry_target()
            observed["registered"] = tray.icon_registered

        _tray, _captured, nim_adds, sleep_mock = self._run_loop_with_fakes(
            initial_add_failures=1, test_mode=False, message_hook=message_hook
        )

        self.assertEqual(nim_adds[0], 2)
        self.assertTrue(observed["registered"])
        sleep_mock.assert_called_once_with(1.0)

    def test_taskbar_created_reregisters_icon(self):
        observed = {}

        def message_hook(captured, tray):
            captured["wndproc"](
                captured["hwnd"], captured["taskbar_msg"], 0, 0
            )
            observed["registered"] = tray.icon_registered

        _tray, _captured, nim_adds, _sleep = self._run_loop_with_fakes(
            initial_add_failures=1, test_mode=True, message_hook=message_hook
        )

        self.assertEqual(nim_adds[0], 2)
        self.assertTrue(observed["registered"])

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
