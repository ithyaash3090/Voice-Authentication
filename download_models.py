"""
download_models.py - Embedded Offline AI Model Manager & Progress Streamer (Issues 16 & 30)
Pulls quantized offline neural weights (ECAPA-TDNN ONNX and Vosk ASR) into models/.
Provides both CLI (`python download_models.py [--check] [--force]`) and an importable
thread-safe `ModelDownloadManager` streaming percentage, MB transferred, and SHA256 status.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import threading
from dataclasses import dataclass
from typing import Callable, Dict, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core_engine.models.download_models import MODELS, download_model, get_models_dir


@dataclass
class ModelProgress:
    """Progress event emitted by ModelDownloadManager for GUI consumption."""

    model_name: str
    status: str  # checking | cached | downloading | extracting | verifying | ready | error
    percent: float
    downloaded_mb: float
    total_mb: float
    message: str
    sha256: str = ""


ModelProgressCallback = Callable[[ModelProgress], None]


def compute_sha256(file_path: str) -> str:
    """Compute SHA256 hex digest of a file cleanly."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_models_installed(models_dir: Optional[str] = None, quiet: bool = False) -> bool:
    """Verify all required offline models exist and meet size constraints."""
    target_dir = models_dir or get_models_dir()
    if not quiet:
        print("=" * 60)
        print("OFFLINE MODEL INTEGRITY STATUS")
        print(f"Directory: {target_dir}")
        print("=" * 60)

    all_ok = True
    for name, info in MODELS.items():
        path = os.path.join(target_dir, name)
        if not os.path.exists(path):
            if not quiet:
                print(f"  [MISSING] {name} ({info['description']})")
            all_ok = False
            continue

        if info["is_zip"]:
            file_count = len(os.listdir(path)) if os.path.isdir(path) else 0
            is_valid = file_count >= 3
            status = "PASS" if is_valid else "CORRUPT"
            if not quiet:
                print(f"  [{status}]    {name} (Directory with {file_count} subfiles)")
            if not is_valid:
                all_ok = False
        else:
            size_bytes = os.path.getsize(path)
            is_valid = size_bytes >= info["expected_min_bytes"]
            status = "PASS" if is_valid else "UNDERSIZED"
            size_mb = size_bytes / (1024 * 1024)
            if not quiet:
                print(f"  [{status}]    {name} ({size_mb:.2f} MB)")
            if not is_valid:
                all_ok = False

    if not quiet:
        print("=" * 60)
    return all_ok


class ModelDownloadManager:
    """Thread-safe model downloader and SHA256 verifier for embedded GUI progress."""

    def __init__(self, models_dir: Optional[str] = None):
        self.models_dir = models_dir or get_models_dir()
        self._lock = threading.Lock()

    def ensure_models_ready(
        self,
        progress_cb: Optional[ModelProgressCallback] = None,
        force: bool = False,
        cancel_event: Optional[threading.Event] = None,
    ) -> tuple[bool, Dict[str, str]]:
        """Download any missing models, verify SHA256/integrity, and stream overall progress."""
        hashes: Dict[str, str] = {}
        model_names = list(MODELS.keys())
        total_models = max(1, len(model_names))

        with self._lock:
            for idx, model_name in enumerate(model_names):
                if cancel_event and cancel_event.is_set():
                    if progress_cb:
                        progress_cb(
                            ModelProgress(
                                model_name=model_name,
                                status="error",
                                percent=(idx / total_models) * 100.0,
                                downloaded_mb=0.0,
                                total_mb=0.0,
                                message="Model download cancelled.",
                            )
                        )
                    return False, hashes

                def _inner_cb(name: str, status: str, pct: float, dl_mb: float, tot_mb: float, base_idx=idx):
                    if not progress_cb:
                        return
                    overall = ((base_idx + (pct / 100.0)) / total_models) * 100.0
                    label = {
                        "cached": f"Verified cached {name}",
                        "downloading": f"Downloading {name} ({dl_mb:.1f} / {tot_mb:.1f} MB)" if tot_mb > 0 else f"Downloading {name}...",
                        "extracting": f"Extracting {name}...",
                        "ready": f"Prepared {name}",
                    }.get(status, f"Checking {name}...")
                    progress_cb(
                        ModelProgress(
                            model_name=name,
                            status=status,
                            percent=overall,
                            downloaded_mb=dl_mb,
                            total_mb=tot_mb,
                            message=label,
                        )
                    )

                try:
                    target_path = download_model(
                        model_name,
                        force=force,
                        progress_cb=_inner_cb,
                        models_dir=self.models_dir,
                    )
                    if os.path.isfile(target_path):
                        digest = compute_sha256(target_path)
                        hashes[model_name] = digest
                    else:
                        hashes[model_name] = "directory-verified"

                    if progress_cb:
                        progress_cb(
                            ModelProgress(
                                model_name=model_name,
                                status="verifying",
                                percent=((idx + 1) / total_models) * 100.0,
                                downloaded_mb=0.0,
                                total_mb=0.0,
                                message=f"Verified {model_name}",
                                sha256=hashes[model_name],
                            )
                        )
                except Exception as exc:
                    if progress_cb:
                        progress_cb(
                            ModelProgress(
                                model_name=model_name,
                                status="error",
                                percent=(idx / total_models) * 100.0,
                                downloaded_mb=0.0,
                                total_mb=0.0,
                                message=f"Failed preparing {model_name}: {exc}",
                            )
                        )
                    return False, hashes

        ok = verify_models_installed(models_dir=self.models_dir, quiet=True)
        return ok, hashes


def ensure_models_ready(
    progress_cb: Optional[ModelProgressCallback] = None,
    force: bool = False,
    models_dir: Optional[str] = None,
) -> tuple[bool, Dict[str, str]]:
    """Convenience wrapper around ModelDownloadManager.ensure_models_ready."""
    return ModelDownloadManager(models_dir=models_dir).ensure_models_ready(progress_cb=progress_cb, force=force)


def main():
    parser = argparse.ArgumentParser(description="Download and verify offline biometric models.")
    parser.add_argument("--check", action="store_true", help="Check model presence without downloading")
    parser.add_argument("--force", action="store_true", help="Force redownload even if present")
    args = parser.parse_args()

    if args.check:
        ok = verify_models_installed()
        sys.exit(0 if ok else 1)

    print("Preparing offline models for Windows 11 Voice Authentication...")
    ok, _ = ensure_models_ready(
        progress_cb=lambda p: print(f"  [{p.percent:5.1f}%] {p.message}"),
        force=args.force,
    )
    verify_models_installed()
    if ok:
        print("\nAll offline models are ready for deployment.")
    else:
        print("\nSome models failed verification.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
