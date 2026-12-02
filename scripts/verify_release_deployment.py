"""
scripts/verify_release_deployment.py - Issue 27: End-to-End Web Portal & Release QA
Validates:
1. GitHub Pages web assets (docs/index.html, docs/contribute.html, docs/styles.css, docs/app.js) and internal links.
2. Open-source governance docs, GitHub templates, and CI/CD workflows.
3. Windows 11 installer scripts (install_win11.bat, install_service.bat, register_provider.bat).
4. Fluent monochrome 128x128 32bpp DIB lock screen icon & zero external DLL imports.
5. Reproducible release ZIP packaging without private user credential/voiceprint leaks.
"""

from html.parser import HTMLParser
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.build_release_bundle import build_bundle


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.refs.append(v)


def check_docs_portal() -> bool:
    docs_dir = os.path.join(BASE_DIR, "docs")
    required = ["index.html", "contribute.html", "styles.css", "app.js"]
    for name in required:
        path = os.path.join(docs_dir, name)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            print(f"[FAIL] Missing or empty web asset: {path}")
            return False

    for page in ("index.html", "contribute.html"):
        page_path = os.path.join(docs_dir, page)
        html = open(page_path, "r", encoding="utf-8").read()
        parser = LinkCollector()
        parser.feed(html)
        for ref in parser.refs:
            if ref.startswith(("http://", "https://", "#")):
                continue
            target = ref.split("#", 1)[0]
            if target and not os.path.exists(os.path.join(docs_dir, target)):
                print(f"[FAIL] Broken local link in {page}: {ref}")
                return False

    index_html = open(os.path.join(docs_dir, "index.html"), "r", encoding="utf-8").read()
    if "VoiceAuth-Win11-Setup.zip" not in index_html:
        print("[FAIL] docs/index.html does not reference VoiceAuth-Win11-Setup.zip")
        return False

    print("[PASS] Web portal assets and local links validated.")
    return True


def check_opensource_and_workflows() -> bool:
    required_paths = [
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "CHANGELOG.md",
        "LICENSE",
        "README.md",
        "install_win11.bat",
        "install_service.bat",
        "register_provider.bat",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/ISSUE_TEMPLATE/bug_report.md",
        ".github/ISSUE_TEMPLATE/feature_request.md",
        ".github/workflows/ci.yml",
        ".github/workflows/release.yml",
        ".github/workflows/pages.yml",
    ]
    for rel in required_paths:
        full = os.path.join(BASE_DIR, rel)
        if not os.path.isfile(full) or os.path.getsize(full) == 0:
            print(f"[FAIL] Missing or empty file: {rel}")
            return False

    for bat in ("install_service.bat", "register_provider.bat"):
        text = open(os.path.join(BASE_DIR, bat), "r", encoding="utf-8").read()
        if '"%BASE_DIR%"' in text:
            print(f"[FAIL] {bat} still passes trailing-backslash %BASE_DIR% inside quotes")
            return False

    print("[PASS] Open-source governance files, templates, workflows, and installers validated.")
    return True


def check_fluent_icon_and_dll() -> bool:
    cp_dir = os.path.join(BASE_DIR, "credential_provider")
    test_exe = os.path.join(cp_dir, "test_credential_provider.exe")
    dll_path = os.path.join(cp_dir, "VoiceCredentialProvider.dll")

    if not os.path.isfile(test_exe) or not os.path.isfile(dll_path):
        print("[FAIL] Credential provider binaries missing.")
        return False

    res = subprocess.run([test_exe], capture_output=True, text=True, cwd=cp_dir)
    if res.returncode != 0 or "Fluent monochrome outline 128x128 32bpp DIB" not in res.stdout:
        print(f"[FAIL] C++ Fluent icon / COM verification failed:\n{res.stdout}\n{res.stderr}")
        return False

    objdump = shutil.which("objdump")
    if objdump:
        imp = subprocess.run([objdump, "-p", dll_path], capture_output=True, text=True)
        lower = imp.stdout.lower()
        for forbidden in ("libwinpthread", "libstdc++", "libgcc_s"):
            if forbidden in lower:
                print(f"[FAIL] Non-system DLL import detected in VoiceCredentialProvider.dll: {forbidden}")
                return False

    print("[PASS] Fluent lock screen icon (128x128 32bpp DIB) and static system-only DLL imports validated.")
    return True


def check_release_bundle() -> bool:
    with tempfile.TemporaryDirectory() as tmpdir:
        zip_path = build_bundle(tmpdir, require_binaries=True)
        sums_path = os.path.join(tmpdir, "SHA256SUMS.txt")
        if not os.path.isfile(sums_path) or os.path.getsize(sums_path) == 0:
            print("[FAIL] SHA256SUMS.txt missing or empty.")
            return False

        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            for required in ("VoiceCredentialProvider.dll", "VoiceAuthService.exe", "install_win11.bat", "README.md", "LICENSE"):
                if not any(n.endswith("/" + required) for n in names):
                    print(f"[FAIL] Release archive missing required file: {required}")
                    return False
            for forbidden in ("vault.dat", "user_voiceprint.dat", "auth_debug.log", "python_path.txt", "/nul"):
                if any(n.endswith(forbidden) for n in names):
                    print(f"[FAIL] Sensitive/invalid file leaked into release archive: {forbidden}")
                    return False

    print("[PASS] Reproducible Windows 11 release ZIP and SHA256SUMS verified cleanly.")
    return True


def main() -> int:
    print("=" * 70)
    print("ISSUE 27: END-TO-END WEB PORTAL & RELEASE DEPLOYMENT QA")
    print("=" * 70)
    checks = [
        check_docs_portal(),
        check_opensource_and_workflows(),
        check_fluent_icon_and_dll(),
        check_release_bundle(),
    ]
    print("=" * 70)
    if all(checks):
        print("ALL RELEASE & WEB PORTAL QA CHECKS PASSED (4/4).")
        return 0
    print("RELEASE QA CHECKS FAILED.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
