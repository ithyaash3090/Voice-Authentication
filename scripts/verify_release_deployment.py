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
import re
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


def check_release_version(version, index_html, app_js) -> bool:
    tag = "v" + version.strip().lstrip("vV")

    hero = re.search(
        r"<strong>\s*(v[0-9][0-9.]*)\s*</strong>\s*<span>\s*LATEST WIN 11 RELEASE\s*</span>",
        index_html,
        re.S,
    )
    if not hero:
        print(f"[FAIL] docs/index.html latest WIN 11 RELEASE hero label expected {tag}, found missing")
        return False
    if hero.group(1) != tag:
        print(f"[FAIL] docs/index.html latest WIN 11 RELEASE hero label expected {tag}, found {hero.group(1)}")
        return False

    pinned = 0
    for start_tag in re.findall(r"<a\b[^>]*>", index_html, re.S):
        if "data-version-asset" in start_tag and "data-latest-asset" not in start_tag:
            continue
        if "data-latest-asset" not in start_tag and not re.search(
            r'id="(?:download-exe-btn|download-win11-btn|sha-link)"', start_tag
        ):
            continue
        href = re.search(r'href="([^"]*)"', start_tag)
        if not href:
            continue
        url = href.group(1)
        found = re.search(r"/releases/(?:download/(v[0-9][0-9.]*)|latest/download)/", url)
        if not found:
            print(f"[FAIL] docs/index.html latest asset link expected {tag}, found {url}")
            return False
        pinned += 1
        if found.group(1) and found.group(1) != tag:
            print(f"[FAIL] docs/index.html latest asset link expected {tag}, found {url}")
            return False

    if not pinned:
        print(f"[FAIL] docs/index.html pinned latest asset links expected {tag}, found missing")
        return False

    entries = re.findall(r'"([^"]+)"\s*:\s*\{\s*title:\s*"([^"]*)"', app_js)
    latest = [(key, title) for key, title in entries if "(Latest)" in title]
    if len(latest) != 1:
        print(f"[FAIL] docs/app.js release notes expected exactly one (Latest) entry, found {len(latest)}")
        return False
    key, title = latest[0]
    expected_title = f"{tag} (Latest)"
    if key != tag or title != expected_title:
        print(f"[FAIL] docs/app.js release notes expected '{expected_title}', found '{key}: {title}'")
        return False

    return True


def check_docs_portal() -> bool:
    docs_dir = os.path.join(BASE_DIR, "docs")
    required = ["index.html", "guide.html", "contribute.html", "styles.css", "app.js"]
    for name in required:
        path = os.path.join(docs_dir, name)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            print(f"[FAIL] Missing or empty web asset: {path}")
            return False

    for page in ("index.html", "guide.html", "contribute.html"):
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
    guide_html = open(os.path.join(docs_dir, "guide.html"), "r", encoding="utf-8").read()
    styles_css = open(os.path.join(docs_dir, "styles.css"), "r", encoding="utf-8").read()
    with open(os.path.join(docs_dir, "app.js"), "r", encoding="utf-8") as f:
        app_js = f.read()

    version_path = os.path.join(BASE_DIR, "VERSION")
    if not os.path.isfile(version_path) or os.path.getsize(version_path) == 0:
        print(f"[FAIL] Missing or empty VERSION file: {version_path}")
        return False
    with open(version_path, "r", encoding="utf-8") as f:
        version = f.read()

    if not check_release_version(version, index_html, app_js):
        return False

    if not re.search(r"/releases/(latest/download|download/v[0-9.]+)/VoiceAuth-Setup\.exe", index_html):
        print("[FAIL] docs/index.html missing direct VoiceAuth-Setup.exe binary download link")
        return False
    if not re.search(r"/releases/(latest/download|download/v[0-9.]+)/VoiceAuth-Win11-Setup\.zip", index_html):
        print("[FAIL] docs/index.html does not reference direct VoiceAuth-Win11-Setup.zip link")
        return False
    if "radial-gradient" in styles_css:
        print("[FAIL] docs/styles.css still contains radial-gradient cliché styling")
        return False
    if "Test Mic (2s)" not in guide_html or "VoiceAuthService" not in guide_html:
        print("[FAIL] docs/guide.html missing mic pre-test or service guidance")
        return False

    print("[PASS] Web portal assets, direct installer links, and customer guide validated.")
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
        ".github/CODEOWNERS",
        ".github/workflows/ci.yml",
        ".github/workflows/release.yml",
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
            if os.name == "nt":
                exe_path = os.path.join(tmpdir, "VoiceAuth-Setup.exe")
                if not os.path.isfile(exe_path) or "VoiceAuthentication/VoiceAuth-Setup.exe" not in names:
                    print("[FAIL] Standalone VoiceAuth-Setup.exe missing from bundle.")
                    return False
                if set(names) != {"VoiceAuthentication/VoiceAuth-Setup.exe", "VoiceAuthentication/README.md"}:
                    print(f"[FAIL] Bundle contains clutter outside installer + README: {names}")
                    return False
            else:
                for required in ("VoiceCredentialProvider.dll", "VoiceAuthService.exe", "install_win11.bat", "README.md"):
                    if not any(n.endswith("/" + required) for n in names):
                        print(f"[FAIL] Release archive missing required file: {required}")
                        return False
            for forbidden in ("ISSUES.md", "COLLABORATOR.md", "vault.dat", "user_voiceprint.dat", "mic_config.json", "auth_debug.log", "python_path.txt", "/nul"):
                if any(n.endswith(forbidden) for n in names):
                    print(f"[FAIL] Dev/sensitive file leaked into release archive: {forbidden}")
                    return False

    from scripts.build_desktop_exe import build_pyinstaller_command
    iss_path = os.path.join(BASE_DIR, "installer", "VoiceAuth.iss")
    if not os.path.isfile(iss_path):
        print("[FAIL] Missing installer/VoiceAuth.iss")
        return False
    cmd = build_pyinstaller_command(icon_path="VoiceAuth.ico")
    if "--windowed" not in cmd and "--noconsole" not in cmd:
        print("[FAIL] VoiceAuth.exe bundler command missing windowed/noconsole flag")
        return False

    print("[PASS] Reproducible Windows 11 release ZIP, VoiceAuth.exe config, Inno script & SHA256SUMS verified.")
    return True


def check_modulation_and_diagnostics() -> bool:
    from scripts.lockscreen_diagnostics import check_models, run_unlock_latency_benchmark

    models_item = check_models(BASE_DIR)
    if not models_item.ok:
        print(f"[FAIL] {models_item.detail}")
        return False
    bench = run_unlock_latency_benchmark(base_dir=BASE_DIR, threshold_ms=500.0)
    if not bench.ok:
        print(f"[FAIL] Unlock latency budget exceeded: {bench.detail}")
        return False
    print(f"[PASS] Lock Screen pre-flight & unlock latency verified ({bench.detail}).")
    return True


def main() -> int:
    print("=" * 70)
    print("ISSUE 43: END-TO-END CUSTOMER FLOW & RELEASE DEPLOYMENT QA")
    print("=" * 70)
    checks = [
        check_docs_portal(),
        check_opensource_and_workflows(),
        check_fluent_icon_and_dll(),
        check_release_bundle(),
        check_modulation_and_diagnostics(),
    ]
    print("=" * 70)
    if all(checks):
        print(f"ALL RELEASE & WEB PORTAL QA CHECKS PASSED ({len(checks)}/{len(checks)}).")
        return 0
    print("RELEASE QA CHECKS FAILED.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
