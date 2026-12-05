"""
enrollment_app/mic_config.py - Persist Tested Working Microphone Profile (Issue 53)
Stores and restores verified microphone selection, Host API, and sample rate across
Overview, Enroll Voice, and Repair & Settings views.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "mic_config.json")


@dataclass
class MicProfile:
    device_index: Optional[int]
    device_label: str
    host_api: str = ""
    sample_rate: int = 16000
    tested_ok: bool = False


def save_mic_profile(profile: MicProfile, config_path: str = DEFAULT_CONFIG_PATH) -> str:
    """Persist tested microphone profile JSON cleanly to disk."""
    os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(asdict(profile), f, indent=2)
    return config_path


def load_mic_profile(config_path: str = DEFAULT_CONFIG_PATH) -> Optional[MicProfile]:
    """Load persisted microphone profile if present and valid."""
    if not os.path.isfile(config_path):
        return None
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return MicProfile(
            device_index=data.get("device_index"),
            device_label=str(data.get("device_label", "")),
            host_api=str(data.get("host_api", "")),
            sample_rate=int(data.get("sample_rate", 16000) or 16000),
            tested_ok=bool(data.get("tested_ok", False)),
        )
    except Exception:
        return None


def resolve_preferred_device_index(
    device_names: List[str],
    device_indices: List[Optional[int]],
    config_path: str = DEFAULT_CONFIG_PATH,
) -> Optional[int]:
    """Match saved microphone label or index against current system device lists."""
    if not device_indices:
        return None
    saved = load_mic_profile(config_path=config_path)
    if saved is None:
        return device_indices[0]

    if saved.device_label:
        clean_saved = saved.device_label.split("] ", 1)[-1].lower()[:24]
        for label, idx in zip(device_names, device_indices):
            if clean_saved and clean_saved in label.lower():
                return idx

    if saved.device_index in device_indices:
        return saved.device_index
    return device_indices[0]
