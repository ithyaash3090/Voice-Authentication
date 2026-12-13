import io
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from scripts.verify_release_deployment import check_release_version

BOGUS = "v9999.99.99"


class TestReleaseVersion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.raw = (root / "VERSION").read_text(encoding="utf-8").strip()
        cls.ver = cls.raw.lstrip("v")
        cls.html = (root / "docs" / "index.html").read_text(encoding="utf-8")
        cls.js = (root / "docs" / "app.js").read_text(encoding="utf-8")

    def _run(self, raw, html, js):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = check_release_version(raw, html, js)
        return ok, buf.getvalue()

    def test_current_release_succeeds_despite_historical_tags(self):
        ok, out = self._run(self.raw, self.html, self.js)
        self.assertTrue(ok, out)
        self.assertNotIn("[FAIL]", out)

    def test_drift_cases(self):
        v_tag = f"v{self.ver}"
        asset_re = rf"<(?=[a-zA-Z][^>]*data-latest-asset)[^>]*{re.escape(v_tag)}[^>]*>"
        asset_html = re.sub(asset_re, lambda m: m.group(0).replace(v_tag, BOGUS), self.html, count=1)
        cases = [
            ("version_drift", BOGUS, self.html, self.js, "docs/index.html"),
            ("html_strong_drift", self.raw, self.html.replace(f"<strong>{v_tag}</strong>", f"<strong>{BOGUS}</strong>", 1), self.js, "docs/index.html"),
            ("js_title_drift", self.raw, self.html, self.js.replace(f"{v_tag} (Latest)", f"{BOGUS} (Latest)", 1), "docs/app.js"),
            ("js_title_suffix_digit", self.raw, self.html, self.js.replace(f"{v_tag} (Latest)", f"{v_tag}0 (Latest)", 1), "docs/app.js"),
            ("single_asset_drift", self.raw, asset_html, self.js, "docs/index.html"),
        ]
        for name, raw, html, js, expected_file in cases:
            with self.subTest(name=name):
                if name != "version_drift":
                    self.assertNotEqual((html, js), (self.html, self.js))
                ok, out = self._run(raw, html, js)
                self.assertFalse(ok)
                self.assertIn("[FAIL]", out)
                self.assertIn(expected_file, out)


if __name__ == "__main__":
    unittest.main()
