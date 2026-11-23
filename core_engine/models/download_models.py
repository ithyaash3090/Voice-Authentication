"""
Automated Model Downloader for Offline Voice Authentication.
Downloads pretrained quantized ONNX models into the models/ directory.
"""

from __future__ import annotations

import os
import sys
import time
import urllib.request
import logging

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s")
logger = logging.getLogger("ModelDownloader")

MODELS = {
    "ecapa_tdnn.onnx": {
        "url": "https://huggingface.co/kenrunio/transcriber-speaker-onnx/resolve/main/ecapa-any-length.onnx",
        "description": "Pretrained ECAPA-TDNN Speaker Embedding Model (192-dim)",
        "expected_min_bytes": 80_000_000,
    }
}


def get_models_dir() -> str:
    """Locate the models directory at the repository root."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)
    return models_dir


def download_model(model_name: str = "ecapa_tdnn.onnx", force: bool = False) -> str:
    """Download a model file if not already present."""
    if model_name not in MODELS:
        raise ValueError(f"Unknown model name: {model_name}. Available: {list(MODELS.keys())}")

    models_dir = get_models_dir()
    target_path = os.path.join(models_dir, model_name)

    info = MODELS[model_name]
    if not force and os.path.exists(target_path) and os.path.getsize(target_path) >= info["expected_min_bytes"]:
        logger.info(f"Model '{model_name}' already exists at {target_path} ({os.path.getsize(target_path)} bytes).")
        return target_path

    url = info["url"]
    logger.info(f"Downloading {info['description']} from {url}...")
    t0 = time.time()

    def progress_callback(block_num, block_size, total_size):
        if total_size > 0:
            percent = (block_num * block_size) / total_size * 100
            sys.stdout.write(f"\rDownloading {model_name}: {percent:.1f}% ({block_num * block_size // 1024} KB)")
            sys.stdout.flush()

    urllib.request.urlretrieve(url, target_path, reporthook=progress_callback)
    sys.stdout.write("\n")
    logger.info(f"Successfully downloaded {model_name} in {time.time() - t0:.2f}s ({os.path.getsize(target_path)} bytes).")
    return target_path


if __name__ == "__main__":
    download_model("ecapa_tdnn.onnx")
