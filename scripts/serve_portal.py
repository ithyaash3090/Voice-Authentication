"""
scripts/serve_portal.py - Local Website Preview & Direct Download Server
Serves docs/ alongside real packaged build artifacts from dist/ so download buttons
trigger immediate local downloads without GitHub repo visibility or missing-asset 404s.
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import sys
import urllib.parse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.build_release_bundle import build_bundle

DOCS_DIR = os.path.join(BASE_DIR, "docs")
DIST_DIR = os.path.join(BASE_DIR, "dist")


def _read_repo_version() -> str:
    version_file = os.path.join(BASE_DIR, "VERSION")
    if os.path.isfile(version_file):
        with open(version_file, "r", encoding="utf-8") as fh:
            raw = fh.read().strip().lstrip("vV")
            if raw:
                return f"v{raw}"
    return "v3.0.0"


ARCHIVE_DIR = os.path.join(DIST_DIR, "archive")
DOCS_WHITELIST = {
    "CONTRIBUTING.md": os.path.join(BASE_DIR, "CONTRIBUTING.md"),
    "SECURITY.md": os.path.join(BASE_DIR, "SECURITY.md"),
    "CHANGELOG.md": os.path.join(BASE_DIR, "CHANGELOG.md"),
    "CODEOWNERS": os.path.join(BASE_DIR, ".github", "CODEOWNERS"),
}


def ensure_local_dist(dist_dir: str = DIST_DIR) -> dict:
    """Ensure dist/ contains up-to-date VoiceAuth-Setup.exe, VoiceAuth-Win11-Setup.zip & SHA256SUMS.txt."""
    os.makedirs(dist_dir, exist_ok=True)
    exe_path = os.path.join(dist_dir, "VoiceAuth-Setup.exe")
    zip_path = os.path.join(dist_dir, "VoiceAuth-Win11-Setup.zip")
    sums_path = os.path.join(dist_dir, "SHA256SUMS.txt")
    if not os.path.isfile(zip_path) or not os.path.isfile(sums_path) or (
        os.name == "nt" and not os.path.isfile(exe_path)
    ):
        build_bundle(dist_dir, require_binaries=False)
    tag = _read_repo_version()

    def _entry(path: str, url: str) -> dict | None:
        if not os.path.isfile(path):
            return None
        return {
            "name": os.path.basename(path),
            "url": url,
            "size": os.path.getsize(path),
            "available": True,
        }

    versions = {
        "v3.0.0": {
            "exe": _entry(exe_path, "/downloads/v3.0.0/VoiceAuth-Setup.exe"),
            "zip": _entry(zip_path, "/downloads/v3.0.0/VoiceAuth-Win11-Setup.zip"),
            "sha": _entry(sums_path, "/downloads/v3.0.0/SHA256SUMS.txt"),
        },
        "v2.0.1": {
            "exe": _entry(
                os.path.join(dist_dir, "archive", "v2.0.1", "VoiceAuth-Setup.exe"),
                "/downloads/v2.0.1/VoiceAuth-Setup.exe",
            ),
            "zip": _entry(
                os.path.join(dist_dir, "archive", "v2.0.1", "VoiceAuth-Win11-Setup.zip"),
                "/downloads/v2.0.1/VoiceAuth-Win11-Setup.zip",
            ),
            "sha": _entry(
                os.path.join(dist_dir, "archive", "v2.0.1", "SHA256SUMS.txt"),
                "/downloads/v2.0.1/SHA256SUMS.txt",
            ),
        },
        "v2.0.0": {
            "zip": _entry(
                os.path.join(dist_dir, "archive", "v2.0.0", "VoiceAuth-Win11-Setup.zip"),
                "/downloads/v2.0.0/VoiceAuth-Win11-Setup.zip",
            ),
            "sha": _entry(
                os.path.join(dist_dir, "archive", "v2.0.0", "SHA256SUMS.txt"),
                "/downloads/v2.0.0/SHA256SUMS.txt",
            ),
        },
    }

    manifest = {
        "mode": "local",
        "tag": tag,
        "exe": _entry(exe_path, "/downloads/VoiceAuth-Setup.exe"),
        "zip": _entry(zip_path, "/downloads/VoiceAuth-Win11-Setup.zip"),
        "sha": _entry(sums_path, "/downloads/SHA256SUMS.txt"),
        "versions": versions,
    }
    return manifest


class PortalRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve docs/ and expose dist/ installers & docs safely under /downloads/* and /api/docs/*."""

    protocol_version = "HTTP/1.1"

    def _resolve_download_target(self, parsed: str) -> tuple[str, str] | None:
        if not parsed.startswith("/downloads/"):
            return None
        rel_parts = [p for p in parsed[len("/downloads/"):].split("/") if p]
        allowed_files = ("VoiceAuth-Setup.exe", "VoiceAuth-Win11-Setup.zip", "SHA256SUMS.txt")
        if len(rel_parts) == 1 and rel_parts[0] in allowed_files:
            ensure_local_dist()
            target = os.path.join(DIST_DIR, rel_parts[0])
            if os.path.isfile(target):
                return target, rel_parts[0]
        elif len(rel_parts) == 2 and rel_parts[0] in ("v3.0.0", "v2.0.1", "v2.0.0") and rel_parts[1] in allowed_files:
            ver, fname = rel_parts
            ensure_local_dist()
            target = os.path.join(DIST_DIR, fname) if ver == "v3.0.0" else os.path.join(ARCHIVE_DIR, ver, fname)
            if os.path.isfile(target):
                return target, fname
        return None

    def _send_file_download(self, target: str, filename: str, head_only: bool = False) -> None:
        ctype = (
            "application/zip"
            if filename.endswith(".zip")
            else "application/octet-stream"
            if filename.endswith(".exe")
            else "text/plain; charset=utf-8"
        )
        size = os.path.getsize(target)
        mtime = int(os.path.getmtime(target))
        etag = f'"{size:x}-{mtime:x}"'

        start = 0
        end = size - 1
        is_partial = False
        range_hdr = self.headers.get("Range")
        if range_hdr and range_hdr.startswith("bytes=") and size > 0:
            spec = range_hdr[len("bytes="):].split(",", 1)[0].strip()
            if "-" in spec:
                s_part, e_part = spec.split("-", 1)
                try:
                    if s_part == "" and e_part:
                        suffix = int(e_part)
                        if suffix > 0:
                            start = max(0, size - suffix)
                            is_partial = True
                    elif s_part:
                        start = int(s_part)
                        end = int(e_part) if e_part else size - 1
                        is_partial = True
                except ValueError:
                    is_partial = False
            if is_partial and (start < 0 or start >= size or end < start):
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if is_partial:
                end = min(end, size - 1)

        length = (end - start + 1) if size > 0 else 0
        self.send_response(206 if is_partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("ETag", etag)
        if is_partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(length))
        self.end_headers()

        if head_only or length == 0:
            return
        try:
            with open(target, "rb") as fh:
                if start:
                    fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _handle_custom_route(self, head_only: bool = False) -> bool:
        parsed = urllib.parse.urlparse(self.path).path
        if parsed == "/downloads/manifest.json":
            body = json.dumps(ensure_local_dist()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if not head_only:
                self.wfile.write(body)
            return True

        if parsed.startswith("/api/docs/"):
            doc_name = os.path.basename(parsed)
            doc_path = DOCS_WHITELIST.get(doc_name)
            if doc_path and os.path.isfile(doc_path):
                with open(doc_path, "rb") as fh:
                    body = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if not head_only:
                    self.wfile.write(body)
                return True
            self.send_error(404, f"Doc not available: {doc_name}")
            return True

        if parsed.startswith("/downloads/"):
            resolved = self._resolve_download_target(parsed)
            if resolved:
                self._send_file_download(resolved[0], resolved[1], head_only=head_only)
                return True
            self.send_error(404, f"Artifact not available locally: {parsed}")
            return True

        return False

    def do_HEAD(self):
        parsed = urllib.parse.urlparse(self.path).path
        if parsed == "/":
            self.path = "/index.html"
        if self._handle_custom_route(head_only=True):
            return
        return super().do_HEAD()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path).path
        if parsed == "/":
            self.path = "/index.html"
            return super().do_GET()
        if self._handle_custom_route(head_only=False):
            return
        return super().do_GET()

    def log_message(self, format, *args):
        # Suppress noisy HTTP log lines unless errors occur
        pass


def main(port: int = 8765) -> None:
    ensure_local_dist()
    handler = functools.partial(PortalRequestHandler, directory=DOCS_DIR)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"Serving VoiceAuth portal & downloads at http://127.0.0.1:{port}/index.html", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    main(port=p)
