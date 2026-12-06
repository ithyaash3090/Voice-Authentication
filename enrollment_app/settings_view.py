"""
enrollment_app/settings_view.py - Repair, Lock Screen Toggle & Diagnostics View (Issue 46)
Replaces the placeholder Repair & Settings tab with working GUI controls for restarting
VoiceAuthService, enabling/disabling the Windows 11 Lock Screen tile, and running live probes.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from typing import Callable, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import customtkinter as ctk

from enrollment_app.theme import PALETTE, font
from scripts.lockscreen_diagnostics import run_preflight_diagnostics
from scripts.silent_setup import (
    is_admin,
    register_provider_silent,
    relaunch_elevated,
    restart_service_silent,
    run_silent,
    unregister_provider_silent,
)


def clean_uninstall(
    base_dir: str = BASE_DIR,
    remove_user_data: bool = False,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Cleanly unregister Lock Screen provider, stop/delete VoiceAuthService, and optionally clear local data."""
    steps: list[str] = []
    unreg_ok, unreg_msg = unregister_provider_silent(base_dir=base_dir, runner=runner)
    steps.append(f"Lock Screen Provider: {unreg_msg}")

    stop_res = run_silent(["sc", "stop", "VoiceAuthService"], runner=runner)
    del_res = run_silent(["sc", "delete", "VoiceAuthService"], runner=runner)
    stop_rc, stop_err = stop_res.returncode, (stop_res.stderr or "").strip()
    del_rc, del_err = del_res.returncode, (del_res.stderr or "").strip()
    if del_rc == 0:
        steps.append("VoiceAuthService: stopped and removed from Windows Services.")
    elif stop_rc == 0:
        steps.append(f"VoiceAuthService: stopped (delete notice: {del_err or 'not installed'}).")
    else:
        steps.append(f"VoiceAuthService: {del_err or stop_err or 'not registered'}.")

    if remove_user_data:
        for rel_path in ("user_voiceprint.dat", os.path.join("service", "vault.dat")):
            target = os.path.join(base_dir, rel_path)
            if os.path.exists(target):
                try:
                    os.remove(target)
                    steps.append(f"Removed {rel_path}")
                except OSError as exc:
                    steps.append(f"Could not remove {rel_path}: {exc}")

    return unreg_ok or del_rc == 0, "\n".join(steps)


def execute_repair_action(action: str, base_dir: str = BASE_DIR) -> tuple[bool, str]:
    """Dispatch a silent repair, Lock Screen toggle, or clean uninstall action."""
    if action == "restart_service":
        return restart_service_silent(base_dir=base_dir)
    if action == "enable_lockscreen":
        return register_provider_silent(base_dir=base_dir)
    if action == "disable_lockscreen":
        return unregister_provider_silent(base_dir=base_dir)
    if action == "clean_uninstall":
        return clean_uninstall(base_dir=base_dir)
    if action == "diagnostics":
        report = run_preflight_diagnostics(base_dir=base_dir)
        lines = [f"{i.label}: {i.status_code} - {i.detail}" for i in report.items]
        summary = "READY for Win + L" if report.ready_for_lockscreen else "Action needed on marked items"
        return report.ready_for_lockscreen, summary + "\n" + "\n".join(lines)
    if action == "check_updates":
        from enrollment_app.app_updater import check_for_app_update
        res = check_for_app_update(base_dir=base_dir)
        if not res.ok:
            return False, f"Update check unavailable: {res.error}"
        if res.update_available:
            kind = "Updated build available" if res.same_version_update else "Update available"
            return True, f"{kind}: v{res.latest_version} (current v{res.current_version})\nAsset: {res.installer_name}\n{res.release_notes}"
        return True, f"Up to date — running latest release v{res.current_version}."
    if action == "install_update":
        from enrollment_app.app_updater import check_for_app_update, download_and_launch_update
        res = check_for_app_update(base_dir=base_dir)
        if not res.ok:
            return False, f"Update check unavailable: {res.error}"
        return download_and_launch_update(res, target_dir=base_dir, force=True)
    return False, f"Unknown repair action: {action}"


class SettingsRepairView(ctk.CTkFrame):
    """Unified GUI panel for service repair, Lock Screen toggle, and live diagnostics."""

    def __init__(self, master, on_changed: Optional[Callable[[], None]] = None):
        super().__init__(master, fg_color="transparent")
        self.on_changed = on_changed
        self._busy = False
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="Repair & Lock Screen Settings",
            font=font(22, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            self,
            text="Restart the background voice service, toggle the Windows 11 Lock Screen tile, or inspect live diagnostics.",
            font=font(13),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 16))

        controls_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        controls_card.pack(fill="x", pady=(0, 14))

        admin_note = (
            "Administrator privileges active — service & Lock Screen controls ready."
            if is_admin()
            else "Standard user mode — service/Lock Screen changes will prompt UAC once."
        )
        ctk.CTkLabel(
            controls_card,
            text=admin_note,
            font=font(12, "bold"),
            text_color=PALETTE["success"] if is_admin() else PALETTE["warning"],
            anchor="w",
        ).pack(fill="x", padx=20, pady=(14, 6))

        from enrollment_app.mic_config import load_mic_profile
        saved_mic = load_mic_profile()
        mic_text = (
            f"Saved Microphone: {saved_mic.device_label}"
            if saved_mic and saved_mic.device_label
            else "Saved Microphone: System default (verify in Enroll Voice tab)"
        )
        self.mic_banner_label = ctk.CTkLabel(
            controls_card,
            text=mic_text,
            font=font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.mic_banner_label.pack(fill="x", padx=20, pady=(0, 12))

        btn_row = ctk.CTkFrame(controls_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 8))

        self.restart_btn = ctk.CTkButton(
            btn_row,
            text="Restart Service",
            width=140,
            height=36,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=font(12, "bold"),
            command=lambda: self._run_action("restart_service", needs_admin=True),
        )
        self.restart_btn.pack(side="left", padx=(0, 8))

        self.enable_btn = ctk.CTkButton(
            btn_row,
            text="Enable Lock Screen Tile",
            width=180,
            height=36,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=lambda: self._run_action("enable_lockscreen", needs_admin=True),
        )
        self.enable_btn.pack(side="left", padx=(0, 8))

        self.disable_btn = ctk.CTkButton(
            btn_row,
            text="Disable Lock Screen Tile",
            width=180,
            height=36,
            fg_color=PALETTE["danger_soft"],
            hover_color=PALETTE["danger"],
            text_color=PALETTE["text_primary"],
            font=font(12, "bold"),
            command=lambda: self._run_action("disable_lockscreen", needs_admin=True),
        )
        self.disable_btn.pack(side="left")

        btn_row_2 = ctk.CTkFrame(controls_card, fg_color="transparent")
        btn_row_2.pack(fill="x", padx=20, pady=(0, 12))

        self.diag_btn = ctk.CTkButton(
            btn_row_2,
            text="Run Diagnostics",
            width=150,
            height=36,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=lambda: self._run_action("diagnostics", needs_admin=False),
        )
        self.diag_btn.pack(side="left", padx=(0, 8))

        self.uninstall_btn = ctk.CTkButton(
            btn_row_2,
            text="Clean Uninstall",
            width=150,
            height=36,
            fg_color=PALETTE["danger_soft"],
            hover_color=PALETTE["danger"],
            text_color=PALETTE["text_primary"],
            font=font(12, "bold"),
            command=lambda: self._run_action("clean_uninstall", needs_admin=True),
        )
        self.uninstall_btn.pack(side="left")

        update_row = ctk.CTkFrame(controls_card, fg_color="transparent")
        update_row.pack(fill="x", padx=20, pady=(0, 14))
        from enrollment_app.app_updater import get_current_version
        ctk.CTkLabel(
            update_row,
            text=f"Installed App Version: v{get_current_version()}",
            font=font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(side="left")

        self.install_update_btn = ctk.CTkButton(
            update_row,
            text="Download & Install Latest Update",
            height=32,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=lambda: self._run_action("install_update", needs_admin=False),
        )
        self.install_update_btn.pack(side="right", padx=(8, 0))

        self.check_update_btn = ctk.CTkButton(
            update_row,
            text="Check for Updates",
            height=32,
            fg_color=PALETTE["bg_card_alt"],
            hover_color=PALETTE["border"],
            font=font(12, "bold"),
            command=lambda: self._run_action("check_updates", needs_admin=False),
        )
        self.check_update_btn.pack(side="right")

        output_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        output_card.pack(fill="both", expand=True)

        self.status_label = ctk.CTkLabel(
            output_card,
            text="Select an action above to inspect or repair your Windows 11 setup.",
            font=font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=20, pady=(14, 8))

        self.output_box = ctk.CTkTextbox(
            output_card,
            height=220,
            fg_color=PALETTE["bg_window"],
            border_width=1,
            border_color=PALETTE["border"],
            font=font(12),
            text_color=PALETTE["text_secondary"],
        )
        self.output_box.pack(fill="both", expand=True, padx=20, pady=(0, 18))
        self.output_box.configure(state="disabled")

    def _set_output(self, text: str):
        self.output_box.configure(state="normal")
        self.output_box.delete("1.0", "end")
        self.output_box.insert("1.0", text)
        self.output_box.configure(state="disabled")

    def _set_buttons_state(self, state: str):
        for btn in (
            self.restart_btn,
            self.enable_btn,
            self.disable_btn,
            self.uninstall_btn,
            self.diag_btn,
            self.check_update_btn,
            self.install_update_btn,
        ):
            btn.configure(state=state)

    def _run_action(self, action: str, needs_admin: bool):
        if self._busy:
            return
        if needs_admin and not is_admin():
            app_entry = os.path.join(BASE_DIR, "enrollment_app", "app.py")
            if relaunch_elevated(app_entry, "--tab settings"):
                self.status_label.configure(
                    text="Elevated Settings window launched. Perform the action there.",
                    text_color=PALETTE["accent"],
                )
            else:
                self.status_label.configure(
                    text="Administrator permission is required for service/Lock Screen changes.",
                    text_color=PALETTE["warning"],
                )
            return

        self._busy = True
        self._set_buttons_state("disabled")
        self.status_label.configure(text="Running...", text_color=PALETTE["text_secondary"])

        def _worker():
            ok, msg = execute_repair_action(action, base_dir=BASE_DIR)

            def _ui():
                self._busy = False
                self._set_buttons_state("normal")
                first_line = msg.splitlines()[0] if msg else "Done"
                self.status_label.configure(
                    text=first_line,
                    text_color=PALETTE["success"] if ok else PALETTE["warning"],
                )
                self._set_output(msg)
                if self.on_changed:
                    self.on_changed()

            try:
                if self.winfo_exists():
                    self.after(0, _ui)
            except RuntimeError:
                pass

        threading.Thread(target=_worker, daemon=True).start()
