using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("VoiceAuth for Windows 11 Setup")]
[assembly: AssemblyDescription("Offline voice biometric authentication installer for Windows 11 x64.")]
[assembly: AssemblyCompany("Voice Authentication Contributors")]
[assembly: AssemblyProduct("VoiceAuth for Windows 11")]
[assembly: AssemblyCopyright("MIT License - Voice Authentication Contributors")]
[assembly: AssemblyVersion("3.0.0.0")]
[assembly: AssemblyFileVersion("3.0.0.0")]
[assembly: ComVisible(false)]

namespace VoiceAuth.Installer
{
    public class SetupForm : Form
    {
        private readonly ProgressBar _progress;
        private readonly Label _titleLabel;
        private readonly Label _statusLabel;
        private readonly Button _actionBtn;
        private readonly string _installDir;
        private readonly string _ownerAccount;
        private readonly bool _silent;

        public SetupForm(bool silent, string targetDir = null, string ownerAccount = null)
        {
            _silent = silent;
            _ownerAccount = !string.IsNullOrEmpty(ownerAccount)
                ? ownerAccount
                : (Environment.UserDomainName + "\\" + Environment.UserName);
            _installDir = !string.IsNullOrEmpty(targetDir)
                ? Path.GetFullPath(targetDir)
                : Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
                    "VoiceAuth"
                );

            Text = "VoiceAuth for Windows 11 Setup";
            Size = new Size(480, 220);
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            BackColor = Color.FromArgb(24, 28, 34);
            ForeColor = Color.FromArgb(243, 245, 248);
            Font = new Font("Segoe UI", 9.5f);

            _titleLabel = new Label
            {
                Text = "Installing VoiceAuth for Windows 11",
                Font = new Font("Segoe UI", 13f, FontStyle.Bold),
                Location = new Point(22, 20),
                Size = new Size(420, 28),
                ForeColor = Color.White,
            };

            _statusLabel = new Label
            {
                Text = "Preparing runtime files and desktop shortcuts...",
                Location = new Point(22, 56),
                Size = new Size(420, 42),
                ForeColor = Color.FromArgb(165, 174, 190),
            };

            _progress = new ProgressBar
            {
                Location = new Point(22, 108),
                Size = new Size(420, 18),
                Style = ProgressBarStyle.Continuous,
                Maximum = 100,
                Value = 5,
            };

            _actionBtn = new Button
            {
                Text = "Cancel",
                Location = new Point(342, 140),
                Size = new Size(100, 30),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(38, 43, 53),
                ForeColor = Color.White,
            };
            _actionBtn.Click += delegate { Close(); };

            Controls.Add(_titleLabel);
            Controls.Add(_statusLabel);
            Controls.Add(_progress);
            Controls.Add(_actionBtn);

            Shown += delegate { BeginInstall(); };
        }

        private void SetState(int pct, string msg)
        {
            if (InvokeRequired)
            {
                BeginInvoke((Action)(() => SetState(pct, msg)));
                return;
            }
            _progress.Value = Math.Max(0, Math.Min(100, pct));
            _statusLabel.Text = msg;
        }

        private void FinishWithError(string error)
        {
            if (InvokeRequired)
            {
                BeginInvoke((Action)(() => FinishWithError(error)));
                return;
            }
            _titleLabel.Text = "Setup Encountered an Issue";
            _statusLabel.Text = error;
            _actionBtn.Text = "Close";
            if (!_silent)
            {
                MessageBox.Show(this, error, "VoiceAuth Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private void FinishSuccess()
        {
            if (InvokeRequired)
            {
                BeginInvoke((Action)FinishSuccess);
                return;
            }
            SetState(100, "VoiceAuth installed cleanly. Opening VoiceAuth desktop app...");
            Close();
        }

        private void BeginInstall()
        {
            Thread worker = new Thread(RunInstall) { IsBackground = true };
            worker.Start();
        }

        private static string FindPythonExe(bool windowed)
        {
            string preferred = windowed ? "pythonw.exe" : "python.exe";
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = "where.exe",
                    Arguments = preferred,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    CreateNoWindow = true,
                };
                using (Process p = Process.Start(psi))
                {
                    string output = p.StandardOutput.ReadToEnd();
                    p.WaitForExit(3000);
                    foreach (string line in output.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        string trimmed = line.Trim();
                        if (File.Exists(trimmed) && !trimmed.Contains("WindowsApps"))
                        {
                            return trimmed;
                        }
                    }
                }
            }
            catch { }
            return preferred;
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string arguments, string workingDir, string iconPath)
        {
            string safeScript = string.Format(
                "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('{0}'); " +
                "$s.TargetPath = '{1}'; $s.Arguments = '{2}'; $s.WorkingDirectory = '{3}'; " +
                "if (Test-Path '{4}') {{ $s.IconLocation = '{4}' }}; $s.Save()",
                shortcutPath.Replace("'", "''"),
                targetPath.Replace("'", "''"),
                arguments.Replace("'", "''"),
                workingDir.Replace("'", "''"),
                (iconPath ?? "").Replace("'", "''")
            );
            ProcessStartInfo psi = new ProcessStartInfo
            {
                FileName = "powershell.exe",
                Arguments = "-NoProfile -ExecutionPolicy Bypass -Command \"" + safeScript.Replace("\"", "\\\"") + "\"",
                UseShellExecute = false,
                CreateNoWindow = true,
            };
            using (Process p = Process.Start(psi))
            {
                p.WaitForExit(8000);
            }
        }

        private static void GrantUserInstallAccess(string installDir, string ownerAccount)
        {
            try
            {
                string grantArgs = string.Format(
                    "\"{0}\" /grant \"{1}:(OI)(CI)F\" /grant \"SYSTEM:(OI)(CI)F\" /T /C /Q",
                    installDir,
                    ownerAccount
                );
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = "icacls.exe",
                    Arguments = grantArgs,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                };
                using (Process p = Process.Start(psi))
                {
                    p.WaitForExit(15000);
                }
            }
            catch { }
        }

        private static void StopRunningTrayApp()
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = "powershell.exe",
                    Arguments = "-NoProfile -ExecutionPolicy Bypass -Command \"Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'VoiceAuth.exe') -or ($_.Name -match '^pythonw?\\.exe$' -and $_.CommandLine -like '*enrollment_app*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }\"",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                };
                using (Process p = Process.Start(psi))
                {
                    p.WaitForExit(5000);
                }
            }
            catch { }
        }

        private void RunInstall()
        {
            try
            {
                SetState(10, "Closing any active VoiceAuth tray window before updating...");
                StopRunningTrayApp();
                SetState(15, "Extracting VoiceAuth files to " + _installDir + "...");
                Directory.CreateDirectory(_installDir);
                GrantUserInstallAccess(_installDir, _ownerAccount);
                string tempZip = Path.Combine(Path.GetTempPath(), "voiceauth_payload_" + Guid.NewGuid().ToString("N") + ".zip");
                using (Stream res = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip"))
                {
                    if (res == null)
                    {
                        FinishWithError("Embedded installation payload is missing.");
                        return;
                    }
                    using (FileStream fs = File.Create(tempZip))
                    {
                        res.CopyTo(fs);
                    }
                }

                using (ZipArchive archive = ZipFile.OpenRead(tempZip))
                {
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        if (string.IsNullOrEmpty(entry.Name)) continue;
                        string destPath = Path.GetFullPath(Path.Combine(_installDir, entry.FullName));
                        if (!destPath.StartsWith(_installDir, StringComparison.OrdinalIgnoreCase)) continue;
                        Directory.CreateDirectory(Path.GetDirectoryName(destPath));
                        try
                        {
                            entry.ExtractToFile(destPath, true);
                        }
                        catch (IOException)
                        {
                            // Keep running binaries untouched if already active in memory
                        }
                    }
                }
                try { File.Delete(tempZip); } catch { }

                SetState(55, "Checking Python runtime dependencies...");
                string pyExe = FindPythonExe(false);
                string pywExe = FindPythonExe(true);
                bool depsReady = false;
                try
                {
                    ProcessStartInfo probePsi = new ProcessStartInfo
                    {
                        FileName = pyExe,
                        Arguments = "-c \"import numpy, onnxruntime, vosk, sounddevice, customtkinter, webrtcvad\"",
                        WorkingDirectory = _installDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process probeProc = Process.Start(probePsi))
                    {
                        probeProc.WaitForExit(10000);
                        depsReady = probeProc.HasExited && probeProc.ExitCode == 0;
                    }
                }
                catch { }

                string reqCore = Path.Combine(_installDir, "core_engine", "requirements.txt");
                string reqApp = Path.Combine(_installDir, "enrollment_app", "requirements.txt");
                if (!depsReady && File.Exists(reqCore) && File.Exists(reqApp))
                {
                    SetState(60, "Installing Python runtime dependencies...");
                    ProcessStartInfo pipPsi = new ProcessStartInfo
                    {
                        FileName = pyExe,
                        Arguments = string.Format("-m pip install --quiet -r \"{0}\" -r \"{1}\"", reqCore, reqApp),
                        WorkingDirectory = _installDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process pipProc = Process.Start(pipPsi))
                    {
                        pipProc.WaitForExit(180000);
                    }
                }

                SetState(75, "Securing user folder permissions & configuring tray startup...");
                GrantUserInstallAccess(_installDir, _ownerAccount);
                string iconPath = Path.Combine(_installDir, "voiceauth.ico");

                // Do not clutter the Windows Desktop; remove any stale Desktop shortcut
                try
                {
                    string staleDesktopLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "VoiceAuth.lnk");
                    if (File.Exists(staleDesktopLnk)) File.Delete(staleDesktopLnk);
                }
                catch { }

                string startMenuDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.StartMenu), "Programs", "VoiceAuth");
                Directory.CreateDirectory(startMenuDir);
                CreateShortcut(Path.Combine(startMenuDir, "VoiceAuth.lnk"), pywExe, "-m enrollment_app.app", _installDir, iconPath);

                // Register Start-in-Tray shortcut in Windows Startup folder (G-Helper style)
                string startupLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Startup), "VoiceAuth.lnk");
                CreateShortcut(startupLnk, pywExe, "-m enrollment_app.app", _installDir, iconPath);

                SetState(95, "Launching VoiceAuth...");
                if (!_silent)
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = pywExe,
                        Arguments = "-m enrollment_app.app",
                        WorkingDirectory = _installDir,
                        UseShellExecute = true,
                    });
                }
                FinishSuccess();
            }
            catch (Exception ex)
            {
                FinishWithError("Setup failed: " + ex.Message);
            }
        }
    }

    internal static class Program
    {
        private static bool IsAdministrator()
        {
            WindowsIdentity id = WindowsIdentity.GetCurrent();
            WindowsPrincipal principal = new WindowsPrincipal(id);
            return principal.IsInRole(WindowsBuiltInRole.Administrator);
        }

        [STAThread]
        private static int Main(string[] args)
        {
            bool silent = false;
            string targetDir = null;
            string ownerAccount = Environment.UserDomainName + "\\" + Environment.UserName;
            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                if (string.Equals(a, "/VERYSILENT", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(a, "/SILENT", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(a, "--extract-only", StringComparison.OrdinalIgnoreCase))
                {
                    silent = true;
                }
                else if (a.StartsWith("--target=", StringComparison.OrdinalIgnoreCase))
                {
                    targetDir = a.Substring("--target=".Length).Trim('"');
                }
                else if (string.Equals(a, "--target", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
                {
                    targetDir = args[++i].Trim('"');
                }
                else if (string.Equals(a, "--owner", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
                {
                    ownerAccount = args[++i].Trim('"');
                }
            }

            if (!silent && !IsAdministrator())
            {
                try
                {
                    StringBuilder extra = new StringBuilder();
                    if (!string.IsNullOrEmpty(targetDir))
                    {
                        extra.AppendFormat("--target \"{0}\" ", targetDir);
                    }
                    extra.AppendFormat("--owner \"{0}\"", ownerAccount);
                    ProcessStartInfo psi = new ProcessStartInfo
                    {
                        FileName = Application.ExecutablePath,
                        Arguments = extra.ToString(),
                        Verb = "runas",
                        UseShellExecute = true,
                    };
                    Process.Start(psi);
                    return 0;
                }
                catch
                {
                    // Continue cleanly if user declined UAC; in-app elevation handles service steps later
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm(silent, targetDir, ownerAccount));
            return 0;
        }
    }
}
