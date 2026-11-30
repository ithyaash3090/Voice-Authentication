"""
scripts/store_credential.py - Secure DPAPI Credential Vault Setup
Enables user to securely store their Windows password into the DPAPI vault (vault.dat)
so Windows LogonUI can automatically unlock the desktop upon voice biometric approval.
"""

import getpass
import json
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE_PATH = os.path.join(BASE_DIR, "user_voiceprint.dat")
SERVICE_DIR = os.path.join(BASE_DIR, "service")
RUNNER_EXE = os.path.join(SERVICE_DIR, "VaultTestRunner.exe")


def main():
    print("=" * 65)
    print("WINDOWS VOICE AUTHENTICATION - DPAPI VAULT ENROLLMENT")
    print("=" * 65)

    # 1. Detect enrolled username
    default_user = os.environ.get("USERNAME", "user")
    if os.path.exists(PROFILE_PATH):
        try:
            with open(PROFILE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_user = data.get("username", default_user)
        except Exception:
            pass

    print(f"Enrolled Voice User: {default_user}")
    confirm_user = input(f"Enter Windows account username [{default_user}]: ").strip()
    username = confirm_user if confirm_user else default_user

    # 2. Prompt for Windows password securely (hidden input)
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

    # 3. Store into vault using native C# DPAPI engine
    if not os.path.exists(RUNNER_EXE):
        print(f"[ERROR] {RUNNER_EXE} not found. Please compile the service first.")
        sys.exit(1)

    cmd = [RUNNER_EXE, "store", username, password]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=SERVICE_DIR)

    if res.returncode == 0 and "SUCCESS" in res.stdout:
        print("\n" + "=" * 65)
        print(f"[SUCCESS] Windows credentials for '{username}' encrypted and stored!")
        print(f"Vault location: {os.path.join(SERVICE_DIR, 'vault.dat')}")
        print("Your Windows 11 lock screen tile is now ready to unlock your desktop.")
        print("=" * 65)
    else:
        print(f"[ERROR] Failed to store credential:\n{res.stdout}\n{res.stderr}")
        sys.exit(1)


if __name__ == "__main__":
    main()
