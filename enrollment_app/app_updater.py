"""
enrollment_app/app_updater.py - In-App GitHub Release Update Checker & Installer
Checks GitHub Releases (supporting both newer version tags AND updated builds of the same
release tag via asset SHA-256 digests / timestamps), verifies SHA256SUMS, and updates in place.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REPO = "ithyaash3090/Voice-Authentication"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


@dataclass
class UpdateCheckResult:
    """Outcome of checking GitHub Releases for a newer or updated VoiceAuth build."""

    ok: bool
    current_version: str
    latest_version: str
    update_available: bool
    same_version_update: bool = False
    installer_url: Optional[str] = None
    installer_api_url: Optional[str] = None
    installer_name: str = "VoiceAuth-Setup.exe"
    asset_digest: str = ""
    asset_updated_at: str = ""
    checksums_url: Optional[str] = None
    checksums_api_url: Optional[str] = None
    release_url: Optional[str] = None
    release_notes: str = ""
    error: str = ""


def get_current_version(base_dir: str = BASE_DIR) -> str:
    """Read local VoiceAuth version from VERSION file cleanly."""
    version_file = os.path.join(base_dir, "VERSION")
    if os.path.isfile(version_file):
        try:
            with open(version_file, "r", encoding="utf-8") as vf:
                txt = vf.read().strip()
            if txt:
                return txt.lstrip("vV")
        except Exception:
            pass
    return "3.0.0"


def _read_json_safe(path: str) -> dict:
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _parse_iso_utc(ts: str) -> Optional[datetime.datetime]:
    if not ts:
        return None
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def parse_semver(tag: str) -> Tuple[int, ...]:
    """Parse release tag such as 'v3.0.1' into comparable integer tuple (3, 0, 1)."""
    cleaned = (tag or "").strip().lstrip("vV")
    nums = [int(p) for p in re.findall(r"\d+", cleaned)[:4]]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def is_newer_version(latest_tag: str, current_version: str) -> bool:
    """Return True strictly when latest_tag represents a higher version than current_version."""
    return parse_semver(latest_tag) > parse_semver(current_version)


def _resolve_github_token() -> Optional[str]:
    for key in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    try:
        kwargs = {"capture_output": True, "text": True, "timeout": 3}
        if os.name == "nt":
            kwargs["creationflags"] = CREATE_NO_WINDOW
        res = subprocess.run(["gh", "auth", "token"], **kwargs)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


def _http_get_json(url: str, token: Optional[str] = None, timeout: int = 8) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "VoiceAuth-Windows-Updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_for_app_update(
    current_version: Optional[str] = None,
    repo: str = DEFAULT_REPO,
    token: Optional[str] = None,
    fetcher: Callable[[str, Optional[str]], dict] = _http_get_json,
    base_dir: str = BASE_DIR,
) -> UpdateCheckResult:
    """Query GitHub Releases for newer version tags or updated builds of the same version."""
    curr = (current_version or get_current_version(base_dir=base_dir)).lstrip("vV")
    resolved_token = token if token is not None else _resolve_github_token()
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"

    try:
        data = fetcher(api_url, resolved_token)
    except urllib.error.HTTPError as exc:
        return UpdateCheckResult(
            ok=False,
            current_version=curr,
            latest_version=curr,
            update_available=False,
            error=f"Release check failed (HTTP {exc.code}).",
        )
    except Exception as exc:
        return UpdateCheckResult(
            ok=False,
            current_version=curr,
            latest_version=curr,
            update_available=False,
            error=f"Unable to reach update server: {exc}",
        )

    latest_tag = str(data.get("tag_name", "")).strip()
    latest_clean = latest_tag.lstrip("vV") or curr
    assets = data.get("assets") or []

    exe_asset = next((a for a in assets if str(a.get("name", "")).lower() == "voiceauth-setup.exe"), None)
    zip_asset = next((a for a in assets if str(a.get("name", "")).lower().endswith(".zip")), None)
    sums_asset = next((a for a in assets if str(a.get("name", "")) == "SHA256SUMS.txt"), None)
    chosen = exe_asset or zip_asset

    remote_digest = str(chosen.get("digest") or "") if chosen else ""
    remote_updated_at = str(chosen.get("updated_at") or "") if chosen else ""

    higher_version = is_newer_version(latest_clean, curr)
    same_version_update = False

    if not higher_version and parse_semver(latest_clean) == parse_semver(curr):
        local_meta = _read_json_safe(os.path.join(base_dir, "VERSION_META.json"))
        build_meta = _read_json_safe(os.path.join(base_dir, "build_meta.json"))
        saved_digest = str(local_meta.get("digest") or "")
        saved_updated = str(local_meta.get("updated_at") or "")

        if saved_digest and remote_digest and saved_digest != remote_digest:
            same_version_update = True
        elif saved_updated and remote_updated_at and saved_updated != remote_updated_at:
            same_version_update = True
        elif not local_meta and remote_updated_at and build_meta.get("built_at"):
            dt_remote = _parse_iso_utc(remote_updated_at)
            dt_built = _parse_iso_utc(str(build_meta.get("built_at")))
            if dt_remote and dt_built and (dt_remote - dt_built).total_seconds() > 600:
                same_version_update = True

    return UpdateCheckResult(
        ok=True,
        current_version=curr,
        latest_version=latest_clean,
        update_available=higher_version or same_version_update,
        same_version_update=same_version_update,
        installer_url=chosen.get("browser_download_url") if chosen else None,
        installer_api_url=chosen.get("url") if chosen else None,
        installer_name=str(chosen.get("name")) if chosen else "VoiceAuth-Setup.exe",
        asset_digest=remote_digest,
        asset_updated_at=remote_updated_at,
        checksums_url=sums_asset.get("browser_download_url") if sums_asset else None,
        checksums_api_url=sums_asset.get("url") if sums_asset else None,
        release_url=data.get("html_url"),
        release_notes=str(data.get("body") or "")[:600],
    )


class _CrossHostNoAuthRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Strip GitHub Bearer Authorization & API Accept headers when redirected to S3/CDN asset hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            old_host = urllib.parse.urlparse(req.full_url).netloc.lower()
            new_host = urllib.parse.urlparse(newurl).netloc.lower()
            if old_host != new_host:
                redirected.remove_header("Authorization")
                redirected.remove_header("Accept")
        return redirected


def _download_bytes(url: str, token: Optional[str] = None, octet: bool = False, timeout: int = 30) -> bytes:
    headers = {"User-Agent": "VoiceAuth-Windows-Updater"}
    if octet:
        headers["Accept"] = "application/octet-stream"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_CrossHostNoAuthRedirectHandler())
    with opener.open(req, timeout=timeout) as resp:
        return resp.read()


def verify_sha256_manifest(file_path: str, filename: str, manifest_text: str) -> bool:
    """Verify SHA-256 of downloaded artifact if filename is listed in SHA256SUMS.txt."""
    expected = None
    for line in (manifest_text or "").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and os.path.basename(parts[-1]).lower() == filename.lower():
            expected = parts[0].lower()
            break
    if not expected:
        return True
    digest = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().lower() == expected


def record_installed_release_meta(result: UpdateCheckResult, target_dir: str) -> None:
    """Persist installed release asset digest/timestamp cleanly to VERSION_META.json."""
    try:
        meta_path = os.path.join(target_dir, "VERSION_META.json")
        with open(meta_path, "w", encoding="utf-8") as mf:
            json.dump(
                {
                    "version": result.latest_version,
                    "digest": result.asset_digest,
                    "updated_at": result.asset_updated_at,
                },
                mf,
                indent=2,
            )
    except Exception:
        pass


def download_and_launch_update(
    result: UpdateCheckResult,
    target_dir: str = BASE_DIR,
    token: Optional[str] = None,
    downloader: Callable[..., bytes] = _download_bytes,
    launcher=subprocess.Popen,
    force: bool = False,
) -> Tuple[bool, str]:
    """Download release installer, verify checksum, record metadata, and launch updater."""
    if not result.ok:
        return False, result.error or "Update check failed."
    if not result.update_available and not force:
        return False, "Already running the latest version."

    resolved_token = token if token is not None else _resolve_github_token()
    download_target = (result.installer_api_url if resolved_token and result.installer_api_url else result.installer_url)
    if not download_target:
        return False, "Release contains no downloadable installer asset."

    use_octet = bool(resolved_token and result.installer_api_url and download_target == result.installer_api_url)
    tmp_dir = os.path.join(tempfile.gettempdir(), "VoiceAuthUpdate")
    os.makedirs(tmp_dir, exist_ok=True)
    out_path = os.path.join(tmp_dir, result.installer_name)

    try:
        payload = downloader(download_target, resolved_token, use_octet)
        with open(out_path, "wb") as fh:
            fh.write(payload)

        sums_target = (result.checksums_api_url if resolved_token and result.checksums_api_url else result.checksums_url)
        if sums_target:
            try:
                sums_octet = bool(resolved_token and result.checksums_api_url and sums_target == result.checksums_api_url)
                manifest_txt = downloader(sums_target, resolved_token, sums_octet).decode("utf-8", errors="replace")
                if not verify_sha256_manifest(out_path, result.installer_name, manifest_txt):
                    return False, f"SHA256 verification failed for {result.installer_name}."
            except Exception:
                pass

        record_installed_release_meta(result, target_dir)

        if result.installer_name.lower().endswith(".exe"):
            launcher([out_path, "--target", target_dir], cwd=tmp_dir)
            label = f"v{result.latest_version} (latest build)" if (force or result.same_version_update) else f"v{result.latest_version}"
            return True, f"Launched {label} installer for in-place update."
        os.startfile(out_path)
        return True, f"Downloaded v{result.latest_version} bundle to {out_path}."
    except Exception as exc:
        return False, f"Update download failed: {exc}"
