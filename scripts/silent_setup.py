"""
scripts/silent_setup.py - Silent Background Service & Credential Provider Setup Engine (Issue 29)
Replaces visible batch/terminal prompts with hidden CREATE_NO_WINDOW subprocess orchestration
and structured progress callbacks for the unified Fluent desktop app.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Callable, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE_NAME = "VoiceAuthService"
DISPLAY_NAME = "Windows Voice Authentication Daemon"
CLSID = "{B8A4620A-82E5-4C3D-88F4-44F4E25518D0}"
PROVIDER_NAME = "Voice Authentication Credential Provider"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


@dataclass
class SetupProgress:
    """Structured progress update emitted during silent setup."""

    step: int
    total_steps: int
    percent: float
    message: str
    is_error: bool = False


ProgressCallback = Callable[[SetupProgress], None]


def is_admin() -> bool:
    """Return True if the current process has Windows Administrator privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_elevated(script_path: Optional[str] = None, args: str = "") -> bool:
    """Trigger a standard Windows UAC elevation prompt for the given Python script."""
    target = os.path.abspath(script_path or sys.argv[0])
    params = f'"{target}" {args}'.strip()
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, BASE_DIR, 1)
        return int(rc) > 32
    except Exception:
        return False


def _hidden_startupinfo():
    """Return a Windows STARTUPINFO configured to suppress any console window flash."""
    if os.name != "nt" or not hasattr(subprocess, "STARTUPINFO"):
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return si


def run_silent(
    cmd: List[str],
    cwd: Optional[str] = None,
    timeout: int = 120,
    runner=subprocess.run,
) -> subprocess.CompletedProcess:
    """Execute a command with CREATE_NO_WINDOW and hidden window flags."""
    kwargs = {
        "cwd": cwd or BASE_DIR,
        "capture_output": True,
        "text": True,
        "timeout": timeout,
    }
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
        si = _hidden_startupinfo()
        if si is not None:
            kwargs["startupinfo"] = si
    return runner(cmd, **kwargs)


def _emit(cb: Optional[ProgressCallback], step: int, total: int, message: str, is_error: bool = False) -> None:
    if cb is None:
        return
    pct = max(0.0, min(100.0, (step / float(total)) * 100.0))
    cb(SetupProgress(step=step, total_steps=total, percent=pct, message=message, is_error=is_error))


def install_service_silent(
    base_dir: str = BASE_DIR,
    progress_cb: Optional[ProgressCallback] = None,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Compile (if needed), register, and start VoiceAuthService without any terminal windows."""
    total = 5
    service_dir = os.path.join(base_dir, "service")
    service_exe = os.path.join(service_dir, "VoiceAuthService.exe")

    _emit(progress_cb, 1, total, "Stopping existing VoiceAuthService instance...")
    run_silent(["sc", "stop", SERVICE_NAME], cwd=base_dir, runner=runner)
    time.sleep(0.5) if runner is subprocess.run else None
    run_silent(["taskkill", "/F", "/IM", "VoiceAuthService.exe"], cwd=base_dir, runner=runner)
    run_silent(["sc", "delete", SERVICE_NAME], cwd=base_dir, runner=runner)

    _emit(progress_cb, 2, total, "Compiling Windows Voice Authentication Service...")
    build_bat = os.path.join(service_dir, "build.bat")
    if os.path.exists(build_bat):
        res = run_silent(["cmd", "/c", build_bat], cwd=service_dir, runner=runner)
        if res.returncode != 0 and not os.path.exists(service_exe):
            msg = (res.stderr or res.stdout or "Failed compiling VoiceAuthService.exe").strip()
            _emit(progress_cb, 2, total, msg, is_error=True)
            return False, msg

    if not os.path.exists(service_exe):
        msg = f"Missing service binary at {service_exe}"
        _emit(progress_cb, 2, total, msg, is_error=True)
        return False, msg

    _emit(progress_cb, 3, total, "Recording Python runtime path for LocalSystem Session 0...")
    python_txt = os.path.join(service_dir, "python_path.txt")
    try:
        with open(python_txt, "w", encoding="utf-8") as f:
            f.write(sys.executable + "\n")
    except OSError:
        pass
    run_silent(
        ["reg", "add", r"HKLM\SOFTWARE\VoiceAuthentication", "/v", "PythonExe", "/t", "REG_SZ", "/d", sys.executable, "/f"],
        cwd=base_dir,
        runner=runner,
    )
    run_silent(
        ["reg", "add", r"HKLM\SOFTWARE\VoiceAuthentication", "/v", "InstallDir", "/t", "REG_SZ", "/d", base_dir, "/f"],
        cwd=base_dir,
        runner=runner,
    )

    _emit(progress_cb, 4, total, "Registering VoiceAuthService with Windows Service Control Manager...")
    res = run_silent(
        [
            "sc", "create", SERVICE_NAME,
            "binPath=", service_exe,
            "start=", "auto",
            "depend=", "AudioSrv/AudioEndpointBuilder",
            "DisplayName=", DISPLAY_NAME,
            "obj=", "LocalSystem",
        ],
        cwd=base_dir,
        runner=runner,
    )
    if res.returncode != 0:
        msg = (res.stderr or res.stdout or f"sc create failed ({res.returncode})").strip()
        _emit(progress_cb, 4, total, msg, is_error=True)
        return False, msg

    run_silent(
        ["sc", "config", SERVICE_NAME, "start=", "auto", "depend=", "AudioSrv/AudioEndpointBuilder"],
        cwd=base_dir,
        runner=runner,
    )
    run_silent(
        ["sc", "failure", SERVICE_NAME, "reset=", "86400", "actions=", "restart/5000/restart/10000/restart/30000"],
        cwd=base_dir,
        runner=runner,
    )

    _emit(progress_cb, 5, total, "Starting VoiceAuthService daemon...")
    start_res = run_silent(["sc", "start", SERVICE_NAME], cwd=base_dir, runner=runner)
    if start_res.returncode not in (0, 1056):  # 1056 = already running
        msg = (start_res.stderr or start_res.stdout or f"sc start failed ({start_res.returncode})").strip()
        _emit(progress_cb, 5, total, msg, is_error=True)
        return False, msg

    return True, "VoiceAuthService installed and running."


def register_provider_silent(
    base_dir: str = BASE_DIR,
    progress_cb: Optional[ProgressCallback] = None,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Build (if toolchain available) and register VoiceCredentialProvider.dll silently."""
    total = 4
    cp_dir = os.path.join(base_dir, "credential_provider")
    dll_path = os.path.join(cp_dir, "VoiceCredentialProvider.dll")

    _emit(progress_cb, 1, total, "Checking Credential Provider binary...")
    if shutil.which("mingw32-make") and os.path.exists(os.path.join(cp_dir, "Makefile")):
        run_silent(["mingw32-make", "all"], cwd=cp_dir, runner=runner)

    if not os.path.exists(dll_path):
        msg = f"Missing VoiceCredentialProvider.dll at {dll_path}"
        _emit(progress_cb, 1, total, msg, is_error=True)
        return False, msg

    _emit(progress_cb, 2, total, "Granting SYSTEM permissions on Credential Provider DLL...")
    run_silent(["icacls", dll_path, "/grant", "NT AUTHORITY\\SYSTEM:(RX)"], cwd=base_dir, runner=runner)
    run_silent(
        ["reg", "add", r"HKLM\SOFTWARE\VoiceAuthentication", "/v", "InstallDir", "/t", "REG_SZ", "/d", base_dir, "/f"],
        cwd=base_dir,
        runner=runner,
    )

    _emit(progress_cb, 3, total, "Registering COM InprocServer32 CLSID...")
    clsid_res = run_silent(
        ["reg", "add", rf"HKCR\CLSID\{CLSID}", "/ve", "/t", "REG_SZ", "/d", PROVIDER_NAME, "/f"],
        cwd=base_dir,
        runner=runner,
    )
    if clsid_res.returncode != 0:
        msg = (clsid_res.stderr or clsid_res.stdout or "Failed writing HKCR CLSID key").strip()
        _emit(progress_cb, 3, total, msg, is_error=True)
        return False, msg

    run_silent(
        ["reg", "add", rf"HKCR\CLSID\{CLSID}\InprocServer32", "/ve", "/t", "REG_SZ", "/d", dll_path, "/f"],
        cwd=base_dir,
        runner=runner,
    )
    run_silent(
        ["reg", "add", rf"HKCR\CLSID\{CLSID}\InprocServer32", "/v", "ThreadingModel", "/t", "REG_SZ", "/d", "Apartment", "/f"],
        cwd=base_dir,
        runner=runner,
    )

    _emit(progress_cb, 4, total, "Enabling Voice Authentication tile on Windows 11 Lock Screen...")
    cp_res = run_silent(
        [
            "reg", "add",
            rf"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\{CLSID}",
            "/ve", "/t", "REG_SZ", "/d", PROVIDER_NAME, "/f",
        ],
        cwd=base_dir,
        runner=runner,
    )
    if cp_res.returncode != 0:
        msg = (cp_res.stderr or cp_res.stdout or "Failed registering Credential Provider key").strip()
        _emit(progress_cb, 4, total, msg, is_error=True)
        return False, msg

    return True, "Windows 11 Lock Screen Credential Provider registered."


def unregister_provider_silent(
    base_dir: str = BASE_DIR,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Remove VoiceCredentialProvider from Windows 11 LogonUI silently."""
    run_silent(
        ["reg", "delete", rf"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\{CLSID}", "/f"],
        cwd=base_dir,
        runner=runner,
    )
    run_silent(["reg", "delete", rf"HKCR\CLSID\{CLSID}", "/f"], cwd=base_dir, runner=runner)
    return True, "Voice Authentication removed from Windows 11 Lock Screen."


def restart_service_silent(base_dir: str = BASE_DIR, runner=subprocess.run) -> tuple[bool, str]:
    """Restart VoiceAuthService silently from the GUI Settings/Repair view."""
    run_silent(["sc", "stop", SERVICE_NAME], cwd=base_dir, runner=runner)
    time.sleep(0.5) if runner is subprocess.run else None
    res = run_silent(["sc", "start", SERVICE_NAME], cwd=base_dir, runner=runner)
    if res.returncode not in (0, 1056):
        return False, (res.stderr or res.stdout or f"Restart failed ({res.returncode})").strip()
    return True, "VoiceAuthService restarted."


def run_full_silent_setup(
    base_dir: str = BASE_DIR,
    progress_cb: Optional[ProgressCallback] = None,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Execute full silent service installation + Lock Screen registration."""
    def _wrap(offset: int, span: float):
        def _inner(p: SetupProgress):
            if progress_cb:
                overall = offset + (p.percent / 100.0) * span
                progress_cb(
                    SetupProgress(
                        step=p.step,
                        total_steps=p.total_steps,
                        percent=overall,
                        message=p.message,
                        is_error=p.is_error,
                    )
                )
        return _inner

    ok_svc, msg_svc = install_service_silent(base_dir=base_dir, progress_cb=_wrap(0, 55.0), runner=runner)
    if not ok_svc:
        return False, msg_svc

    ok_cp, msg_cp = register_provider_silent(base_dir=base_dir, progress_cb=_wrap(55, 45.0), runner=runner)
    if not ok_cp:
        return False, msg_cp

    user = os.environ.get("USERNAME", "").strip()
    if user:
        run_silent(["icacls", base_dir, "/grant", f"{user}:(OI)(CI)F", "/T", "/C", "/Q"], cwd=base_dir, runner=runner)

    return True, "Service and Windows 11 Lock Screen provider setup complete."
