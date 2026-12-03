"""
Automated Model Downloader for Offline Voice Authentication.
Downloads pretrained models (ECAPA-TDNN ONNX and Vosk ASR) into the models/ directory.
"""

from __future__ import annotations

import logging
import os
import sys
import time
import urllib.request
import zipfile

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s")
logger = logging.getLogger("ModelDownloader")

MODELS = {
    "ecapa_tdnn.onnx": {
        "url": "https://huggingface.co/kenrunio/transcriber-speaker-onnx/resolve/main/ecapa-any-length.onnx",
        "description": "Pretrained ECAPA-TDNN Speaker Embedding Model (192-dim)",
        "expected_min_bytes": 80_000_000,
        "is_zip": False,
    },
    "vosk-model-small-en-us-0.15": {
        "url": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
        "description": "Vosk Offline Small English ASR Model",
        "expected_min_bytes": 40_000_000,
        "is_zip": True,
    },
}


def get_models_dir() -> str:
    """Locate the models directory at the repository root."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)
    return models_dir


def download_model(
    model_name: str = "ecapa_tdnn.onnx",
    force: bool = False,
    progress_cb=None,
    models_dir: str | None = None,
) -> str:
    """Download and extract a model file or directory if not already present."""
    if model_name not in MODELS:
        raise ValueError(f"Unknown model name: {model_name}. Available: {list(MODELS.keys())}")

    models_dir = models_dir or get_models_dir()
    os.makedirs(models_dir, exist_ok=True)
    target_path = os.path.join(models_dir, model_name)
    info = MODELS[model_name]

    if not force and os.path.exists(target_path):
        if info["is_zip"]:
            if os.path.isdir(target_path) and len(os.listdir(target_path)) >= 3:
                logger.info(f"Model directory '{model_name}' already exists at {target_path}.")
                if progress_cb:
                    progress_cb(model_name, "cached", 100.0, 0.0, 0.0)
                return target_path
        elif os.path.getsize(target_path) >= info["expected_min_bytes"]:
            size_mb = os.path.getsize(target_path) / (1024 * 1024)
            logger.info(f"Model file '{model_name}' already exists at {target_path} ({os.path.getsize(target_path)} bytes).")
            if progress_cb:
                progress_cb(model_name, "cached", 100.0, size_mb, size_mb)
            return target_path

    url = info["url"]
    logger.info(f"Downloading {info['description']} from {url}...")
    t0 = time.time()

    def progress_callback(block_num, block_size, total_size):
        if total_size > 0:
            downloaded = min(block_num * block_size, total_size)
            percent = (downloaded / total_size) * 100.0
            if progress_cb:
                progress_cb(
                    model_name,
                    "downloading",
                    percent,
                    downloaded / (1024 * 1024),
                    total_size / (1024 * 1024),
                )
            elif sys.stdout:
                sys.stdout.write(f"\rDownloading {model_name}: {percent:.1f}% ({downloaded // 1024} KB)")
                sys.stdout.flush()

    if info["is_zip"]:
        zip_temp = os.path.join(models_dir, f"{model_name}.zip")
        urllib.request.urlretrieve(url, zip_temp, reporthook=progress_callback)
        if not progress_cb and sys.stdout:
            sys.stdout.write("\n")
        if progress_cb:
            progress_cb(model_name, "extracting", 95.0, 0.0, 0.0)
        logger.info(f"Extracting {model_name}...")
        with zipfile.ZipFile(zip_temp, "r") as zf:
            zf.extractall(models_dir)
        if os.path.exists(zip_temp):
            os.remove(zip_temp)
    else:
        urllib.request.urlretrieve(url, target_path, reporthook=progress_callback)
        if not progress_cb and sys.stdout:
            sys.stdout.write("\n")

    if progress_cb:
        progress_cb(model_name, "ready", 100.0, 0.0, 0.0)
    logger.info(f"Successfully prepared {model_name} in {time.time() - t0:.2f}s.")
    return target_path


if __name__ == "__main__":
    download_model("ecapa_tdnn.onnx")
    download_model("vosk-model-small-en-us-0.15")
