"""Unit tests validating the refurbished Windows 11 website, direct download flow, and guide docs."""

from html.parser import HTMLParser
import os
import re
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(BASE_DIR, "docs")


class _HrefParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.anchors = []
        self.assets = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        if tag == "a" and "href" in attr_map:
            self.anchors.append(attr_map)
        if tag in ("link", "script"):
            ref = attr_map.get("href") or attr_map.get("src")
            if ref:
                self.assets.append(ref)


class TestWebPortalDocs(unittest.TestCase):
    def test_all_local_links_and_assets_exist(self):
        """Verify every local page, stylesheet, and script link in docs/ resolves cleanly."""
        for page in ("index.html", "guide.html", "contribute.html"):
            path = os.path.join(DOCS_DIR, page)
            self.assertTrue(os.path.isfile(path), f"Missing docs/{page}")
            with open(path, "r", encoding="utf-8") as fh:
                parser = _HrefParser()
                parser.feed(fh.read())

            for ref in [a["href"] for a in parser.anchors] + parser.assets:
                if ref.startswith(("http://", "https://", "#")):
                    continue
                rel = ref.split("#", 1)[0]
                if rel:
                    self.assertTrue(
                        os.path.exists(os.path.join(DOCS_DIR, rel)),
                        f"Broken local ref '{ref}' in docs/{page}",
                    )

    def test_primary_download_links_point_directly_to_binaries(self):
        """Issues 40 & 41: Ensure primary download CTAs trigger direct .exe/.zip binary downloads."""
        with open(os.path.join(DOCS_DIR, "index.html"), "r", encoding="utf-8") as fh:
            html = fh.read()
        with open(os.path.join(DOCS_DIR, "styles.css"), "r", encoding="utf-8") as fh:
            css = fh.read()

        self.assertRegex(html, r"/releases/(latest/download|download/v[0-9.]+)/VoiceAuth-Setup\.exe")
        self.assertRegex(html, r"/releases/(latest/download|download/v[0-9.]+)/VoiceAuth-Win11-Setup\.zip")
        self.assertIn('id="download-exe-btn"', html)
        self.assertIn('id="download-win11-btn"', html)
        self.assertIn('href="guide.html"', html)
        self.assertNotIn("radial-gradient", css)

    def test_customer_guide_and_release_docs_sync(self):
        """Issues 42 & 72: Verify plain-English guide sections and README/CHANGELOG sync."""
        with open(os.path.join(DOCS_DIR, "guide.html"), "r", encoding="utf-8") as fh:
            guide = fh.read()
        self.assertIn("Test Mic (2s)", guide)
        self.assertIn("Auto-Detect Mic", guide)
        self.assertIn("Add Sample (+1)", guide)
        self.assertIn("VoiceAuthService", guide)

        with open(os.path.join(BASE_DIR, "README.md"), "r", encoding="utf-8") as fh:
            readme = fh.read()
        with open(os.path.join(BASE_DIR, "CHANGELOG.md"), "r", encoding="utf-8") as fh:
            changelog = fh.read()
        self.assertIn("VoiceAuth-Setup.exe", readme)
        self.assertIn("guide.html", readme)
        self.assertTrue(re.search(r"## \[Unreleased\]", changelog))

    def test_release_deployment_qa_checks_pass(self):
        """Issue 43: Verify full web portal, docs, and bundler QA checks pass."""
        from scripts.verify_release_deployment import check_docs_portal, check_opensource_and_workflows

        self.assertTrue(check_docs_portal())
        self.assertTrue(check_opensource_and_workflows())

    def test_local_portal_manifest_exposes_zip_and_sha(self):
        """Verify serve_portal.ensure_local_dist provides a working local download manifest."""
        import tempfile
        from scripts.serve_portal import ensure_local_dist

        with tempfile.TemporaryDirectory() as tmp:
            manifest = ensure_local_dist(tmp)
            self.assertEqual(manifest["mode"], "local")
            self.assertIsNotNone(manifest["zip"])
            self.assertTrue(manifest["zip"]["available"])
            self.assertGreater(manifest["zip"]["size"], 0)
            self.assertIsNotNone(manifest["sha"])

    def test_local_portal_supports_head_and_byte_ranges(self):
        """Verify serve_portal supports HEAD probes and 206 byte-range downloads cleanly."""
        import functools
        import http.client
        import http.server
        import threading
        from scripts.serve_portal import DOCS_DIR, PortalRequestHandler, ensure_local_dist

        ensure_local_dist()
        handler = functools.partial(PortalRequestHandler, directory=DOCS_DIR)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("HEAD", "/downloads/VoiceAuth-Win11-Setup.zip")
            head_res = conn.getresponse()
            head_res.read()
            self.assertEqual(head_res.status, 200)
            self.assertEqual(head_res.getheader("Accept-Ranges"), "bytes")
            self.assertEqual(head_res.getheader("X-Content-Type-Options"), "nosniff")

            conn.request("GET", "/downloads/VoiceAuth-Win11-Setup.zip", headers={"Range": "bytes=0-15"})
            range_res = conn.getresponse()
            chunk = range_res.read()
            self.assertEqual(range_res.status, 206)
            self.assertEqual(len(chunk), 16)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_portal_pages_enforce_strict_csp_and_no_inline_scripts(self):
        """Verify all portal HTML pages ship strict CSP and zero inline script execution."""
        for page in ("index.html", "guide.html", "contribute.html"):
            with open(os.path.join(DOCS_DIR, page), "r", encoding="utf-8") as fh:
                html = fh.read()
            self.assertIn('http-equiv="Content-Security-Policy"', html)
            self.assertIn("script-src 'self'", html)
            self.assertIn("object-src 'none'", html)
            self.assertIn('name="referrer" content="no-referrer"', html)


if __name__ == "__main__":
    unittest.main()
