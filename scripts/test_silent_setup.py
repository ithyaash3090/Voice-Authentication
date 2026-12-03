"""Unit tests for scripts/silent_setup.py (Issue 29)."""

import os
import subprocess
import tempfile
import unittest

from scripts.silent_setup import (
    CREATE_NO_WINDOW,
    install_service_silent,
    register_provider_silent,
    restart_service_silent,
    run_full_silent_setup,
    run_silent,
    unregister_provider_silent,
)


class FakeRunner:
    def __init__(self, fail_on_prefix=None):
        self.calls = []
        self.fail_on_prefix = fail_on_prefix or []

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        rc = 0
        for prefix in self.fail_on_prefix:
            if cmd[: len(prefix)] == prefix:
                rc = 5
        return subprocess.CompletedProcess(cmd, rc, stdout="ok", stderr="err" if rc else "")


class TestSilentSetupEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name
        os.makedirs(os.path.join(self.base, "service"), exist_ok=True)
        os.makedirs(os.path.join(self.base, "credential_provider"), exist_ok=True)
        with open(os.path.join(self.base, "service", "VoiceAuthService.exe"), "wb") as f:
            f.write(b"MZ")
        with open(os.path.join(self.base, "credential_provider", "VoiceCredentialProvider.dll"), "wb") as f:
            f.write(b"MZ")

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_silent_uses_no_window_on_windows(self):
        runner = FakeRunner()
        run_silent(["echo", "hi"], cwd=self.base, runner=runner)
        self.assertEqual(len(runner.calls), 1)
        if os.name == "nt":
            self.assertEqual(runner.calls[0][1].get("creationflags"), CREATE_NO_WINDOW)

    def test_full_silent_setup_streams_progress_and_succeeds(self):
        runner = FakeRunner()
        events = []
        ok, msg = run_full_silent_setup(base_dir=self.base, progress_cb=events.append, runner=runner)
        self.assertTrue(ok, msg)
        self.assertGreaterEqual(len(events), 8)
        self.assertTrue(os.path.exists(os.path.join(self.base, "service", "python_path.txt")))
        self.assertAlmostEqual(events[-1].percent, 100.0, delta=0.1)

    def test_install_service_reports_failure_cleanly(self):
        runner = FakeRunner(fail_on_prefix=[["sc", "create"]])
        events = []
        ok, msg = install_service_silent(base_dir=self.base, progress_cb=events.append, runner=runner)
        self.assertFalse(ok)
        self.assertTrue(any(e.is_error for e in events))

    def test_register_unregister_and_restart_silent(self):
        runner = FakeRunner()
        ok1, _ = register_provider_silent(base_dir=self.base, runner=runner)
        ok2, _ = restart_service_silent(base_dir=self.base, runner=runner)
        ok3, _ = unregister_provider_silent(base_dir=self.base, runner=runner)
        self.assertTrue(ok1 and ok2 and ok3)


if __name__ == "__main__":
    unittest.main()
