"""
enrollment_app/app.py - Unified Windows 11 Fluent Desktop Application (Issue 32)
Provides a sidebar-navigated desktop shell (Overview, Setup, Enroll Voice, Security, Settings)
with live pre-flight diagnostics and zero terminal chrome for end users.
"""

from __future__ import annotations

import os
import sys
import threading
from typing import Dict, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import customtkinter as ctk
import sounddevice as sd

from enrollment_app.theme import PALETTE, font
from scripts.lockscreen_diagnostics import DiagnosticsReport, run_preflight_diagnostics

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


NAV_ITEMS: List[Tuple[str, str]] = [
    ("overview", "Overview"),
    ("setup", "One-Click Setup"),
    ("enroll", "Enroll Voice"),
    ("security", "Password Vault"),
    ("settings", "Repair & Settings"),
]


def _hostapi_priority(api_name: str) -> int:
    upper = (api_name or "").upper()
    if "WASAPI" in upper:
        return 0
    if "MME" in upper:
        return 1
    if "DIRECTSOUND" in upper:
        return 2
    if "WDM-KS" in upper:
        return 3
    return 4


def _short_api_tag(api_name: str) -> str:
    upper = (api_name or "").upper()
    if "WASAPI" in upper:
        return "WASAPI"
    if "MME" in upper:
        return "MME"
    if "DIRECTSOUND" in upper:
        return "DirectSound"
    if "WDM-KS" in upper:
        return "WDM-KS"
    return api_name.strip()


def list_all_input_devices(
    devices: List[dict],
    hostapis: Optional[List[dict]] = None,
    default_idx: Optional[int] = None,
) -> Tuple[List[str], List[Optional[int]]]:
    """Enumerate ALL active input microphones with Host API and sample rate tags, sorted by reliability."""
    api_names = {i: (api.get("name") or "") for i, api in enumerate(hostapis or [])}
    entries = []
    for idx, dev in enumerate(devices):
        if dev.get("max_input_channels", 0) <= 0:
            continue
        api_name = api_names.get(dev.get("hostapi"), "")
        name = (dev.get("name") or f"Microphone {idx}").strip()
        sr = float(dev.get("default_samplerate") or 0.0)
        rate_str = f"{sr / 1000.0:.1f}kHz".replace(".0kHz", "kHz") if sr > 0 else ""
        api_tag = _short_api_tag(api_name)
        meta_parts = [p for p in (api_tag, rate_str) if p]
        meta = f" ({' | '.join(meta_parts)})" if meta_parts else ""
        default_tag = " [Default]" if idx == default_idx else ""
        entries.append((_hostapi_priority(api_name), idx, f"[{idx}] {name}{meta}{default_tag}"))

    entries.sort(key=lambda item: (item[0], item[1]))
    return [label for _, _, label in entries], [idx for _, idx, _ in entries]


_IGNORED_INPUT_PATTERNS = (
    "microsoft sound mapper",
    "primary sound capture",
    "stereo mix",
    "what u hear",
    "pc speaker",
    "loopback",
    "wave out",
)


def _is_supported_mic_name(name: str) -> bool:
    lower = (name or "").strip().lower()
    if not lower or lower.endswith("()"):
        return False
    return not any(pat in lower for pat in _IGNORED_INPUT_PATTERNS)


def filter_clean_input_devices(
    devices: List[dict],
    hostapis: Optional[List[dict]] = None,
    default_idx: Optional[int] = None,
) -> Tuple[List[str], List[Optional[int]]]:
    """Return only real, supported laptop microphones (WASAPI preferred, deduplicated)."""
    api_names = {i: (api.get("name") or "") for i, api in enumerate(hostapis or [])}
    candidates = []
    for idx, dev in enumerate(devices):
        if dev.get("max_input_channels", 0) <= 0:
            continue
        name = (dev.get("name") or f"Microphone {idx}").strip()
        if not _is_supported_mic_name(name):
            continue
        api_name = api_names.get(dev.get("hostapi"), "")
        sr = float(dev.get("default_samplerate") or 0.0)
        candidates.append((idx, name, api_name, sr))

    if not candidates:
        return [], []

    wasapi = [c for c in candidates if "WASAPI" in c[2].upper()]
    mme = [c for c in candidates if "MME" in c[2].upper()]
    preferred = wasapi if wasapi else (mme if mme else candidates)

    seen_prefixes = set()
    names: List[str] = []
    indices: List[Optional[int]] = []
    for idx, name, api_name, sr in preferred:
        key = name.lower()[:24]
        if key in seen_prefixes:
            continue
        seen_prefixes.add(key)
        api_tag = _short_api_tag(api_name)
        rate_str = f"{sr / 1000.0:.1f}kHz".replace(".0kHz", "kHz") if sr > 0 else ""
        meta_parts = [p for p in (api_tag, rate_str) if p]
        meta = f" ({' | '.join(meta_parts)})" if meta_parts else ""
        default_tag = " [Default]" if idx == default_idx else ""
        names.append(f"[{idx}] {name}{meta}{default_tag}")
        indices.append(idx)

    return names, indices


def _is_device_stream_supported(device_idx: Optional[int], dev_info: dict) -> bool:
    """Verify PortAudio/WASAPI actually supports opening this input device."""
    native_rate = int(round(float(dev_info.get("default_samplerate") or 48000)))
    for rate in (16000, native_rate):
        try:
            sd.check_input_settings(device=device_idx, channels=1, samplerate=rate, dtype="float32")
            return True
        except Exception:
            continue
    return False


def query_input_devices() -> Tuple[List[str], List[Optional[int]]]:
    """Enumerate supported microphone input devices on the user's laptop via sounddevice."""
    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        default_in = sd.default.device[0] if isinstance(sd.default.device, (list, tuple)) else sd.default.device
        names, indices = filter_clean_input_devices(devices, hostapis=hostapis, default_idx=default_in)
        verified_names: List[str] = []
        verified_indices: List[Optional[int]] = []
        for label, idx in zip(names, indices):
            if idx is not None and 0 <= idx < len(devices) and _is_device_stream_supported(idx, devices[idx]):
                verified_names.append(label)
                verified_indices.append(idx)
        return (verified_names, verified_indices) if verified_indices else (names, indices)
    except Exception:
        return [], []


class OverviewView(ctk.CTkFrame):
    """Home dashboard displaying live Windows 11 Lock Screen readiness and quick actions."""

    def __init__(self, master, app_controller):
        super().__init__(master, fg_color="transparent")
        self.app = app_controller
        self._row_widgets: Dict[str, Tuple[ctk.CTkLabel, ctk.CTkLabel, ctk.CTkLabel]] = {}
        self._pending_update = None
        self._build_ui()
        self.refresh_diagnostics()
        self.check_updates_async(silent=True)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 14))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            title_col,
            text="Windows 11 Voice Unlock Overview",
            font=font(22, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_col,
            text="Check system readiness before locking your PC with Win + L.",
            font=font(13),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        self.refresh_btn = ctk.CTkButton(
            header,
            text="Refresh Checks",
            width=130,
            height=34,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=self.refresh_diagnostics,
        )
        self.refresh_btn.pack(side="right", pady=4)

        self.update_btn = ctk.CTkButton(
            header,
            text="Check Updates",
            width=130,
            height=34,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=self._on_update_clicked,
        )
        self.update_btn.pack(side="right", padx=(0, 8), pady=4)

        self.banner = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        self.banner.pack(fill="x", pady=(0, 14))

        self.banner_title = ctk.CTkLabel(
            self.banner,
            text="Checking system readiness...",
            font=font(15, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.banner_title.pack(anchor="w", padx=18, pady=(14, 2))
        self.banner_sub = ctk.CTkLabel(
            self.banner,
            text="Probing offline models, voiceprint, DPAPI vault, background service, and Lock Screen tile.",
            font=font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.banner_sub.pack(anchor="w", padx=18, pady=(0, 14))

        self.checks_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        self.checks_card.pack(fill="both", expand=True, pady=(0, 14))

        check_defs = [
            ("models", "Offline AI Models"),
            ("voiceprint", "Voiceprint Profile"),
            ("vault", "DPAPI Password Vault"),
            ("service", "Background Service"),
            ("pipe", "Named Pipe IPC"),
            ("provider", "Lock Screen Provider"),
        ]
        for idx, (key, label) in enumerate(check_defs):
            row = ctk.CTkFrame(self.checks_card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=(12 if idx == 0 else 6, 12 if idx == len(check_defs) - 1 else 6))

            name_lbl = ctk.CTkLabel(row, text=label, width=165, anchor="w", font=font(13, "bold"), text_color=PALETTE["text_primary"])
            name_lbl.pack(side="left")

            badge_lbl = ctk.CTkLabel(
                row,
                text="CHECKING",
                width=90,
                corner_radius=6,
                fg_color=PALETTE["bg_card_alt"],
                text_color=PALETTE["text_secondary"],
                font=font(11, "bold"),
            )
            badge_lbl.pack(side="left", padx=(6, 12))

            detail_lbl = ctk.CTkLabel(row, text="...", anchor="w", font=font(12), text_color=PALETTE["text_secondary"])
            detail_lbl.pack(side="left", fill="x", expand=True)
            self._row_widgets[key] = (name_lbl, badge_lbl, detail_lbl)

        self.mic_summary_label = ctk.CTkLabel(
            self.checks_card,
            text="Active Microphone: Detecting...",
            anchor="w",
            font=font(12),
            text_color=PALETTE["text_secondary"],
        )
        self.mic_summary_label.pack(fill="x", padx=16, pady=(2, 12))

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x")
        ctk.CTkButton(
            actions,
            text="1. Run One-Click Setup",
            height=38,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=font(13, "bold"),
            command=lambda: self.app.show_view("setup"),
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            actions,
            text="2. Enroll Voice",
            height=38,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(13, "bold"),
            command=lambda: self.app.show_view("enroll"),
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            actions,
            text="3. Save Windows Password",
            height=38,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(13, "bold"),
            command=lambda: self.app.show_view("security"),
        ).pack(side="left")

    def refresh_diagnostics(self):
        self.refresh_btn.configure(state="disabled", text="Checking...")

        def _worker():
            report = run_preflight_diagnostics(base_dir=BASE_DIR)
            try:
                if self.winfo_exists():
                    self.after(0, lambda: self._apply_report(report))
            except RuntimeError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def check_updates_async(self, silent: bool = False):
        """Check GitHub Releases in background for any version newer than local VERSION."""
        if not silent:
            self.update_btn.configure(state="disabled", text="Checking...")

        def _worker():
            from enrollment_app.app_updater import check_for_app_update
            res = check_for_app_update()

            def _ui():
                self.update_btn.configure(state="normal")
                if res.ok and res.update_available:
                    self._pending_update = res
                    btn_txt = f"Update v{res.latest_version}*" if res.same_version_update else f"Install v{res.latest_version}"
                    banner_txt = (
                        f"Updated build available for v{res.latest_version}. Click Update to install in-place."
                        if res.same_version_update
                        else f"Update available: v{res.latest_version} (installed v{res.current_version}). Click Install to update."
                    )
                    self.update_btn.configure(
                        text=btn_txt,
                        fg_color=PALETTE["accent"],
                        hover_color=PALETTE["accent_hover"],
                    )
                    self.banner_sub.configure(
                        text=banner_txt,
                        text_color=PALETTE["accent"],
                    )
                elif not silent:
                    msg = f"Up to date (v{res.current_version})" if res.ok else "Update check offline"
                    self.update_btn.configure(text=msg, fg_color=PALETTE["bg_card_alt"])
                    if res.error:
                        self.banner_sub.configure(text=res.error, text_color=PALETTE["warning"])
                else:
                    self.update_btn.configure(text="Check Updates", fg_color=PALETTE["bg_card_alt"])

            try:
                if self.winfo_exists():
                    self.after(0, _ui)
            except RuntimeError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_update_clicked(self):
        if self._pending_update and self._pending_update.update_available:
            res = self._pending_update
            self.update_btn.configure(state="disabled", text="Downloading...")

            def _worker():
                from enrollment_app.app_updater import download_and_launch_update
                ok, msg = download_and_launch_update(res, target_dir=BASE_DIR)

                def _ui():
                    self.update_btn.configure(
                        state="normal",
                        text=f"Install v{res.latest_version}" if not ok else "Updating...",
                    )
                    self.banner_sub.configure(
                        text=msg,
                        text_color=PALETTE["success"] if ok else PALETTE["warning"],
                    )

                try:
                    if self.winfo_exists():
                        self.after(0, _ui)
                except RuntimeError:
                    pass

            threading.Thread(target=_worker, daemon=True).start()
        else:
            self.check_updates_async(silent=False)

    def _update_mic_banner(self):
        from enrollment_app.mic_config import load_mic_profile
        saved = load_mic_profile()
        if saved and saved.device_label:
            tag = "Verified" if saved.tested_ok else "Saved"
            self.mic_summary_label.configure(
                text=f"Active Microphone ({tag}): {saved.device_label} ({saved.sample_rate} Hz)",
                text_color=PALETTE["success"] if saved.tested_ok else PALETTE["text_secondary"],
            )
        elif self.app.device_names:
            self.mic_summary_label.configure(text=f"Active Microphone (Default): {self.app.device_names[0]}")

    def _apply_report(self, report: DiagnosticsReport):
        self.refresh_btn.configure(state="normal", text="Refresh Checks")
        self._update_mic_banner()
        if report.ready_for_lockscreen:
            self.banner.configure(border_color=PALETTE["success"])
            self.banner_title.configure(text="Ready for Windows 11 Lock Screen (Win + L)", text_color=PALETTE["success"])
            self.banner_sub.configure(text="All biometric models, service IPC, DPAPI vault, and LogonUI tile checks passed.")
            self.app.set_global_status("Lock Screen Ready", True)
        else:
            self.banner.configure(border_color=PALETTE["warning"])
            self.banner_title.configure(text="Setup Steps Remaining", text_color=PALETTE["warning"])
            self.banner_sub.configure(text="Complete any items marked ACTION below using the sidebar steps.")
            self.app.set_global_status("Setup Incomplete", False)

        for item in report.items:
            widgets = self._row_widgets.get(item.key)
            if not widgets:
                continue
            _, badge_lbl, detail_lbl = widgets
            if item.ok:
                badge_lbl.configure(text="READY", fg_color=PALETTE["success_soft"], text_color=PALETTE["success"])
            else:
                badge_lbl.configure(text="ACTION", fg_color=PALETTE["warning_soft"], text_color=PALETTE["warning"])
            detail_lbl.configure(text=item.detail)


class PlaceholderView(ctk.CTkFrame):
    """Graceful view container when optional phase modules are not yet loaded."""

    def __init__(self, master, title: str, subtitle: str):
        super().__init__(master, fg_color="transparent")
        card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        card.pack(fill="both", expand=True, padx=4, pady=4)
        ctk.CTkLabel(card, text=title, font=font(20, "bold"), text_color=PALETTE["text_primary"]).pack(pady=(60, 8))
        ctk.CTkLabel(card, text=subtitle, font=font(13), text_color=PALETTE["text_secondary"], wraplength=480).pack(pady=(0, 20))


class EnrollmentApp(ctk.CTk):
    """Unified Windows 11 Fluent Desktop Application for Voice Authentication."""

    def __init__(self, start_minimized: bool = False, enable_tray: bool = True):
        super().__init__()
        self.title("Voice Authentication for Windows 11")
        self.geometry("960x660")
        self.minsize(880, 600)
        self.configure(fg_color=PALETTE["bg_window"])

        from enrollment_app.mic_config import resolve_preferred_device_index
        self.device_names, self.device_indices = self.get_input_devices()
        self.selected_device_index: Optional[int] = resolve_preferred_device_index(self.device_names, self.device_indices)

        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._views: Dict[str, ctk.CTkFrame] = {}
        self._active_key: Optional[str] = None
        self._tray_notified = False
        self._exiting = False
        self.tray_controller = None

        self._build_shell()
        self.show_view("overview")
        self._init_tray(enable_tray=enable_tray)

        if start_minimized and self.tray_controller is not None:
            self.withdraw()

    def _marshal_to_ui(self, fn):
        if self._exiting:
            return
        try:
            self.after(0, fn)
        except Exception:
            pass

    def _init_tray(self, enable_tray: bool = True):
        if not enable_tray:
            self.protocol("WM_DELETE_WINDOW", self.quit_application)
            return
        try:
            from enrollment_app.tray_icon import VoiceAuthTrayIcon

            tray = VoiceAuthTrayIcon(
                tooltip="VoiceAuth for Windows 11",
                on_open=lambda: self._marshal_to_ui(self.restore_from_tray),
                on_enroll=lambda: self._marshal_to_ui(lambda: self._open_tray_tab("enroll")),
                on_settings=lambda: self._marshal_to_ui(lambda: self._open_tray_tab("settings")),
                on_hide=lambda: self._marshal_to_ui(self.hide_to_tray),
                on_exit=lambda: self._marshal_to_ui(self.quit_application),
            )
            if tray.start():
                self.tray_controller = tray
                if tray.icon_registered:
                    self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
                else:
                    self.protocol("WM_DELETE_WINDOW", self.quit_application)
                return
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self.quit_application)

    def _open_tray_tab(self, tab_key: str):
        self.restore_from_tray()
        if tab_key in dict(NAV_ITEMS):
            self.show_view(tab_key)

    def hide_to_tray(self):
        """Minimize the desktop window into the Windows System Tray."""
        if self.tray_controller is None:
            self.quit_application()
            return
        self.withdraw()
        if not self._tray_notified:
            self._tray_notified = True
            self.tray_controller.show_notification(
                "VoiceAuth in System Tray",
                "VoiceAuth stays active in the tray. Click its icon to open or right-click to exit.",
            )

    def restore_from_tray(self):
        """Restore the desktop window cleanly from the Windows System Tray."""
        if self._exiting:
            return
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
            self.attributes("-topmost", True)
            self.after(120, lambda: self.attributes("-topmost", False))
        except Exception:
            pass

    def quit_application(self):
        """Shut down the tray icon and close the application completely."""
        self._exiting = True
        if self.tray_controller is not None:
            try:
                self.tray_controller.stop()
            except Exception:
                pass
            self.tray_controller = None
        super().destroy()

    def destroy(self):
        """Ensure tray resources are released whenever the window is destroyed."""
        self.quit_application()

    def get_input_devices(self) -> Tuple[List[str], List[Optional[int]]]:
        return query_input_devices()

    def _build_shell(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Navigation Sidebar
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=PALETTE["bg_sidebar"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(22, 18))
        ctk.CTkLabel(brand, text="VoiceAuth", font=font(20, "bold"), text_color=PALETTE["text_primary"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(brand, text="Windows 11 Biometric Login", font=font(11), text_color=PALETTE["text_muted"], anchor="w").pack(anchor="w")

        self.status_pill = ctk.CTkLabel(
            self.sidebar,
            text="Checking...",
            corner_radius=8,
            height=28,
            fg_color=PALETTE["bg_card_alt"],
            text_color=PALETTE["text_secondary"],
            font=font(11, "bold"),
        )
        self.status_pill.pack(fill="x", padx=16, pady=(0, 18))

        for key, label in NAV_ITEMS:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                height=38,
                anchor="w",
                corner_radius=8,
                fg_color="transparent",
                hover_color=PALETTE["bg_card_alt"],
                text_color=PALETTE["text_secondary"],
                font=font(13, "bold"),
                command=lambda k=key: self.show_view(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self._nav_buttons[key] = btn

        from enrollment_app.app_updater import get_current_version
        footer = ctk.CTkLabel(
            self.sidebar,
            text=f"v{get_current_version()}  |  100% Offline  |  DPAPI",
            font=font(11),
            text_color=PALETTE["text_muted"],
        )
        footer.pack(side="bottom", pady=16)

        # Main Content Area
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=24, pady=22)

    def set_global_status(self, text: str, ready: bool):
        if ready:
            self.status_pill.configure(text=text, fg_color=PALETTE["success_soft"], text_color=PALETTE["success"])
        else:
            self.status_pill.configure(text=text, fg_color=PALETTE["warning_soft"], text_color=PALETTE["warning"])

    def _create_view(self, key: str) -> ctk.CTkFrame:
        if key == "overview":
            return OverviewView(self.content, self)

        if key == "setup":
            try:
                from enrollment_app.setup_wizard import SetupWizardView
                return SetupWizardView(self.content, on_complete=self.refresh_overview)
            except ImportError:
                return PlaceholderView(self.content, "One-Click Setup", "Setup orchestrator module loads here.")

        if key == "enroll":
            try:
                import json
                from enrollment_app.enrollment_wizard import EnrollmentWizardView

                default_phrase = "hello welcome back"
                vp_path = os.path.join(BASE_DIR, "user_voiceprint.dat")
                if os.path.exists(vp_path):
                    try:
                        with open(vp_path, "r", encoding="utf-8") as f:
                            default_phrase = json.load(f).get("passphrase", default_phrase) or default_phrase
                    except Exception:
                        pass

                return EnrollmentWizardView(
                    self.content,
                    username=os.environ.get("USERNAME", "User"),
                    passphrase=default_phrase,
                    device_index=self.selected_device_index,
                    device_names=self.device_names,
                    device_indices=self.device_indices,
                    on_device_changed=self._handle_device_changed,
                    on_back_callback=lambda: self.show_view("overview"),
                    on_complete_callback=lambda _path: self.refresh_overview(),
                )
            except Exception as exc:
                return PlaceholderView(self.content, "Voice Enrollment", f"Unable to load Enrollment view: {exc}")

        if key == "security":
            try:
                from enrollment_app.security_view import SecurityVaultView
                return SecurityVaultView(self.content, on_saved=self.refresh_overview)
            except ImportError:
                return PlaceholderView(self.content, "DPAPI Password Vault", "Password vault view loads here.")

        if key == "settings":
            try:
                from enrollment_app.settings_view import SettingsRepairView
                return SettingsRepairView(self.content, on_changed=self.refresh_overview)
            except ImportError:
                return PlaceholderView(self.content, "Repair & Settings", "Service repair and settings controls load here.")

        return PlaceholderView(self.content, "VoiceAuth", "Unknown view.")

    def refresh_overview(self):
        overview = self._views.get("overview")
        if isinstance(overview, OverviewView):
            overview.refresh_diagnostics()

    def _handle_device_changed(self, idx: Optional[int]):
        from enrollment_app.mic_config import MicProfile, save_mic_profile
        self.selected_device_index = idx
        label = ""
        if idx in self.device_indices:
            label = self.device_names[self.device_indices.index(idx)]
        save_mic_profile(MicProfile(device_index=idx, device_label=label, tested_ok=True))
        self.refresh_overview()

    def show_view(self, key: str):
        if self._active_key and self._active_key in self._views:
            self._views[self._active_key].pack_forget()

        if key not in self._views:
            self._views[key] = self._create_view(key)

        self._views[key].pack(fill="both", expand=True)
        self._active_key = key

        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(fg_color=PALETTE["accent_soft"], text_color=PALETTE["text_primary"])
            else:
                btn.configure(fg_color="transparent", text_color=PALETTE["text_secondary"])

        if key == "overview":
            self.refresh_overview()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Voice Authentication Desktop App")
    parser.add_argument("--tab", default="overview", help="Initial navigation tab")
    parser.add_argument("--minimized", "--tray", action="store_true", dest="minimized", help="Start minimized to Windows System Tray")
    args, _ = parser.parse_known_args()

    app = EnrollmentApp(start_minimized=args.minimized)
    if args.tab in dict(NAV_ITEMS):
        app.show_view(args.tab)
    app.mainloop()
