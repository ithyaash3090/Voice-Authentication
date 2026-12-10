"""Unit tests for on-demand enroll_worker.py used by native C# VoiceAuth.exe."""

import json
import os
import subprocess
import sys
import unittest


class TestEnrollWorker(unittest.TestCase):
    def test_list_mics_outputs_valid_json(self):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        worker = os.path.join(base_dir, "enrollment_app", "enroll_worker.py")
        res = subprocess.run(
            [sys.executable, worker, "list-mics"],
            capture_output=True,
            text=True,
            cwd=base_dir,
            timeout=20,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout.strip().splitlines()[-1])
        self.assertTrue(data["ok"])
        self.assertIn("devices", data)
        self.assertIn("indices", data)


if __name__ == "__main__":
    unittest.main()
