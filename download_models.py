"""
download_models.py - Root Model Downloader and Integrity Verifier (Issue 16)
Pulls quantized offline neural weights (ECAPA-TDNN ONNX and Vosk ASR) into models/.
Usage:
    python download_models.py [--check] [--force]
"""

from __future__ import annotations

import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core_engine.models.download_models import download_model, MODELS, get_models_dir


def verify_models_installed() -> bool:
    """Verify all required offline models exist and meet size constraints."""
    models_dir = get_models_dir()
    print("=" * 60)
    print("OFFLINE MODEL INTEGRITY STATUS")
    print(f"Directory: {models_dir}")
    print("=" * 60)

    all_ok = True
    for name, info in MODELS.items():
        path = os.path.join(models_dir, name)
        exists = os.path.exists(path)

        if not exists:
            print(f"  [MISSING] {name} ({info['description']})")
            all_ok = False
            continue

        if info["is_zip"]:
            # Directory check
            file_count = len(os.listdir(path)) if os.path.isdir(path) else 0
            is_valid = file_count >= 3
            status = "PASS" if is_valid else "CORRUPT"
            print(f"  [{status}]    {name} (Directory with {file_count} subfiles)")
            if not is_valid:
                all_ok = False
        else:
            # File size check
            size_bytes = os.path.getsize(path)
            is_valid = size_bytes >= info["expected_min_bytes"]
            status = "PASS" if is_valid else "UNDERSIZED"
            size_mb = size_bytes / (1024 * 1024)
            print(f"  [{status}]    {name} ({size_mb:.2f} MB)")
            if not is_valid:
                all_ok = False

    print("=" * 60)
    return all_ok


def main():
    parser = argparse.ArgumentParser(description="Download and verify offline biometric models.")
    parser.add_argument("--check", action="store_true", help="Check model presence without downloading")
    parser.add_argument("--force", action="store_true", help="Force redownload even if present")
    args = parser.parse_args()

    if args.check:
        ok = verify_models_installed()
        sys.exit(0 if ok else 1)

    print("Preparing offline models for Windows 11 Voice Authentication...")
    for model_name in MODELS.keys():
        download_model(model_name, force=args.force)

    ok = verify_models_installed()
    if ok:
        print("\nAll offline models are ready for deployment.")
    else:
        print("\nSome models failed verification.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
