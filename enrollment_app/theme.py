"""
enrollment_app/theme.py - Windows 11 Fluent Design Tokens for Voice Authentication (Issue 32)
Provides restrained dark/Mica-inspired surfaces, typography helpers, and status colors.
"""

from __future__ import annotations

import customtkinter as ctk

PALETTE = {
    "bg_window": "#14161B",
    "bg_sidebar": "#1A1D24",
    "bg_card": "#20242C",
    "bg_card_alt": "#262B35",
    "border": "#2F3542",
    "text_primary": "#F3F5F8",
    "text_secondary": "#A1A9B8",
    "text_muted": "#7A8291",
    "accent": "#0078D4",
    "accent_hover": "#1886DC",
    "accent_soft": "#19354F",
    "success": "#2ECC71",
    "success_soft": "#173728",
    "warning": "#F39C12",
    "warning_soft": "#3A2C16",
    "danger": "#E74C3C",
    "danger_soft": "#3D1D1D",
}

MODULATION_PROMPTS = [
    ("Normal Voice", "Speak naturally at your normal desk distance."),
    ("Soft / Morning", "Speak gently in a low, relaxed morning voice."),
    ("Firm / Clear", "Speak firmly and clearly with steady volume."),
    ("Fast Cadence", "Speak the exact same phrase slightly faster."),
    ("Varied Pitch", "Speak slightly higher or deeper intonation."),
    ("Extra Modulation", "Optional 6th sample in any additional vocal style."),
]

FONT_FAMILY = "Segoe UI"


def font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    """Create a consistent Windows 11 Segoe UI CTkFont."""
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)
