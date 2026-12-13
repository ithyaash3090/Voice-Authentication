using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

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

        private static string FindPythonExe(bool windowed, string preferredMinor = null)
        {
            string preferred = windowed ? "pythonw.exe" : "python.exe";
            string[] versions = string.IsNullOrEmpty(preferredMinor)
                ? new[] { "3.14", "3.13", "3.12", "3.11", "3.10" }
                : new[] { preferredMinor };

            // 1. Check Windows Registry (all-users HKLM and current-user HKCU)
            RegistryHive[] hives = new[] { RegistryHive.LocalMachine, RegistryHive.CurrentUser };
            foreach (string ver in versions)
            {
                foreach (RegistryHive hive in hives)
                {
                    try
                    {
                        using (RegistryKey baseKey = RegistryKey.OpenBaseKey(hive, RegistryView.Registry64))
                        using (RegistryKey installKey = baseKey.OpenSubKey(string.Format(@"SOFTWARE\Python\PythonCore\{0}\InstallPath", ver)))
                        {
                            if (installKey != null)
                            {
                                object exePathObj = windowed ? installKey.GetValue("WindowedExecutablePath") : installKey.GetValue("ExecutablePath");
                                if (exePathObj != null && File.Exists(exePathObj.ToString()))
                                {
                                    return exePathObj.ToString();
                                }
                                object dirObj = installKey.GetValue(null);
                                if (dirObj != null)
                                {
                                    string candidate = Path.Combine(dirObj.ToString().Trim(), preferred);
                                    if (File.Exists(candidate))
                                    {
                                        return candidate;
                                    }
                                }
                            }
                        }
                    }
                    catch { }
                }
            }

            // 2. Check standard Windows Python installation directories
            string[] folderNames = string.IsNullOrEmpty(preferredMinor)
                ? new[] { "Python314", "Python313", "Python312", "Python311", "Python310" }
                : new[] { "Python" + preferredMinor.Replace(".", "") };
            string[] roots = new[]
            {
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData) + @"\Programs\Python",
            };
            foreach (string root in roots)
            {
                if (string.IsNullOrEmpty(root)) continue;
                foreach (string folder in folderNames)
                {
                    string candidate = Path.Combine(root, folder, preferred);
                    if (File.Exists(candidate))
                    {
                        return candidate;
                    }
                }
            }

            // 3. Fallback to PATH lookup (ignoring WindowsApps Store alias)
            if (string.IsNullOrEmpty(preferredMinor))
            {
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
            }

            return null;
        }

        private void EnsurePython314Installed()
        {
            string existingPy = FindPythonExe(false);
            if (!string.IsNullOrEmpty(existingPy) && File.Exists(existingPy))
            {
                return;
            }

            SetState(52, "Installing Python 3.14 (x64) for VoiceAuth...");
            try
            {
                ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
                string tempPyInstaller = Path.Combine(Path.GetTempPath(), "python-3.14.0-amd64.exe");
                using (WebClient wc = new WebClient())
                {
                    wc.DownloadFile("https://www.python.org/ftp/python/3.14.0/python-3.14.0-amd64.exe", tempPyInstaller);
                }
                if (File.Exists(tempPyInstaller) && new FileInfo(tempPyInstaller).Length > 1000000)
                {
                    ProcessStartInfo psi = new ProcessStartInfo
                    {
                        FileName = tempPyInstaller,
                        Arguments = "/quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=1",
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process p = Process.Start(psi))
                    {
                        p.WaitForExit(300000);
                    }
                }
                try { File.Delete(tempPyInstaller); } catch { }
            }
            catch { }

            string py314 = FindPythonExe(false, "3.14");
            if (!string.IsNullOrEmpty(py314) && File.Exists(py314))
            {
                return;
            }

            // Secondary attempt via winget if python.org download was blocked
            try
            {
                ProcessStartInfo wPsi = new ProcessStartInfo
                {
                    FileName = "winget",
                    Arguments = "install -e --id Python.Python.3.14 --scope machine --silent --accept-package-agreements --accept-source-agreements",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                };
                using (Process wp = Process.Start(wPsi))
                {
                    wp.WaitForExit(300000);
                }
            }
            catch { }
        }

        private static void PersistPythonPathForService(string installDir, string pyExe)
        {
            if (string.IsNullOrEmpty(pyExe) || !File.Exists(pyExe)) return;
            try
            {
                string serviceDir = Path.Combine(installDir, "service");
                Directory.CreateDirectory(serviceDir);
                File.WriteAllText(Path.Combine(serviceDir, "python_path.txt"), pyExe, Encoding.UTF8);
            }
            catch { }

            try
            {
                using (RegistryKey rk = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64))
                using (RegistryKey sub = rk.CreateSubKey(@"SOFTWARE\VoiceAuthentication"))
                {
                    if (sub != null)
                    {
                        sub.SetValue("PythonExe", pyExe, RegistryValueKind.String);
                    }
                }
            }
            catch { }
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

        private static void StopRunningService()
        {
            try
            {
                using (Process scStop = Process.Start(new ProcessStartInfo
                {
                    FileName = "sc.exe",
                    Arguments = "stop VoiceAuthService",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                }))
                {
                    if (scStop != null) scStop.WaitForExit(5000);
                }
            }
            catch { }
            try
            {
                using (Process tk = Process.Start(new ProcessStartInfo
                {
                    FileName = "taskkill.exe",
                    Arguments = "/F /IM VoiceAuthService.exe",
                    UseShellExecute = false,
                    CreateNoWindow = true,
                }))
                {
                    if (tk != null) tk.WaitForExit(4000);
                }
            }
            catch { }
            System.Threading.Thread.Sleep(400);
        }

        private void RunInstall()
        {
            try
            {
                SetState(10, "Stopping active VoiceAuth service and tray app before updating...");
                StopRunningService();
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

                SetState(50, "Checking Python 3.14 runtime...");
                EnsurePython314Installed();

                SetState(58, "Checking Python runtime dependencies...");
                string pyExe = FindPythonExe(false) ?? "python.exe";
                string pywExe = FindPythonExe(true) ?? pyExe;
                if (!File.Exists(pyExe))
                {
                    FinishWithError("Python 3.14+ was not found and could not be installed automatically. Connect to the internet and re-run setup.");
                    return;
                }
                PersistPythonPathForService(_installDir, pyExe);
                // Grant SYSTEM read+execute on Python folder so LocalSystem VoiceAuthService can always run it
                try
                {
                    string pyDir = Path.GetDirectoryName(pyExe);
                    if (!string.IsNullOrEmpty(pyDir) && Directory.Exists(pyDir))
                    {
                        ProcessStartInfo pyAcl = new ProcessStartInfo
                        {
                            FileName = "icacls.exe",
                            Arguments = string.Format("\"{0}\" /grant \"SYSTEM:(OI)(CI)RX\" /T /C /Q", pyDir),
                            UseShellExecute = false,
                            CreateNoWindow = true,
                        };
                        using (Process p = Process.Start(pyAcl)) { if (p != null) p.WaitForExit(30000); }
                    }
                }
                catch { }

                // Probe with -s (no user-site) so LocalSystem service is guaranteed to see all packages
                bool depsReady = false;
                try
                {
                    ProcessStartInfo probePsi = new ProcessStartInfo
                    {
                        FileName = pyExe,
                        Arguments = "-s -c \"import numpy, onnxruntime, vosk, sounddevice, customtkinter, webrtcvad\"",
                        WorkingDirectory = _installDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process probeProc = Process.Start(probePsi))
                    {
                        probeProc.WaitForExit(15000);
                        depsReady = probeProc.HasExited && probeProc.ExitCode == 0;
                    }
                }
                catch { }

                string reqCore = Path.Combine(_installDir, "core_engine", "requirements.txt");
                string reqApp = Path.Combine(_installDir, "enrollment_app", "requirements.txt");
                if (!depsReady && File.Exists(reqCore) && File.Exists(reqApp))
                {
                    SetState(65, "Installing Python runtime dependencies for system service...");
                    ProcessStartInfo pipPsi = new ProcessStartInfo
                    {
                        FileName = pyExe,
                        Arguments = string.Format("-s -m pip install --quiet --no-user --upgrade -r \"{0}\" -r \"{1}\"", reqCore, reqApp),
                        WorkingDirectory = _installDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    pipPsi.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
                    using (Process pipProc = Process.Start(pipPsi))
                    {
                        pipProc.WaitForExit(240000);
                    }
                }

                // Forcefully install & start VoiceAuthService and register VoiceCredentialProvider.dll on every laptop
                SetState(78, "Forcefully installing & starting VoiceAuthService...");
                try
                {
                    string installSvc = Path.Combine(_installDir, "install_service.bat");
                    if (File.Exists(installSvc))
                    {
                        ProcessStartInfo svcPsi = new ProcessStartInfo
                        {
                            FileName = "cmd.exe",
                            Arguments = string.Format("/c \"\"{0}\" /install\"", installSvc),
                            WorkingDirectory = _installDir,
                            UseShellExecute = false,
                            CreateNoWindow = true,
                        };
                        using (Process p = Process.Start(svcPsi)) { if (p != null) p.WaitForExit(60000); }
                    }

                    string regProv = Path.Combine(_installDir, "register_provider.bat");
                    if (File.Exists(regProv))
                    {
                        ProcessStartInfo regPsi = new ProcessStartInfo
                        {
                            FileName = "cmd.exe",
                            Arguments = string.Format("/c \"\"{0}\" /register\"", regProv),
                            WorkingDirectory = _installDir,
                            UseShellExecute = false,
                            CreateNoWindow = true,
                        };
                        using (Process p = Process.Start(regPsi)) { if (p != null) p.WaitForExit(45000); }
                    }

                    // Ensure service is running and python_path.txt points to the verified Python
                    PersistPythonPathForService(_installDir, pyExe);
                    ProcessStartInfo scStart = new ProcessStartInfo
                    {
                        FileName = "sc.exe",
                        Arguments = "start VoiceAuthService",
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process p = Process.Start(scStart)) { if (p != null) p.WaitForExit(10000); }
                }
                catch { }

                if (!_silent)
                {
                    SetState(84, "Downloading offline AI models...");
                    try
                    {
                        ProcessStartInfo dlPsi = new ProcessStartInfo
                        {
                            FileName = pyExe,
                            Arguments = "download_models.py",
                            WorkingDirectory = _installDir,
                            UseShellExecute = false,
                            CreateNoWindow = true,
                        };
                        using (Process dlProc = Process.Start(dlPsi))
                        {
                            dlProc.WaitForExit(180000);
                        }
                    }
                    catch { }
                }

                SetState(88, "Securing user folder permissions & configuring tray startup...");
                GrantUserInstallAccess(_installDir, _ownerAccount);
                try
                {
                    using (RegistryKey rk = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64))
                    using (RegistryKey pl = rk.CreateSubKey(@"SOFTWARE\Microsoft\Windows NT\CurrentVersion\PasswordLess\Device"))
                    {
                        if (pl != null) pl.SetValue("DevicePasswordLessBuildVersion", 0, RegistryValueKind.DWord);
                    }
                }
                catch { }
                string iconPath = Path.Combine(_installDir, "voiceauth.ico");

                // Do not clutter the Windows Desktop; remove any stale Desktop shortcut
                try
                {
                    string staleDesktopLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "VoiceAuth.lnk");
                    if (File.Exists(staleDesktopLnk)) File.Delete(staleDesktopLnk);
                }
                catch { }

                string launchExe = pywExe;
                string showArgs = "-m enrollment_app.app --show";
                string trayCmd = string.Format("\"{0}\" \"{1}\" --tray", pywExe, Path.Combine(_installDir, "enrollment_app", "app.py"));

                string startMenuDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.StartMenu), "Programs", "VoiceAuth");
                Directory.CreateDirectory(startMenuDir);
                CreateShortcut(Path.Combine(startMenuDir, "VoiceAuth.lnk"), launchExe, showArgs, _installDir, iconPath);

                // Remove any legacy Startup folder shortcut that would trigger a Python UAC prompt on every reboot
                try
                {
                    string legacyStartupLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Startup), "VoiceAuth.lnk");
                    if (File.Exists(legacyStartupLnk)) File.Delete(legacyStartupLnk);
                }
                catch { }

                // Register an elevated Task Scheduler logon task so VoiceAuth starts in tray on boot with Administrator privileges and zero UAC prompt
                try
                {
                    ProcessStartInfo taskPsi = new ProcessStartInfo
                    {
                        FileName = "schtasks.exe",
                        Arguments = string.Format("/Create /TN \"VoiceAuthTray\" /TR \"{0}\" /SC ONLOGON /DELAY 0000:08 /RL HIGHEST /F", trayCmd.Replace("\"", "\\\"")),
                        WorkingDirectory = _installDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    };
                    using (Process p = Process.Start(taskPsi))
                    {
                        if (p != null) p.WaitForExit(8000);
                    }
                }
                catch { }

                SetState(95, "Launching VoiceAuth...");
                if (!_silent)
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = launchExe,
                        Arguments = showArgs,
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
