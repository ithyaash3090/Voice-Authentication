"""
scripts/build_desktop_exe.py - Standalone Windowed Desktop Executable Bundler (Issue 36)
Generates a Fluent multi-resolution Windows microphone .ico file and constructs / executes
the PyInstaller --windowed --noconsole build for VoiceAuth.exe.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from typing import List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

BUNDLE_DATA_DIRS = [
    ("core_engine", "core_engine"),
    ("enrollment_app", "enrollment_app"),
    ("scripts", "scripts"),
    ("service", "service"),
    ("credential_provider", "credential_provider"),
]


def generate_fluent_ico(icon_path: str) -> str:
    """Render a crisp Windows 11 Fluent blue/white microphone icon to a multi-size .ico file."""
    from PIL import Image, ImageDraw

    os.makedirs(os.path.dirname(os.path.abspath(icon_path)), exist_ok=True)
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded Fluent background tile
    draw.rounded_rectangle([16, 16, 240, 240], radius=52, fill=(0, 120, 212, 255))
    # Microphone capsule
    draw.rounded_rectangle([104, 60, 152, 146], radius=24, outline=(255, 255, 255, 255), width=12)
    # U-cradle arc & stand
    draw.arc([82, 88, 174, 174], start=0, end=180, fill=(255, 255, 255, 255), width=12)
    draw.line([128, 174, 128, 202], fill=(255, 255, 255, 255), width=12)
    draw.line([96, 202, 160, 202], fill=(255, 255, 255, 255), width=12)

    img.save(icon_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    return icon_path


def build_pyinstaller_command(
    base_dir: str = BASE_DIR,
    output_dir: Optional[str] = None,
    icon_path: Optional[str] = None,
    onefile: bool = True,
) -> List[str]:
    """Assemble a clean --windowed --noconsole PyInstaller command for VoiceAuth.exe."""
    dist_dir = output_dir or os.path.join(base_dir, "dist")
    work_dir = os.path.join(dist_dir, "build_work")
    entry_script = os.path.join(base_dir, "enrollment_app", "app.py")
    resolved_icon = icon_path or os.path.join(dist_dir, "assets", "voiceauth.ico")

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--noconsole",
        "--uac-admin",
        "--name",
        "VoiceAuth",
        "--distpath",
        dist_dir,
        "--workpath",
        work_dir,
        "--specpath",
        work_dir,
        "--icon",
        resolved_icon,
        "--hidden-import",
        "sounddevice",
        "--hidden-import",
        "onnxruntime",
        "--hidden-import",
        "vosk",
        "--hidden-import",
        "customtkinter",
        "--hidden-import",
        "webrtcvad",
    ]
    cmd.append("--onefile" if onefile else "--onedir")

    sep = ";" if os.name == "nt" else ":"
    for src_rel, dst_rel in BUNDLE_DATA_DIRS:
        src_abs = os.path.join(base_dir, src_rel)
        if os.path.isdir(src_abs):
            cmd.extend(["--add-data", f"{src_abs}{sep}{dst_rel}"])

    cmd.append(entry_script)
    return cmd


def build_desktop_executable(
    base_dir: str = BASE_DIR,
    output_dir: Optional[str] = None,
    dry_run: bool = False,
) -> tuple[bool, str]:
    """Generate icon and run PyInstaller silently to emit VoiceAuth.exe."""
    dist_dir = output_dir or os.path.join(base_dir, "dist")
    icon_path = generate_fluent_ico(os.path.join(dist_dir, "assets", "voiceauth.ico"))
    cmd = build_pyinstaller_command(base_dir=base_dir, output_dir=dist_dir, icon_path=icon_path)

    if dry_run:
        return True, " ".join(cmd)

    kwargs = {"cwd": base_dir, "capture_output": True, "text": True}
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW

    res = subprocess.run(cmd, **kwargs)
    exe_path = os.path.join(dist_dir, "VoiceAuth.exe")
    if res.returncode == 0 and os.path.exists(exe_path):
        return True, exe_path
    return False, (res.stderr or res.stdout or "PyInstaller build failed.").strip()


def main():
    parser = argparse.ArgumentParser(description="Build standalone VoiceAuth.exe GUI binary.")
    parser.add_argument("--output-dir", default=os.path.join(BASE_DIR, "dist"), help="Target output directory")
    parser.add_argument("--dry-run", action="store_true", help="Generate icon and print PyInstaller command")
    args = parser.parse_args()

    ok, detail = build_desktop_executable(base_dir=BASE_DIR, output_dir=args.output_dir, dry_run=args.dry_run)
    print(f"[{'OK' if ok else 'FAIL'}] {detail}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
