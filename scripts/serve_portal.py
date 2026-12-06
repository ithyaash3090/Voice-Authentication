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
    manifest = {
        "mode": "local",
        "tag": _read_repo_version(),
        "exe": {
            "name": "VoiceAuth-Setup.exe",
            "url": "/downloads/VoiceAuth-Setup.exe",
            "size": os.path.getsize(exe_path),
            "available": True,
        } if os.path.isfile(exe_path) else None,
        "zip": {
            "name": "VoiceAuth-Win11-Setup.zip",
            "url": "/downloads/VoiceAuth-Win11-Setup.zip",
            "size": os.path.getsize(zip_path),
            "available": True,
        } if os.path.isfile(zip_path) else None,
        "sha": {
            "name": "SHA256SUMS.txt",
            "url": "/downloads/SHA256SUMS.txt",
            "size": os.path.getsize(sums_path),
            "available": True,
        } if os.path.isfile(sums_path) else None,
    }
    return manifest


class PortalRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Serve docs/ and expose dist/ installers safely under /downloads/*."""

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path).path
        if parsed == "/":
            self.path = "/index.html"
            return super().do_GET()

        if parsed == "/downloads/manifest.json":
            body = json.dumps(ensure_local_dist()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.startswith("/downloads/"):
            filename = os.path.basename(parsed)
            if filename in ("VoiceAuth-Setup.exe", "VoiceAuth-Win11-Setup.zip", "SHA256SUMS.txt"):
                ensure_local_dist()
                target = os.path.join(DIST_DIR, filename)
                if os.path.isfile(target):
                    ctype = (
                        "application/zip"
                        if filename.endswith(".zip")
                        else "application/vnd.microsoft.portable-executable"
                        if filename.endswith(".exe")
                        else "text/plain; charset=utf-8"
                    )
                    size = os.path.getsize(target)
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                    self.send_header("Content-Length", str(size))
                    self.end_headers()
                    with open(target, "rb") as fh:
                        while True:
                            chunk = fh.read(65536)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                    return
            self.send_error(404, f"Artifact not built locally: {filename}")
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
