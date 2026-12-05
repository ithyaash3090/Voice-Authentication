"""
scripts/build_release_bundle.py - Issue 18: Windows 11 Standalone Release Packager
Packages precompiled binaries, installers, and source modules into a clean
reproducible ZIP archive (dist/VoiceAuth-Win11-Setup.zip) + SHA256SUMS.txt
for Windows 11 distribution on GitHub Releases.
"""

import argparse
import hashlib
import os
import sys
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INCLUDED_ROOT_FILES = [
    "README.md",
    "LICENSE",
    "ISSUES.md",
    "COLLABORATOR.md",
    "download_models.py",
    "verify_voice.py",
    "install_win11.bat",
    "install_service.bat",
    "register_provider.bat",
]

INCLUDED_DIRS = [
    "core_engine",
    "enrollment_app",
    "installer",
    "scripts",
    "service",
    "credential_provider",
]

INCLUDED_EXTENSIONS = {
    ".py",
    ".txt",
    ".json",
    ".md",
    ".bat",
    ".cs",
    ".cpp",
    ".h",
    ".def",
    ".reg",
    ".iss",
    ".ico",
    ".dll",
    ".exe",
}

EXCLUDED_FILENAMES = {
    "user_voiceprint.dat",
    "vault.dat",
    "python_path.txt",
    "auth_debug.log",
    "test_user_voiceprint.dat",
    "test_temp_roundtrip.wav",
    "nul",
    "con",
    "prn",
    "aux",
}


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def should_include(rel_path: str, filename: str) -> bool:
    norm = rel_path.replace("\\", "/")
    if "/__pycache__/" in norm or norm.startswith("__pycache__/"):
        return False
    if filename in EXCLUDED_FILENAMES:
        return False
    if filename.lower() in {"makefile", "license"}:
        return True
    _, ext = os.path.splitext(filename)
    return ext.lower() in INCLUDED_EXTENSIONS


def build_bundle(output_dir: str, require_binaries: bool = False) -> str:
    os.makedirs(output_dir, exist_ok=True)
    zip_path = os.path.join(output_dir, "VoiceAuth-Win11-Setup.zip")
    sums_path = os.path.join(output_dir, "SHA256SUMS.txt")

    required_bins = [
        os.path.join(BASE_DIR, "credential_provider", "VoiceCredentialProvider.dll"),
        os.path.join(BASE_DIR, "service", "VoiceAuthService.exe"),
    ]
    missing_bins = [b for b in required_bins if not os.path.exists(b)]
    if missing_bins and require_binaries:
        raise FileNotFoundError(f"Required compiled binaries missing: {missing_bins}")

    collected = []
    for fname in INCLUDED_ROOT_FILES:
        full = os.path.join(BASE_DIR, fname)
        if os.path.exists(full):
            collected.append((full, fname))

    for folder in INCLUDED_DIRS:
        folder_path = os.path.join(BASE_DIR, folder)
        if not os.path.isdir(folder_path):
            continue
        for root, dirs, files in os.walk(folder_path):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not d.startswith("."))
            for file in sorted(files):
                if file.lower() in EXCLUDED_FILENAMES:
                    continue
                full = os.path.join(root, file)
                try:
                    if not os.path.isfile(full):
                        continue
                    rel = os.path.relpath(full, BASE_DIR)
                except ValueError:
                    continue
                if should_include(rel, file):
                    collected.append((full, rel))

    manifest_lines = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # Ensure empty models/.gitkeep placeholder exists in bundle
        gitkeep = os.path.join(BASE_DIR, "models", ".gitkeep")
        if os.path.exists(gitkeep):
            zf.write(gitkeep, "VoiceAuthentication/models/.gitkeep")

        for full_path, rel_path in collected:
            arcname = os.path.join("VoiceAuthentication", rel_path).replace("\\", "/")
            zf.write(full_path, arcname)
            digest = compute_sha256(full_path)
            manifest_lines.append(f"{digest}  {arcname}")

    zip_sha = compute_sha256(zip_path)
    with open(sums_path, "w", encoding="utf-8") as sf:
        sf.write(f"{zip_sha}  VoiceAuth-Win11-Setup.zip\n")
        for line in manifest_lines:
            sf.write(line + "\n")

    size_mb = os.path.getsize(zip_path) / (1024.0 * 1024.0)
    print(f"[SUCCESS] Packaged {len(collected)} files -> {zip_path} ({size_mb:.2f} MB)")
    print(f"[SUCCESS] SHA256 (VoiceAuth-Win11-Setup.zip): {zip_sha}")
    print(f"[SUCCESS] Checksum manifest -> {sums_path}")
    return zip_path


def build_installer_command(
    base_dir: str = BASE_DIR,
    output_dir: str = None,
    iscc_path: str = "ISCC.exe",
) -> list:
    """Return Inno Setup command to compile installer/VoiceAuth.iss into VoiceAuth-Setup.exe."""
    out = output_dir or os.path.join(base_dir, "dist")
    iss_path = os.path.join(base_dir, "installer", "VoiceAuth.iss")
    if not os.path.isfile(iss_path):
        raise FileNotFoundError(f"Installer script missing at {iss_path}")
    return [iscc_path, f"/O{out}", iss_path]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Windows 11 release ZIP and SHA256 checksums.")
    parser.add_argument("--out", default=os.path.join(BASE_DIR, "dist"), help="Output directory")
    parser.add_argument("--require-binaries", action="store_true", help="Fail if DLL/EXE binaries are missing")
    args = parser.parse_args()

    build_bundle(args.out, require_binaries=args.require_binaries)
