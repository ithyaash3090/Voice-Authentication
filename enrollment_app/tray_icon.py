"""
enrollment_app/tray_icon.py - Native Windows System Tray Icon (Zero External Dependencies)
Uses Win32 Shell_NotifyIconW + message-only window + CreateIconFromResourceEx
with an embedded 32x32 RGBA microphone PNG icon so VoiceAuth stays in the tray smoothly.
"""

from __future__ import annotations

import math
import struct
import threading
import zlib
from typing import Callable, Optional

try:
    import ctypes
    from ctypes import wintypes
except Exception:  # pragma: no cover
    ctypes = None
    wintypes = None


WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_APP = 0x8000
WM_TRAY_CALLBACK = WM_APP + 20

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002

NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
NIIF_INFO = 0x00000001

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTALIGN = 0x0008
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002

IDM_OPEN = 1001
IDM_ENROLL = 1002
IDM_SETTINGS = 1003
IDM_HIDE = 1004
IDM_EXIT = 1005

HWND_MESSAGE = ctypes.c_void_p(-3) if ctypes else None


def _sdf_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    pax = px - ax
    pay = py - ay
    bax = bx - ax
    bay = by - ay
    denom = bax * bax + bay * bay
    h = max(0.0, min(1.0, (pax * bax + pay * bay) / denom)) if denom > 0.0 else 0.0
    return math.hypot(pax - bax * h, pay - bay * h)


def build_microphone_tray_png(size: int = 32) -> bytes:
    """Generate a crisp 32x32 RGBA PNG tray icon (Fluent rounded tile + white microphone)."""
    raw = bytearray()
    half = size * 0.5
    tile_half = size * 0.4375
    corner_r = size * 0.14

    for y in range(size):
        raw.append(0)  # Filter 0
        py = (y + 0.5) - half
        for x in range(size):
            px = (x + 0.5) - half

            # Rounded square badge SDF
            qx = abs(px) - (tile_half - corner_r)
            qy = abs(py) - (tile_half - corner_r)
            d_tile = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - corner_r
            tile_alpha = max(0.0, min(1.0, 0.75 - d_tile))

            if tile_alpha <= 0.0:
                raw.extend((0, 0, 0, 0))
                continue

            # Crisp white microphone glyph SDF normalized to 32px
            s = size / 32.0
            stroke = 1.1 * s
            d_cap = _sdf_segment(px, py, 0.0, -7.2 * s, 0.0, -1.2 * s) - 3.6 * s
            if py >= -1.0 * s:
                d_u = abs(math.hypot(px, py + 1.0 * s) - 6.2 * s) - stroke
            else:
                d_u = _sdf_segment(abs(px), py, 6.2 * s, -2.5 * s, 6.2 * s, -1.0 * s) - stroke
            d_stem = _sdf_segment(px, py, 0.0, 5.2 * s, 0.0, 9.2 * s) - stroke
            d_base = _sdf_segment(px, py, -3.2 * s, 9.2 * s, 3.2 * s, 9.2 * s) - stroke
            d_glyph = min(d_cap, d_u, d_stem, d_base)
            glyph_mix = max(0.0, min(1.0, 0.7 - d_glyph))

            # Windows Accent Blue (#0078D4) blended cleanly with crisp white glyph
            r = int(round(0 + (255 - 0) * glyph_mix))
            g = int(round(120 + (255 - 120) * glyph_mix))
            b = int(round(212 + (255 - 212) * glyph_mix))
            a = int(round(tile_alpha * 255))
            raw.extend((r, g, b, a))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        body = tag + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


if ctypes is not None and wintypes is not None:
    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class _NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("hWnd", wintypes.HWND),
            ("uID", wintypes.UINT),
            ("uFlags", wintypes.UINT),
            ("uCallbackMessage", wintypes.UINT),
            ("hIcon", wintypes.HICON),
            ("szTip", wintypes.WCHAR * 128),
            ("dwState", wintypes.DWORD),
            ("dwStateMask", wintypes.DWORD),
            ("szInfo", wintypes.WCHAR * 256),
            ("uTimeoutOrVersion", wintypes.UINT),
            ("szInfoTitle", wintypes.WCHAR * 64),
            ("dwInfoFlags", wintypes.DWORD),
            ("guidItem", _GUID),
            ("hBalloonIcon", wintypes.HICON),
        ]

    _WNDPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t,
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )

    class _WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", _WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]


def create_tray_hicon(size: int = 32):
    """Create a Win32 HICON from the generated 32x32 RGBA microphone PNG."""
    if ctypes is None:
        return None
    user32 = ctypes.windll.user32
    png_data = build_microphone_tray_png(size=size)
    buf = (ctypes.c_ubyte * len(png_data)).from_buffer_copy(png_data)
    user32.CreateIconFromResourceEx.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    user32.CreateIconFromResourceEx.restype = wintypes.HICON
    hicon = user32.CreateIconFromResourceEx(buf, len(png_data), True, 0x00030000, size, size, 0)
    if not hicon:
        user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
        user32.LoadIconW.restype = wintypes.HICON
        hicon = user32.LoadIconW(None, ctypes.cast(32512, wintypes.LPCWSTR))
    return hicon


class VoiceAuthTrayIcon:
    """Manages a persistent Windows System Tray icon and context menu for VoiceAuth."""

    def __init__(
        self,
        tooltip: str = "VoiceAuth for Windows 11",
        on_open: Optional[Callable[[], None]] = None,
        on_toggle: Optional[Callable[[], None]] = None,
        on_enroll: Optional[Callable[[], None]] = None,
        on_settings: Optional[Callable[[], None]] = None,
        on_hide: Optional[Callable[[], None]] = None,
        on_exit: Optional[Callable[[], None]] = None,
    ):
        self.tooltip = tooltip[:127]
        self.on_open = on_open
        self.on_toggle = on_toggle or on_open
        self.on_enroll = on_enroll
        self.on_settings = on_settings
        self.on_hide = on_hide
        self.on_exit = on_exit

        self._hwnd = None
        self._hicon = None
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._stopped = threading.Event()
        self._icon_added = False
        self._running = False
        self._wndproc_ref = None
        self._class_name = f"VoiceAuthTrayWnd_{id(self)}"

    @property
    def icon_registered(self) -> bool:
        return self._icon_added

    def start(self) -> bool:
        """Start the tray message window thread and register the tray icon."""
        if ctypes is None or not hasattr(ctypes, "windll"):
            return False
        if self._thread is not None and self._thread.is_alive():
            return self._running

        self._stopped.clear()
        self._ready.clear()
        self._thread = threading.Thread(target=self._run_loop, name="VoiceAuthTrayThread", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)
        return self._running

    def show_notification(self, title: str, message: str) -> bool:
        """Display a native Windows tray balloon toast without blocking."""
        if not self._icon_added or not self._hwnd or ctypes is None:
            return False
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = NIF_INFO
        nid.szInfoTitle = title[:63]
        nid.szInfo = message[:255]
        nid.dwInfoFlags = NIIF_INFO
        return bool(ctypes.windll.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def stop(self) -> None:
        """Remove the tray icon cleanly and exit the Win32 message loop."""
        self._stopped.set()
        if ctypes is None or not hasattr(ctypes, "windll"):
            return
        user32 = ctypes.windll.user32
        hwnd = self._hwnd
        if hwnd:
            try:
                user32.PostMessageW(hwnd, WM_DESTROY, 0, 0)
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=1.5)
        self._thread = None

    def _dispatch_action(self, cmd_id: int) -> None:
        cb_map = {
            IDM_OPEN: self.on_open,
            IDM_ENROLL: self.on_enroll,
            IDM_SETTINGS: self.on_settings,
            IDM_HIDE: self.on_hide,
            IDM_EXIT: self.on_exit,
        }
        cb = cb_map.get(cmd_id)
        if cb:
            try:
                cb()
            except Exception:
                pass

    def _show_context_menu(self, hwnd) -> None:
        user32 = ctypes.windll.user32
        hmenu = user32.CreatePopupMenu()
        if not hmenu:
            return
        try:
            user32.AppendMenuW(hmenu, MF_STRING, IDM_OPEN, "Open VoiceAuth")
            user32.SetMenuDefaultItem(hmenu, IDM_OPEN, False)
            user32.AppendMenuW(hmenu, MF_STRING, IDM_ENROLL, "Enroll Voice")
            user32.AppendMenuW(hmenu, MF_STRING, IDM_SETTINGS, "Repair & Settings")
            user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(hmenu, MF_STRING, IDM_HIDE, "Hide to Tray")
            user32.AppendMenuW(hmenu, MF_STRING, IDM_EXIT, "Exit VoiceAuth")

            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(
                hmenu,
                TPM_RIGHTALIGN | TPM_BOTTOMALIGN | TPM_RETURNCMD | TPM_RIGHTBUTTON,
                pt.x,
                pt.y,
                0,
                hwnd,
                None,
            )
            user32.PostMessageW(hwnd, WM_NULL, 0, 0)
            if cmd:
                self._dispatch_action(int(cmd))
        finally:
            user32.DestroyMenu(hmenu)

    def _register_notify_icon(self, hwnd) -> bool:
        shell32 = ctypes.windll.shell32
        shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]
        shell32.Shell_NotifyIconW.restype = wintypes.BOOL

        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY_CALLBACK
        nid.hIcon = self._hicon
        nid.szTip = self.tooltip
        return bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))

    def _remove_notify_icon(self, hwnd) -> None:
        if not self._icon_added or not hwnd:
            return
        shell32 = ctypes.windll.shell32
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        self._icon_added = False

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.PostMessageW.restype = wintypes.BOOL
        user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
        user32.RegisterClassExW.restype = wintypes.ATOM
        user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
        user32.UnregisterClassW.restype = wintypes.BOOL
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        ]
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        user32.DestroyWindow.restype = wintypes.BOOL
        user32.DestroyIcon.argtypes = [wintypes.HICON]
        user32.DestroyIcon.restype = wintypes.BOOL
        user32.CreatePopupMenu.argtypes = []
        user32.CreatePopupMenu.restype = wintypes.HMENU
        user32.DestroyMenu.argtypes = [wintypes.HMENU]
        user32.DestroyMenu.restype = wintypes.BOOL
        user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR]
        user32.AppendMenuW.restype = wintypes.BOOL
        user32.SetMenuDefaultItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
        user32.SetMenuDefaultItem.restype = wintypes.BOOL
        user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        user32.GetCursorPos.restype = wintypes.BOOL
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        user32.SetForegroundWindow.restype = wintypes.BOOL
        user32.TrackPopupMenu.argtypes = [
            wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
        ]
        user32.TrackPopupMenu.restype = wintypes.BOOL
        user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = wintypes.BOOL
        user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.TranslateMessage.restype = wintypes.BOOL
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.restype = ctypes.c_ssize_t
        user32.PostQuitMessage.argtypes = [ctypes.c_int]
        user32.PostQuitMessage.restype = None
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
        user32.RegisterWindowMessageW.restype = wintypes.UINT

        taskbar_restart_msg = user32.RegisterWindowMessageW("TaskbarCreated")
        hinst = kernel32.GetModuleHandleW(None)
        self._hicon = create_tray_hicon(32)

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_TRAY_CALLBACK:
                event = lparam & 0xFFFF
                if event == WM_LBUTTONUP:
                    if self.on_toggle:
                        try:
                            self.on_toggle()
                        except Exception:
                            pass
                    return 0
                if event == WM_LBUTTONDBLCLK:
                    self._dispatch_action(IDM_OPEN)
                    return 0
                if event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_context_menu(hwnd)
                    return 0
            elif msg == WM_COMMAND:
                self._dispatch_action(wparam & 0xFFFF)
                return 0
            elif taskbar_restart_msg and msg == taskbar_restart_msg:
                self._icon_added = self._register_notify_icon(hwnd)
                return 0
            elif msg == WM_DESTROY:
                self._remove_notify_icon(hwnd)
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = _WNDPROC(wndproc)

        wc = _WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = self._class_name

        atom = user32.RegisterClassExW(ctypes.byref(wc))
        if not atom:
            self._ready.set()
            return

        hwnd = user32.CreateWindowExW(
            0, self._class_name, "VoiceAuthTray", 0, 0, 0, 0, 0, None, None, hinst, None
        )
        self._hwnd = hwnd
        if not hwnd:
            user32.UnregisterClassW(self._class_name, hinst)
            self._ready.set()
            return

        self._icon_added = self._register_notify_icon(hwnd)
        self._running = True
        self._ready.set()

        # On Windows restart, Explorer's taskbar may not be ready for a few seconds; retry NIM_ADD cleanly.
        if not self._icon_added and os.environ.get("VOICEAUTH_TEST_MODE") != "1":
            def _retry_tray_add():
                for _ in range(15):
                    if self._stopped.is_set() or self._icon_added:
                        return
                    time.sleep(1.0)
                    if not self._stopped.is_set() and self._hwnd:
                        if self._register_notify_icon(self._hwnd):
                            self._icon_added = True
                            return

            threading.Thread(target=_retry_tray_add, daemon=True).start()

        msg = wintypes.MSG()
        while not self._stopped.is_set() and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        self._running = False
        self._remove_notify_icon(hwnd)
        if self._hicon:
            try:
                user32.DestroyIcon(self._hicon)
            except Exception:
                pass
            self._hicon = None
        if hwnd:
            try:
                user32.DestroyWindow(hwnd)
            except Exception:
                pass
            self._hwnd = None
        try:
            user32.UnregisterClassW(self._class_name, hinst)
        except Exception:
            pass
