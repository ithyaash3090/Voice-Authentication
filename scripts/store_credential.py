"""
scripts/store_credential.py - Secure DPAPI Credential Vault Setup (Issues 13 & 34)
Provides both an importable silent GUI API (`store_windows_credential`) and CLI fallback
to encrypt the user's Windows password into service/vault.dat using Windows DPAPI.
"""

from __future__ import annotations

import getpass
import json
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def detect_default_username(base_dir: str = BASE_DIR) -> str:
    """Detect enrolled username from user_voiceprint.dat or Windows environment."""
    default_user = os.environ.get("USERNAME", "user")
    profile_path = os.path.join(base_dir, "user_voiceprint.dat")
    if os.path.exists(profile_path):
        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("username", default_user) or default_user
        except Exception:
            pass
    return default_user


def is_vault_configured(base_dir: str = BASE_DIR) -> bool:
    """Return True if encrypted service/vault.dat exists and is non-empty."""
    vault_path = os.path.join(base_dir, "service", "vault.dat")
    return os.path.isfile(vault_path) and os.path.getsize(vault_path) > 32


def store_windows_credential(
    username: str,
    password: str,
    base_dir: str = BASE_DIR,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """Encrypt and save Windows logon credentials into service/vault.dat silently."""
    clean_user = (username or "").strip()
    if not clean_user:
        return False, "Windows username cannot be empty."
    if not password:
        return False, "Windows password cannot be empty."

    service_dir = os.path.join(base_dir, "service")
    runner_exe = os.path.join(service_dir, "VaultTestRunner.exe")
    if not os.path.exists(runner_exe):
        return False, f"DPAPI vault helper not found at {runner_exe}. Run One-Click Setup first."

    kwargs = {"capture_output": True, "text": True, "cwd": service_dir, "timeout": 20}
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW

    res = runner([runner_exe, "store", clean_user, password], **kwargs)
    if res.returncode == 0 and "SUCCESS" in (res.stdout or ""):
        return True, f"Credentials for '{clean_user}' encrypted with Windows DPAPI."
    detail = (res.stderr or res.stdout or "DPAPI vault encryption failed.").strip()
    return False, detail


def main():
    print("=" * 65)
    print("WINDOWS VOICE AUTHENTICATION - DPAPI VAULT ENROLLMENT")
    print("=" * 65)

    default_user = detect_default_username()
    print(f"Enrolled Voice User: {default_user}")
    confirm_user = input(f"Enter Windows account username [{default_user}]: ").strip()
    username = confirm_user if confirm_user else default_user

    print("\nNote: Your password is encrypted with Windows DPAPI (CryptProtectData)")
    print("using machine-level hardware entropy. It is NEVER stored in plaintext.")
    password = getpass.getpass(f"Enter Windows password for '{username}': ")
    if not password:
        print("[ERROR] Password cannot be empty.")
        sys.exit(1)

    confirm_pass = getpass.getpass("Confirm Windows password: ")
    if password != confirm_pass:
        print("[ERROR] Passwords do not match.")
        sys.exit(1)

    ok, msg = store_windows_credential(username, password)
    if ok:
        print(f"\n[SUCCESS] {msg}")
        sys.exit(0)
    print(f"[ERROR] {msg}")
    sys.exit(1)


if __name__ == "__main__":
    main()
