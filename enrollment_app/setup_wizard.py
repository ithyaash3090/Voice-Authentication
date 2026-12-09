"""
enrollment_app/setup_wizard.py - In-App One-Click Setup & Auto-Elevation Orchestrator (Issue 33)
Combines offline model download/verification and silent Windows Service + Lock Screen provider
registration inside one GUI tab with live progress and automatic UAC elevation when needed.
"""

from __future__ import annotations

import os
import sys
import threading
from typing import Callable, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import customtkinter as ctk

from download_models import ModelDownloadManager, ModelProgress
from enrollment_app.theme import PALETTE, font
from scripts.silent_setup import (
    SetupProgress,
    is_admin,
    relaunch_elevated,
    run_full_silent_setup,
)


def execute_inapp_setup_pipeline(
    base_dir: str = BASE_DIR,
    on_progress: Optional[Callable[[float, str, bool], None]] = None,
    force_models: bool = False,
    model_manager: Optional[ModelDownloadManager] = None,
    setup_runner=run_full_silent_setup,
) -> tuple[bool, str]:
    """Run model preparation (0-45%) and silent service/provider install (45-100%)."""
    mgr = model_manager or ModelDownloadManager(models_dir=os.path.join(base_dir, "models"))

    def _model_cb(p: ModelProgress):
        if on_progress:
            overall = (p.percent / 100.0) * 45.0
            on_progress(overall, p.message, p.status == "error")

    ok_models, _ = mgr.ensure_models_ready(progress_cb=_model_cb, force=force_models)
    if not ok_models:
        return False, "Offline AI model preparation failed."

    def _svc_cb(p: SetupProgress):
        if on_progress:
            overall = 45.0 + (p.percent / 100.0) * 55.0
            on_progress(overall, p.message, p.is_error)

    ok_svc, msg_svc = setup_runner(base_dir=base_dir, progress_cb=_svc_cb)
    if not ok_svc:
        return False, msg_svc

    if on_progress:
        on_progress(100.0, "Setup complete. VoiceAuthService and Lock Screen tile are active.", False)
    return True, "Setup complete."


class SetupWizardView(ctk.CTkFrame):
    """GUI view for one-click Windows 11 setup with zero terminal popups."""

    def __init__(
        self,
        master,
        on_complete: Optional[Callable[[], None]] = None,
        on_next: Optional[Callable[[], None]] = None,
    ):
        super().__init__(master, fg_color="transparent")
        self.on_complete = on_complete
        self.on_next = on_next
        self._is_running = False
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="One-Click Windows 11 Setup",
            font=font(22, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            self,
            text="Downloads offline AI weights, installs VoiceAuthService, and enables the Lock Screen tile silently.",
            font=font(13),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 16))

        card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        card.pack(fill="both", expand=True)

        admin_ok = is_admin()
        priv_text = (
            "Administrator privileges active — ready for silent service installation."
            if admin_ok
            else "Standard user mode — clicking Install will prompt Windows UAC once to register the service."
        )
        priv_color = PALETTE["success"] if admin_ok else PALETTE["warning"]

        self.priv_label = ctk.CTkLabel(card, text=priv_text, font=font(12, "bold"), text_color=priv_color, anchor="w")
        self.priv_label.pack(fill="x", padx=20, pady=(18, 12))

        self.progress_bar = ctk.CTkProgressBar(card, height=12, progress_color=PALETTE["accent"])
        self.progress_bar.pack(fill="x", padx=20, pady=(0, 8))
        self.progress_bar.set(0.0)

        self.status_label = ctk.CTkLabel(
            card,
            text="Click 'Install & Enable Lock Screen' to begin.",
            font=font(13),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=20, pady=(0, 12))

        self.log_box = ctk.CTkTextbox(
            card,
            height=220,
            fg_color=PALETTE["bg_window"],
            border_width=1,
            border_color=PALETTE["border"],
            font=font(12),
            text_color=PALETTE["text_secondary"],
        )
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self.log_box.configure(state="disabled")

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 18))

        self.install_btn = ctk.CTkButton(
            btn_row,
            text="Install & Enable Lock Screen",
            height=40,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=font(13, "bold"),
            command=self._on_start_clicked,
        )
        self.install_btn.pack(side="left")

        self.next_btn = ctk.CTkButton(
            btn_row,
            text="Next: Enroll Voice ->",
            height=40,
            fg_color=PALETTE["success"],
            hover_color="#18883C",
            font=font(13, "bold"),
            command=self._on_next_clicked,
        )

    def _on_next_clicked(self):
        if self.on_next:
            self.on_next()

    def _append_log(self, line: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", line + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _on_start_clicked(self):
        if self._is_running:
            return

        if not is_admin():
            app_entry = os.path.join(BASE_DIR, "enrollment_app", "app.py")
            self._append_log("[UAC] Requesting Windows Administrator elevation...")
            if relaunch_elevated(app_entry, "--tab setup"):
                self.status_label.configure(text="Elevated setup window launched. You may close this window.")
            else:
                self._append_log("[WARN] UAC prompt was cancelled.")
                self.status_label.configure(text="Administrator permission is required to register VoiceAuthService.", text_color=PALETTE["warning"])
            return

        self._is_running = True
        self.install_btn.configure(state="disabled", text="Installing...")
        self.progress_bar.set(0.02)

        def _progress(pct: float, msg: str, is_err: bool):
            def _ui():
                self.progress_bar.set(max(0.0, min(1.0, pct / 100.0)))
                self.status_label.configure(
                    text=msg,
                    text_color=PALETTE["danger"] if is_err else PALETTE["text_primary"],
                )
                self._append_log(f"[{pct:5.1f}%] {msg}")
            self.after(0, _ui)

        def _worker():
            ok, msg = execute_inapp_setup_pipeline(base_dir=BASE_DIR, on_progress=_progress)

            def _done():
                self._is_running = False
                self.install_btn.configure(state="normal", text="Re-run Setup")
                if ok:
                    self.status_label.configure(text=msg, text_color=PALETTE["success"])
                    if self.on_next and not self.next_btn.winfo_manager():
                        self.next_btn.pack(side="right")
                    if self.on_complete:
                        self.on_complete()
                else:
                    self.status_label.configure(text=msg, text_color=PALETTE["danger"])

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()
