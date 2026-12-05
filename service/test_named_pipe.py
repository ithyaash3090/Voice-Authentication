"""
Unit & Integration Tests for Issue 06:
Windows Background Service Daemon & Named Pipe Server (\\.\\pipe\\VoiceAuthPipe)
Validates connection latency (< 5 ms) and protocol commands.
"""

import os
import subprocess
import sys
import time
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


class TestNamedPipeServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Compile and start VoiceAuthService in console test mode."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        service_dir = os.path.join(base_dir, "service")
        cls.exe_path = os.path.join(service_dir, "VoiceAuthService.exe")

        # Compile executable
        csc = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
        cmd = [
            csc,
            "/nologo",
            "/target:exe",
            f"/out:{cls.exe_path}",
            "/r:System.ServiceProcess.dll",
            "/r:System.Configuration.Install.dll",
            "/r:System.Core.dll",
            "/r:System.dll",
            "/r:System.Security.dll",
            os.path.join(service_dir, "CredentialVault.cs"),
            os.path.join(service_dir, "NamedPipeServer.cs"),
            os.path.join(service_dir, "AudioSessionCapture.cs"),
            os.path.join(service_dir, "VoiceAuthService.cs"),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Compilation failed: {res.stderr}")

        # Start service in console mode
        cls.proc = subprocess.Popen(
            [cls.exe_path, "--console"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        time.sleep(0.5)  # Wait for pipe server to bind

    @classmethod
    def tearDownClass(cls):
        """Terminate the background service daemon."""
        if cls.proc and cls.proc.poll() is None:
            cls.proc.terminate()
            try:
                cls.proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                cls.proc.kill()

    def _send_command(self, command: str) -> str:
        """Helper to open named pipe, send command, read response, and close."""
        pipe_path = r"\\.\pipe\VoiceAuthPipe"
        with open(pipe_path, "r+b", buffering=0) as pipe:
            pipe.write((command.strip() + "\n").encode("utf-8"))
            response = pipe.readline().decode("utf-8").strip()
            return response

    def test_pipe_connection_latency_under_5ms(self):
        """Verify acceptance criteria: Client pipe connections within 5 ms."""
        pipe_path = r"\\.\pipe\VoiceAuthPipe"
        latencies_ms = []

        for _ in range(10):
            time.sleep(0.02)  # Allow server thread to cycle Disconnect/WaitForConnection
            t0 = time.perf_counter()
            with open(pipe_path, "r+b", buffering=0) as pipe:
                t1 = time.perf_counter()
                latencies_ms.append((t1 - t0) * 1000.0)
                pipe.write(b"CMD:STATUS\n")
                _ = pipe.readline()

        median_latency = sorted(latencies_ms)[len(latencies_ms) // 2]
        print(f"\n[Benchmark] Named Pipe connect latency: Median={median_latency:.2f} ms, Min={min(latencies_ms):.2f} ms")
        self.assertLess(median_latency, 5.0, f"Median connection latency {median_latency:.2f} ms exceeds 5 ms threshold!")

    def test_command_start_listen(self):
        """Verify CMD:START_LISTEN transitions daemon to STATUS:LISTENING."""
        resp = self._send_command("CMD:START_LISTEN")
        self.assertEqual(resp, "STATUS:LISTENING")

    def test_command_cancel(self):
        """Verify CMD:CANCEL resets daemon to STATUS:READY."""
        resp = self._send_command("CMD:CANCEL")
        self.assertEqual(resp, "STATUS:READY")

    def test_command_status_ping(self):
        """Verify CMD:STATUS and CMD:PING return STATUS:READY."""
        self.assertEqual(self._send_command("CMD:STATUS"), "STATUS:READY")
        self.assertEqual(self._send_command("CMD:PING"), "STATUS:READY")

    def test_unknown_command(self):
        """Verify unknown command yields structured error response."""
        resp = self._send_command("CMD:FOOBAR_INVALID")
        self.assertEqual(resp, "STATUS:ERROR:UNKNOWN_COMMAND")

    def test_preflight_pipe_probe_reports_ready(self):
        """Issue 31: Verify Named Pipe health probe succeeds against active server."""
        from scripts.lockscreen_diagnostics import probe_named_pipe

        item = probe_named_pipe()
        self.assertTrue(item.ok, item.detail)
        self.assertEqual(item.status_code, "PIPE_READY")


if __name__ == "__main__":
    unittest.main()
