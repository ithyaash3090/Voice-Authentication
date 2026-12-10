"""
enrollment_app/security_view.py - GUI DPAPI Windows Password Vault Setup (Issue 34)
Allows users to encrypt and verify their Windows logon password inside the desktop app
without opening a terminal or using CLI getpass prompts.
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

from enrollment_app.theme import PALETTE, font
from scripts.store_credential import (
    detect_default_username,
    is_vault_configured,
    store_windows_credential,
)


def validate_vault_inputs(
    username: str,
    password: str,
    confirm: str,
    credential_type: str = "password",
) -> tuple[bool, str]:
    """Validate username and matching password or Windows Hello PIN fields before DPAPI encryption."""
    if not (username or "").strip():
        return False, "Please enter your Windows account username."
    is_pin = str(credential_type or "password").strip().lower() == "pin"
    if not password:
        return False, "Please enter your Windows Hello PIN." if is_pin else "Please enter your Windows account password."
    if is_pin and len(password.strip()) < 4:
        return False, "Windows Hello PIN must be at least 4 characters."
    if password != confirm:
        return False, "PIN and confirmation do not match." if is_pin else "Password and confirmation do not match."
    return True, "Valid"


class SecurityVaultView(ctk.CTkFrame):
    """Desktop GUI tab for DPAPI hardware-bound credential storage."""

    def __init__(
        self,
        master,
        on_saved: Optional[Callable[[], None]] = None,
        on_next: Optional[Callable[[], None]] = None,
    ):
        super().__init__(master, fg_color="transparent")
        self.on_saved = on_saved
        self.on_next = on_next
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="DPAPI Windows Password Vault",
            font=font(22, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            self,
            text="Required so Windows 11 LogonUI can unlock your desktop after voice authentication succeeds.",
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

        vault_ok = is_vault_configured(BASE_DIR)
        status_text = (
            "Vault Status: Encrypted credential (service/vault.dat) is saved."
            if vault_ok
            else "Vault Status: Not configured yet. Save your Windows password below."
        )
        self.vault_badge = ctk.CTkLabel(
            card,
            text=status_text,
            font=font(12, "bold"),
            text_color=PALETTE["success"] if vault_ok else PALETTE["warning"],
            anchor="w",
        )
        self.vault_badge.pack(fill="x", padx=22, pady=(18, 14))

        ctk.CTkLabel(card, text="Credential Type", font=font(13, "bold"), text_color=PALETTE["text_primary"], anchor="w").pack(fill="x", padx=22)
        self.cred_type_seg = ctk.CTkSegmentedButton(
            card,
            values=["Windows Password", "Windows Hello PIN"],
            font=font(12, "bold"),
            command=self._on_cred_type_changed,
        )
        self.cred_type_seg.set("Windows Password")
        self.cred_type_seg.pack(fill="x", padx=22, pady=(4, 14))

        ctk.CTkLabel(card, text="Windows Username", font=font(13, "bold"), text_color=PALETTE["text_primary"], anchor="w").pack(fill="x", padx=22)
        self.username_entry = ctk.CTkEntry(card, height=38, font=font(13))
        self.username_entry.insert(0, detect_default_username(BASE_DIR))
        self.username_entry.pack(fill="x", padx=22, pady=(4, 14))

        self.pass_label = ctk.CTkLabel(card, text="Windows / Microsoft Account Password", font=font(13, "bold"), text_color=PALETTE["text_primary"], anchor="w")
        self.pass_label.pack(fill="x", padx=22)
        self.pass_entry = ctk.CTkEntry(card, height=38, show="*", font=font(13), placeholder_text="Enter your Windows / Microsoft Account password")
        self.pass_entry.pack(fill="x", padx=22, pady=(4, 14))

        self.confirm_label = ctk.CTkLabel(card, text="Confirm Windows Password", font=font(13, "bold"), text_color=PALETTE["text_primary"], anchor="w")
        self.confirm_label.pack(fill="x", padx=22)
        self.confirm_entry = ctk.CTkEntry(card, height=38, show="*", font=font(13), placeholder_text="Re-enter your Windows login password")
        self.confirm_entry.pack(fill="x", padx=22, pady=(4, 10))

        self.show_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card,
            text="Show password characters",
            variable=self.show_var,
            font=font(12),
            command=self._toggle_mask,
        ).pack(anchor="w", padx=22, pady=(2, 16))

        self.feedback_label = ctk.CTkLabel(
            card,
            text="Encrypted locally via Windows CryptProtectData (DPAPI). Never stored in plaintext.",
            font=font(12),
            text_color=PALETTE["text_muted"],
            anchor="w",
        )
        self.feedback_label.pack(fill="x", padx=22, pady=(0, 14))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(0, 20))

        self.save_btn = ctk.CTkButton(
            btn_row,
            text="Encrypt & Save to DPAPI Vault",
            height=40,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            font=font(13, "bold"),
            command=self._on_save,
        )
        self.save_btn.pack(side="left")

        self.next_btn = ctk.CTkButton(
            btn_row,
            text="Next: Finish & Overview ->",
            height=40,
            fg_color=PALETTE["success"],
            hover_color="#18883C",
            font=font(13, "bold"),
            command=self._on_next_clicked,
        )

    def _on_next_clicked(self):
        if self.on_next:
            self.on_next()

    def _cred_mode(self) -> str:
        return "pin" if self.cred_type_seg.get() == "Windows Hello PIN" else "password"

    def _on_cred_type_changed(self, value: str):
        if value == "Windows Hello PIN":
            self.pass_label.configure(text="Windows Hello PIN (4+ digits or alphanumeric)")
            self.confirm_label.configure(text="Confirm Windows Hello PIN")
            self.pass_entry.configure(placeholder_text="Enter your Windows Hello PIN")
            self.confirm_entry.configure(placeholder_text="Re-enter your Windows Hello PIN")
            self.feedback_label.configure(
                text="PIN mode saves your PIN in DPAPI. Note: Windows LSA may require your account password on Microsoft Account logins.",
                text_color=PALETTE["text_muted"],
            )
        else:
            self.pass_label.configure(text="Windows / Microsoft Account Password")
            self.confirm_label.configure(text="Confirm Windows Password")
            self.pass_entry.configure(placeholder_text="Enter your Windows / Microsoft Account password")
            self.confirm_entry.configure(placeholder_text="Re-enter your Windows login password")
            self.feedback_label.configure(
                text="Encrypted locally via Windows CryptProtectData (DPAPI). Never stored in plaintext.",
                text_color=PALETTE["text_muted"],
            )

    def _toggle_mask(self):
        ch = "" if self.show_var.get() else "*"
        self.pass_entry.configure(show=ch)
        self.confirm_entry.configure(show=ch)

    def _on_save(self):
        username = self.username_entry.get()
        password = self.pass_entry.get()
        confirm = self.confirm_entry.get()
        cred_mode = self._cred_mode()

        valid, msg = validate_vault_inputs(username, password, confirm, credential_type=cred_mode)
        if not valid:
            self.feedback_label.configure(text=msg, text_color=PALETTE["danger"])
            return

        self.save_btn.configure(state="disabled", text="Encrypting...")

        def _worker():
            ok, res_msg = store_windows_credential(
                username,
                password,
                base_dir=BASE_DIR,
                verify_password=(cred_mode == "password"),
            )

            def _ui():
                self.save_btn.configure(state="normal", text="Encrypt & Save to DPAPI Vault")
                if ok:
                    self.pass_entry.delete(0, "end")
                    self.confirm_entry.delete(0, "end")
                    self.vault_badge.configure(
                        text="Vault Status: Encrypted credential (service/vault.dat) is saved.",
                        text_color=PALETTE["success"],
                    )
                    self.feedback_label.configure(text=res_msg, text_color=PALETTE["success"])
                    if self.on_next and not self.next_btn.winfo_manager():
                        self.next_btn.pack(side="right")
                    if self.on_saved:
                        self.on_saved()
                else:
                    lower_err = (res_msg or "").lower()
                    if ("denied" in lower_err or "permission" in lower_err):
                        from scripts.silent_setup import is_admin, relaunch_elevated
                        app_entry = os.path.join(BASE_DIR, "enrollment_app", "app.py")
                        if not is_admin() and relaunch_elevated(app_entry, "--tab security"):
                            self.feedback_label.configure(
                                text="Access denied in standard mode — opened Administrator Password Vault window.",
                                text_color=PALETTE["accent"],
                            )
                            return
                    self.feedback_label.configure(text=res_msg, text_color=PALETTE["danger"])

            self.after(0, _ui)

        threading.Thread(target=_worker, daemon=True).start()
