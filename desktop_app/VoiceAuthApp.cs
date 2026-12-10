using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.ServiceProcess;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace VoiceAuthDesktop
{
    internal static class NativeMethods
    {
        [DllImport("dwmapi.dll")]
        internal static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        internal static extern bool LogonUserW(
            string lpszUsername,
            string lpszDomain,
            string lpszPassword,
            int dwLogonType,
            int dwLogonProvider,
            out IntPtr phToken);

        [DllImport("kernel32.dll", SetLastError = true)]
        internal static extern bool CloseHandle(IntPtr hObject);
    }

    internal static class Program
    {
        private const string MutexName = "Local\\VoiceAuthTraySingleInstance";
        private const string ShowEventName = "Local\\VoiceAuthTrayShowEvent";

        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool startMinimized = true;
            string initialTab = "overview";
            for (int i = 0; i < args.Length; i++)
            {
                string a = (args[i] ?? "").Trim().ToLowerInvariant();
                if (a == "--show") startMinimized = false;
                else if (a == "--tray" || a == "--minimized") startMinimized = true;
                else if (a == "--tab" && i + 1 < args.Length) initialTab = (args[++i] ?? "overview").Trim().ToLowerInvariant();
            }

            bool createdNew = false;
            Mutex mutex = null;
            EventWaitHandle showEvent = null;
            try
            {
                mutex = new Mutex(false, MutexName, out createdNew);
                showEvent = new EventWaitHandle(false, EventResetMode.AutoReset, ShowEventName);
                if (!createdNew)
                {
                    showEvent.Set();
                    return;
                }
            }
            catch { }

            using (var form = new VoiceAuthForm(startMinimized, initialTab, showEvent))
            {
                Application.Run(form);
            }

            if (showEvent != null) try { showEvent.Dispose(); } catch { }
            if (mutex != null) try { mutex.Dispose(); } catch { }
        }
    }

    internal sealed class VoiceAuthForm : Form
    {
        private static readonly Color BgWindow = Color.FromArgb(15, 23, 42);
        private static readonly Color BgSidebar = Color.FromArgb(17, 24, 39);
        private static readonly Color BgCard = Color.FromArgb(30, 41, 59);
        private static readonly Color BgInput = Color.FromArgb(15, 23, 42);
        private static readonly Color BorderSubtle = Color.FromArgb(51, 65, 85);
        private static readonly Color AccentBlue = Color.FromArgb(37, 99, 235);
        private static readonly Color SuccessGreen = Color.FromArgb(22, 163, 74);
        private static readonly Color WarnAmber = Color.FromArgb(217, 119, 6);
        private static readonly Color DangerRed = Color.FromArgb(220, 38, 38);
        private static readonly Color TextPrimary = Color.FromArgb(248, 250, 252);
        private static readonly Color TextSecondary = Color.FromArgb(148, 163, 184);

        private readonly string _baseDir;
        private readonly string _sessionDir;
        private readonly EventWaitHandle _showEvent;
        private readonly bool _startMinimized;
        private bool _exiting = false;
        private bool _trayNotified = false;

        private NotifyIcon _trayIcon;
        private Panel _sidebar;
        private Panel _contentHost;
        private Label _statusPill;
        private readonly Dictionary<string, Button> _navButtons = new Dictionary<string, Button>();
        private readonly Dictionary<string, Panel> _views = new Dictionary<string, Panel>();
        private string _activeTab = "overview";

        // Overview controls
        private Label _ovBannerTitle;
        private Label _ovBannerSub;
        private readonly Dictionary<string, Label> _ovBadges = new Dictionary<string, Label>();
        private readonly Dictionary<string, Label> _ovDetails = new Dictionary<string, Label>();
        private Label _ovMicLabel;

        // Setup controls
        private TextBox _setupLog;
        private Button _setupRunBtn;
        private Button _setupNextBtn;

        // Enroll controls
        private ComboBox _micCombo;
        private readonly List<int?> _micIndices = new List<int?>();
        private TextBox _phraseBox;
        private readonly Button[] _takeButtons = new Button[5];
        private readonly bool[] _takeDone = new bool[5];
        private int _selectedTake = 1;
        private ProgressBar _levelBar;
        private ProgressBar _takeProgressBar;
        private Label _enrollStatus;
        private Button _enrollSaveBtn;
        private Button _enrollNextBtn;

        // Vault controls
        private Label _vaultBadge;
        private ComboBox _credTypeCombo;
        private TextBox _vaultUserBox;
        private Label _vaultPassLabel;
        private TextBox _vaultPassBox;
        private TextBox _vaultConfirmBox;
        private CheckBox _vaultShowCheck;
        private Label _vaultFeedback;
        private Button _vaultNextBtn;

        // Settings controls
        private ComboBox _sensCombo;
        private CheckBox _livenessCheck;
        private Label _settingsFeedback;

        public VoiceAuthForm(bool startMinimized, string initialTab, EventWaitHandle showEvent)
        {
            _startMinimized = startMinimized;
            _activeTab = string.IsNullOrEmpty(initialTab) ? "overview" : initialTab;
            _showEvent = showEvent;
            _baseDir = ResolveBaseDir();
            _sessionDir = Path.Combine(Path.GetTempPath(), "voiceauth_enroll_session");

            Text = IsAdmin() ? "VoiceAuth  •  Administrator" : "VoiceAuth for Windows 11";
            AutoScaleMode = AutoScaleMode.Dpi;
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true;
            MinimizeBox = true;
            BackColor = BgWindow;
            ForeColor = TextPrimary;
            Font = new Font("Segoe UI", 9.5f);
            StartPosition = FormStartPosition.Manual;

            Rectangle work = Screen.PrimaryScreen != null ? Screen.PrimaryScreen.WorkingArea : new Rectangle(0, 0, 1280, 720);
            int w = Math.Min(Math.Max(780, (int)(work.Width * 0.68)), Math.Max(1100, work.Width - 32));
            int h = Math.Min(Math.Max(540, (int)(work.Height * 0.78)), Math.Max(780, work.Height - 32));
            w = Math.Min(w, Math.Max(640, work.Width - 20));
            h = Math.Min(h, Math.Max(480, work.Height - 20));
            MinimumSize = new Size(Math.Min(740, w), Math.Min(480, h));
            Size = new Size(w, h);
            Location = new Point(work.Left + Math.Max(8, work.Width - w - 16), work.Top + Math.Max(8, work.Height - h - 16));

            LoadAppIcon();
            BuildShell();
            InitTray();
            StartWakeupListener();
            ShowView(_activeTab);
            RefreshOverview();
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            try
            {
                int dark = 1;
                NativeMethods.DwmSetWindowAttribute(Handle, 20, ref dark, 4);
                NativeMethods.DwmSetWindowAttribute(Handle, 19, ref dark, 4);
            }
            catch { }
        }

        protected override void SetVisibleCore(bool value)
        {
            if (_startMinimized && !IsHandleCreated)
            {
                CreateHandle();
                value = false;
                if (_trayIcon != null && !_trayNotified)
                {
                    _trayNotified = true;
                    _trayIcon.ShowBalloonTip(2500, "VoiceAuth Active in Tray (Administrator)", "Click the VoiceAuth tray icon near Wi-Fi / Clock to open.", ToolTipIcon.Info);
                }
            }
            base.SetVisibleCore(value);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (!_exiting && e.CloseReason == CloseReason.UserClosing)
            {
                e.Cancel = true;
                HideToTray();
                return;
            }
            base.OnFormClosing(e);
        }

        private void LoadAppIcon()
        {
            string[] candidates = new[]
            {
                Path.Combine(_baseDir, "voiceauth.ico"),
                Path.Combine(_baseDir, "dist", "assets", "voiceauth.ico"),
                Path.Combine(_baseDir, "desktop_app", "voiceauth.ico"),
            };
            foreach (string c in candidates)
            {
                if (File.Exists(c))
                {
                    try { Icon = new Icon(c); return; } catch { }
                }
            }
        }

        private void InitTray()
        {
            var menu = new ContextMenuStrip();
            menu.Items.Add("Open VoiceAuth", null, delegate { RestoreFromTray(); });
            menu.Items.Add("Enroll Voice", null, delegate { RestoreFromTray(); ShowView("enroll"); });
            menu.Items.Add("Settings", null, delegate { RestoreFromTray(); ShowView("settings"); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Hide to Tray", null, delegate { HideToTray(); });
            menu.Items.Add("Exit VoiceAuth", null, delegate { ExitApplication(); });

            _trayIcon = new NotifyIcon
            {
                Icon = Icon ?? SystemIcons.Shield,
                Text = IsAdmin() ? "VoiceAuth (Administrator)" : "VoiceAuth for Windows 11",
                Visible = true,
                ContextMenuStrip = menu,
            };
            _trayIcon.MouseClick += delegate(object s, MouseEventArgs e)
            {
                if (e.Button == MouseButtons.Left)
                {
                    if (Visible && WindowState != FormWindowState.Minimized) HideToTray();
                    else RestoreFromTray();
                }
            };
        }

        private void StartWakeupListener()
        {
            if (_showEvent == null) return;
            var t = new Thread(delegate()
            {
                while (!_exiting)
                {
                    try
                    {
                        if (_showEvent.WaitOne(500) && !_exiting)
                        {
                            BeginInvoke((MethodInvoker)RestoreFromTray);
                        }
                    }
                    catch { break; }
                }
            });
            t.IsBackground = true;
            t.Start();
        }

        private void RestoreFromTray()
        {
            Show();
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            Activate();
            BringToFront();
            if (_activeTab == "overview") RefreshOverview();
        }

        private void HideToTray()
        {
            Hide();
            if (_trayIcon != null && !_trayNotified)
            {
                _trayNotified = true;
                _trayIcon.ShowBalloonTip(2000, "VoiceAuth Minimized to Tray", "Still running in Administrator mode.", ToolTipIcon.Info);
            }
        }

        private void ExitApplication()
        {
            _exiting = true;
            if (_trayIcon != null)
            {
                _trayIcon.Visible = false;
                _trayIcon.Dispose();
                _trayIcon = null;
            }
            Application.Exit();
        }

        private void BuildShell()
        {
            _sidebar = new Panel { Dock = DockStyle.Left, Width = 220, BackColor = BgSidebar, Padding = new Padding(14, 18, 14, 14) };
            _contentHost = new Panel { Dock = DockStyle.Fill, BackColor = BgWindow, Padding = new Padding(22) };
            Controls.Add(_contentHost);
            Controls.Add(_sidebar);

            var title = new Label { Text = "VoiceAuth", Font = new Font("Segoe UI", 17f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 34 };
            var sub = new Label { Text = "Windows 11 Biometric Login", Font = new Font("Segoe UI", 9f), ForeColor = TextSecondary, Dock = DockStyle.Top, Height = 22 };
            _statusPill = new Label
            {
                Text = "Checking...",
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                ForeColor = TextPrimary,
                BackColor = BgCard,
                TextAlign = ContentAlignment.MiddleCenter,
                Dock = DockStyle.Top,
                Height = 30,
                Margin = new Padding(0, 8, 0, 14),
            };
            var footer = new Label
            {
                Text = string.Format("v{0}  |  Native C#  |  DPAPI", ReadVersion()),
                Font = new Font("Segoe UI", 8.5f),
                ForeColor = TextSecondary,
                Dock = DockStyle.Bottom,
                Height = 22,
                TextAlign = ContentAlignment.MiddleCenter,
            };

            _sidebar.Controls.Add(footer);
            var navPanel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(0, 14, 0, 0) };
            _sidebar.Controls.Add(navPanel);
            _sidebar.Controls.Add(_statusPill);
            _sidebar.Controls.Add(sub);
            _sidebar.Controls.Add(title);

            string[,] items = new string[,]
            {
                { "settings", "Repair & Settings" },
                { "security", "Password Vault" },
                { "enroll", "Enroll Voice" },
                { "setup", "One-Click Setup" },
                { "overview", "Overview" },
            };
            for (int i = 0; i < items.GetLength(0); i++)
            {
                string key = items[i, 0];
                string label = items[i, 1];
                var btn = new Button
                {
                    Text = "  " + label,
                    Dock = DockStyle.Top,
                    Height = 40,
                    FlatStyle = FlatStyle.Flat,
                    BackColor = Color.Transparent,
                    ForeColor = TextSecondary,
                    Font = new Font("Segoe UI", 10f, FontStyle.Bold),
                    TextAlign = ContentAlignment.MiddleLeft,
                    Cursor = Cursors.Hand,
                };
                btn.FlatAppearance.BorderSize = 0;
                btn.Click += delegate { ShowView(key); };
                navPanel.Controls.Add(btn);
                _navButtons[key] = btn;
            }
        }

        private void ShowView(string key)
        {
            if (!_views.ContainsKey(key))
            {
                _views[key] = BuildView(key);
                _views[key].Dock = DockStyle.Fill;
                _contentHost.Controls.Add(_views[key]);
            }
            foreach (var kv in _views) kv.Value.Visible = (kv.Key == key);
            foreach (var kv in _navButtons)
            {
                bool active = (kv.Key == key);
                kv.Value.BackColor = active ? Color.FromArgb(30, 58, 138) : Color.Transparent;
                kv.Value.ForeColor = active ? TextPrimary : TextSecondary;
            }
            _activeTab = key;
            if (key == "overview") RefreshOverview();
            if (key == "enroll" && _micCombo != null && _micCombo.Items.Count == 0) LoadMicsAsync();
            if (key == "security") RefreshVaultStatus();
        }

        private Panel BuildView(string key)
        {
            if (key == "overview") return BuildOverviewPanel();
            if (key == "setup") return BuildSetupPanel();
            if (key == "enroll") return BuildEnrollPanel();
            if (key == "security") return BuildVaultPanel();
            return BuildSettingsPanel();
        }

        private Panel BuildOverviewPanel()
        {
            var root = new Panel { AutoScroll = true };
            var top = new Panel { Dock = DockStyle.Top, Height = 58 };
            top.Controls.Add(new Label { Text = "Windows 11 Voice Unlock Overview", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = TextPrimary, Location = new Point(0, 0), AutoSize = true });
            top.Controls.Add(new Label { Text = "Native C# tray app (~15 MB idle RAM). Probe readiness before locking with Win + L.", Font = new Font("Segoe UI", 9.5f), ForeColor = TextSecondary, Location = new Point(0, 32), AutoSize = true });
            var refreshBtn = MakeButton("Refresh Checks", BgCard, delegate { RefreshOverview(); });
            refreshBtn.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            refreshBtn.Location = new Point(top.Width - 150, 6);
            refreshBtn.Size = new Size(140, 34);
            top.Controls.Add(refreshBtn);

            var banner = new Panel { Dock = DockStyle.Top, Height = 68, BackColor = BgCard, Padding = new Padding(14, 10, 14, 10), Margin = new Padding(0, 10, 0, 12) };
            _ovBannerTitle = new Label { Text = "Probing system readiness...", Font = new Font("Segoe UI", 12f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 26 };
            _ovBannerSub = new Label { Text = "Checking offline models, voiceprint, DPAPI vault, service, and Lock Screen DLL.", Font = new Font("Segoe UI", 9f), ForeColor = TextSecondary, Dock = DockStyle.Top, Height = 22 };
            banner.Controls.Add(_ovBannerSub);
            banner.Controls.Add(_ovBannerTitle);

            var card = new TableLayoutPanel { Dock = DockStyle.Top, BackColor = BgCard, ColumnCount = 3, AutoSize = true, Padding = new Padding(12) };
            card.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 185));
            card.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 95));
            card.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));

            string[,] rows = new string[,]
            {
                { "models", "Offline AI Models" },
                { "voiceprint", "Voiceprint Profile" },
                { "vault", "DPAPI Password Vault" },
                { "service", "Background Service" },
                { "pipe", "Named Pipe IPC" },
                { "provider", "Lock Screen Provider" },
            };
            for (int i = 0; i < rows.GetLength(0); i++)
            {
                string rk = rows[i, 0];
                card.RowStyles.Add(new RowStyle(SizeType.Absolute, 34));
                var lbl = new Label { Text = rows[i, 1], Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), ForeColor = TextPrimary, TextAlign = ContentAlignment.MiddleLeft, Dock = DockStyle.Fill };
                var badge = new Label { Text = "...", Font = new Font("Segoe UI", 8.5f, FontStyle.Bold), ForeColor = TextSecondary, BackColor = BgInput, TextAlign = ContentAlignment.MiddleCenter, Dock = DockStyle.Fill, Margin = new Padding(4) };
                var detail = new Label { Text = "Checking...", Font = new Font("Segoe UI", 9f), ForeColor = TextSecondary, TextAlign = ContentAlignment.MiddleLeft, Dock = DockStyle.Fill };
                card.Controls.Add(lbl, 0, i);
                card.Controls.Add(badge, 1, i);
                card.Controls.Add(detail, 2, i);
                _ovBadges[rk] = badge;
                _ovDetails[rk] = detail;
            }

            _ovMicLabel = new Label { Dock = DockStyle.Top, Height = 28, Font = new Font("Segoe UI", 9f), ForeColor = TextSecondary, TextAlign = ContentAlignment.MiddleLeft };

            var actions = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 46, Padding = new Padding(0, 8, 0, 0) };
            actions.Controls.Add(MakeButton("1. Run One-Click Setup", AccentBlue, delegate { ShowView("setup"); }));
            actions.Controls.Add(MakeButton("2. Enroll Voice", BgCard, delegate { ShowView("enroll"); }));
            actions.Controls.Add(MakeButton("3. Save Windows Password", BgCard, delegate { ShowView("security"); }));

            root.Controls.Add(actions);
            root.Controls.Add(_ovMicLabel);
            root.Controls.Add(card);
            root.Controls.Add(banner);
            root.Controls.Add(top);
            return root;
        }

        private void RefreshOverview()
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                bool modelsOk = File.Exists(Path.Combine(_baseDir, "models", "ecapa_tdnn.onnx")) &&
                                Directory.Exists(Path.Combine(_baseDir, "models", "vosk-model-small-en-us-0.15"));
                string vpPath = Path.Combine(_baseDir, "user_voiceprint.dat");
                bool vpOk = File.Exists(vpPath);
                string vaultPath = Path.Combine(_baseDir, "service", "vault.dat");
                bool vaultOk = File.Exists(vaultPath);

                bool svcOk = false;
                string svcDetail = "VoiceAuthService not found.";
                try
                {
                    using (var sc = new ServiceController("VoiceAuthService"))
                    {
                        svcOk = (sc.Status == ServiceControllerStatus.Running);
                        svcDetail = string.Format("VoiceAuthService is {0}.", sc.Status);
                    }
                }
                catch { }

                bool pipeOk = false;
                string pipeDetail = "Service pipe unreachable.";
                try
                {
                    var sw = Stopwatch.StartNew();
                    using (var pipe = new NamedPipeClientStream(".", "VoiceAuthPipe", PipeDirection.InOut))
                    {
                        pipe.Connect(600);
                        byte[] req = Encoding.UTF8.GetBytes("STATUS\n");
                        pipe.Write(req, 0, req.Length);
                        pipe.Flush();
                        byte[] buf = new byte[256];
                        int n = pipe.Read(buf, 0, buf.Length);
                        sw.Stop();
                        string resp = Encoding.UTF8.GetString(buf, 0, Math.Max(0, n)).Trim();
                        pipeOk = resp.IndexOf("READY", StringComparison.OrdinalIgnoreCase) >= 0;
                        pipeDetail = string.Format("Connected in {0:F2} ms ({1}).", sw.Elapsed.TotalMilliseconds, resp);
                    }
                }
                catch { }

                bool provOk = false;
                try
                {
                    using (var rk = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\{9D4B5A72-1E8C-4F5A-9A21-3C8B7E1D2F40}"))
                    {
                        provOk = (rk != null);
                    }
                }
                catch { }

                string micTxt = "Active Microphone: Check in Enroll Voice tab.";
                string micCfg = Path.Combine(_baseDir, "mic_config.json");
                if (File.Exists(micCfg))
                {
                    try
                    {
                        var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(micCfg, Encoding.UTF8));
                        if (data != null && data.ContainsKey("device_name"))
                            micTxt = "Saved Microphone: " + Convert.ToString(data["device_name"]);
                    }
                    catch { }
                }

                bool allReady = modelsOk && vpOk && vaultOk && svcOk && pipeOk && provOk;
                BeginInvoke((MethodInvoker)delegate
                {
                    SetOverviewRow("models", modelsOk, modelsOk ? "ECAPA-TDNN ONNX and Vosk ASR ready." : "Run One-Click Setup to download models.");
                    SetOverviewRow("voiceprint", vpOk, vpOk ? "Enrolled voiceprint found (user_voiceprint.dat)." : "Enroll Voice in Tab 3.");
                    SetOverviewRow("vault", vaultOk, vaultOk ? "Encrypted Windows logon credential present." : "Save Windows Password/PIN in Tab 4.");
                    SetOverviewRow("service", svcOk, svcDetail);
                    SetOverviewRow("pipe", pipeOk, pipeDetail);
                    SetOverviewRow("provider", provOk, provOk ? "VoiceCredentialProvider.dll registered with LogonUI." : "Run One-Click Setup to register.");

                    _ovMicLabel.Text = micTxt;
                    _ovMicLabel.ForeColor = File.Exists(micCfg) ? SuccessGreen : WarnAmber;
                    _ovBannerTitle.Text = allReady ? "Ready for Windows 11 Lock Screen (Win + L)" : "Action Needed Before Locking";
                    _ovBannerTitle.ForeColor = allReady ? SuccessGreen : WarnAmber;
                    _ovBannerSub.Text = allReady ? "All biometric models, service IPC, DPAPI vault, and LogonUI tile checks passed." : "Complete the highlighted steps below.";
                    _statusPill.Text = allReady ? "Lock Screen Ready" : "Setup Incomplete";
                    _statusPill.BackColor = allReady ? Color.FromArgb(20, 83, 45) : Color.FromArgb(120, 53, 15);
                });
            });
        }

        private void SetOverviewRow(string key, bool ok, string detail)
        {
            if (_ovBadges.ContainsKey(key))
            {
                _ovBadges[key].Text = ok ? "READY" : "MISSING";
                _ovBadges[key].ForeColor = ok ? Color.FromArgb(134, 239, 172) : Color.FromArgb(253, 186, 116);
                _ovBadges[key].BackColor = ok ? Color.FromArgb(20, 83, 45) : Color.FromArgb(120, 53, 15);
            }
            if (_ovDetails.ContainsKey(key)) _ovDetails[key].Text = detail;
        }

        private Panel BuildSetupPanel()
        {
            var root = new Panel { AutoScroll = true };
            var hdr = new Label { Text = "One-Click Silent Setup", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 34 };
            var sub = new Label { Text = "Downloads AI models, installs VoiceAuthService, and registers VoiceCredentialProvider.dll.", Font = new Font("Segoe UI", 9.5f), ForeColor = TextSecondary, Dock = DockStyle.Top, Height = 26 };

            var btnRow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 46, Padding = new Padding(0, 6, 0, 6) };
            _setupRunBtn = MakeButton("Run Complete One-Click Setup", AccentBlue, delegate { RunOneClickSetup(); });
            _setupNextBtn = MakeButton("Next: Enroll Your Voice ->", SuccessGreen, delegate { ShowView("enroll"); });
            _setupNextBtn.Visible = false;
            btnRow.Controls.Add(_setupRunBtn);
            btnRow.Controls.Add(_setupNextBtn);

            _setupLog = new TextBox
            {
                Dock = DockStyle.Fill,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = BgCard,
                ForeColor = TextPrimary,
                Font = new Font("Consolas", 9.5f),
                BorderStyle = BorderStyle.FixedSingle,
            };

            root.Controls.Add(_setupLog);
            root.Controls.Add(btnRow);
            root.Controls.Add(sub);
            root.Controls.Add(hdr);
            return root;
        }

        private void RunOneClickSetup()
        {
            _setupRunBtn.Enabled = false;
            _setupLog.Clear();
            ThreadPool.QueueUserWorkItem(delegate
            {
                string py = ResolvePythonExe();
                AppendSetupLog("Using Python: " + py);
                AppendSetupLog("[1/3] Downloading / verifying offline AI models...");
                RunCommandLogged(py, string.Format("\"{0}\"", Path.Combine(_baseDir, "download_models.py")));
                AppendSetupLog("[2/3] Installing VoiceAuthService...");
                RunCommandLogged("cmd.exe", string.Format("/c \"{0}\"", Path.Combine(_baseDir, "install_service.bat")));
                AppendSetupLog("[3/3] Registering VoiceCredentialProvider.dll...");
                RunCommandLogged("cmd.exe", string.Format("/c \"{0}\"", Path.Combine(_baseDir, "register_provider.bat")));
                AppendSetupLog("[DONE] Setup completed. Refreshing Overview...");

                BeginInvoke((MethodInvoker)delegate
                {
                    _setupRunBtn.Enabled = true;
                    _setupNextBtn.Visible = true;
                    RefreshOverview();
                });
            });
        }

        private void AppendSetupLog(string line)
        {
            if (_setupLog == null || _setupLog.IsDisposed) return;
            BeginInvoke((MethodInvoker)delegate { _setupLog.AppendText(line + Environment.NewLine); });
        }

        private Panel BuildEnrollPanel()
        {
            var root = new Panel { AutoScroll = true };
            var hdr = new Label { Text = "Guided Voice Enrollment & Live Test", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 34 };

            var micPanel = new Panel { Dock = DockStyle.Top, Height = 82, BackColor = BgCard, Padding = new Padding(12), Margin = new Padding(0, 6, 0, 8) };
            _micCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(12, 10), Width = 460 };
            var testMicBtn = MakeButton("Test Mic (2s)", AccentBlue, delegate { RunWorkerAction("test-mic"); });
            testMicBtn.Location = new Point(12, 42);
            var autoMicBtn = MakeButton("Auto-Detect Mic", BgWindow, delegate { RunWorkerAction("auto-detect"); });
            autoMicBtn.Location = new Point(142, 42);
            var refMicBtn = MakeButton("Refresh", BgWindow, delegate { LoadMicsAsync(); });
            refMicBtn.Location = new Point(282, 42);
            micPanel.Controls.AddRange(new Control[] { _micCombo, testMicBtn, autoMicBtn, refMicBtn });

            var phrasePanel = new Panel { Dock = DockStyle.Top, Height = 64, BackColor = BgCard, Padding = new Padding(12), Margin = new Padding(0, 6, 0, 8) };
            phrasePanel.Controls.Add(new Label { Text = "Target Passphrase (5 voice modulations):", ForeColor = TextSecondary, Location = new Point(12, 6), AutoSize = true });
            _phraseBox = new TextBox { Text = "hello hello", BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(12, 28), Width = 420, Font = new Font("Segoe UI", 10.5f) };
            phrasePanel.Controls.Add(_phraseBox);

            var takesFlow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 56, Padding = new Padding(0, 6, 0, 6) };
            string[] takeNames = { "Take 1\nNormal", "Take 2\nSoft", "Take 3\nFirm", "Take 4\nFast", "Take 5\nVaried" };
            for (int i = 0; i < 5; i++)
            {
                int idx = i + 1;
                var tb = new Button
                {
                    Text = takeNames[i],
                    Size = new Size(106, 44),
                    FlatStyle = FlatStyle.Flat,
                    BackColor = (idx == 1) ? AccentBlue : BgCard,
                    ForeColor = TextPrimary,
                    Font = new Font("Segoe UI", 8.5f, FontStyle.Bold),
                    Cursor = Cursors.Hand,
                };
                tb.FlatAppearance.BorderColor = BorderSubtle;
                tb.Click += delegate { SelectTake(idx); };
                _takeButtons[i] = tb;
                takesFlow.Controls.Add(tb);
            }

            var ctrlFlow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 46, Padding = new Padding(0, 4, 0, 4) };
            ctrlFlow.Controls.Add(MakeButton("Record Selected Take", AccentBlue, delegate { RecordSelectedTake(); }));
            _enrollSaveBtn = MakeButton("Save Voiceprint", SuccessGreen, delegate { FinalizeEnrollment(); });
            _enrollSaveBtn.Enabled = false;
            ctrlFlow.Controls.Add(_enrollSaveBtn);
            ctrlFlow.Controls.Add(MakeButton("Reset Takes from First", BgCard, delegate { ResetEnrollmentTakes(); }));
            ctrlFlow.Controls.Add(MakeButton("Live Test Mic (Verify Unlock)", BgCard, delegate { RunLiveTest(); }));
            _enrollNextBtn = MakeButton("Next: Save Windows Password ->", SuccessGreen, delegate { ShowView("security"); });
            _enrollNextBtn.Visible = false;
            ctrlFlow.Controls.Add(_enrollNextBtn);

            var meterPanel = new Panel { Dock = DockStyle.Top, Height = 120, BackColor = BgCard, Padding = new Padding(12) };
            _enrollStatus = new Label { Text = "Click 'Test Mic (2s)' or select Take 1 and click 'Record Selected Take'.", ForeColor = TextPrimary, Location = new Point(12, 10), Width = 680, Height = 24 };
            _levelBar = new ProgressBar { Location = new Point(12, 42), Width = 540, Height = 16, Maximum = 100 };
            _takeProgressBar = new ProgressBar { Location = new Point(12, 72), Width = 540, Height = 16, Maximum = 100 };
            meterPanel.Controls.AddRange(new Control[] { _enrollStatus, _levelBar, _takeProgressBar });

            root.Controls.Add(meterPanel);
            root.Controls.Add(ctrlFlow);
            root.Controls.Add(takesFlow);
            root.Controls.Add(phrasePanel);
            root.Controls.Add(micPanel);
            root.Controls.Add(hdr);
            return root;
        }

        private void SelectTake(int take)
        {
            _selectedTake = take;
            for (int i = 0; i < 5; i++)
            {
                if (_takeDone[i]) _takeButtons[i].BackColor = SuccessGreen;
                else _takeButtons[i].BackColor = ((i + 1) == _selectedTake) ? AccentBlue : BgCard;
            }
        }

        private int? SelectedMicIndex()
        {
            if (_micCombo != null && _micCombo.SelectedIndex >= 0 && _micCombo.SelectedIndex < _micIndices.Count)
                return _micIndices[_micCombo.SelectedIndex];
            return null;
        }

        private void LoadMicsAsync()
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                string json = RunWorkerCapture("list-mics");
                try
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json);
                    if (d != null && d.ContainsKey("devices"))
                    {
                        var devs = (object[])d["devices"];
                        var idxs = (object[])d["indices"];
                        object sel = d.ContainsKey("selected_index") ? d["selected_index"] : null;
                        BeginInvoke((MethodInvoker)delegate
                        {
                            _micCombo.Items.Clear();
                            _micIndices.Clear();
                            int selPos = 0;
                            for (int i = 0; i < devs.Length; i++)
                            {
                                _micCombo.Items.Add(Convert.ToString(devs[i]));
                                int? idxVal = (idxs[i] == null) ? (int?)null : Convert.ToInt32(idxs[i]);
                                _micIndices.Add(idxVal);
                                if (sel != null && idxVal.HasValue && idxVal.Value == Convert.ToInt32(sel)) selPos = i;
                            }
                            if (_micCombo.Items.Count > 0) _micCombo.SelectedIndex = selPos;
                        });
                    }
                }
                catch { }
            });
        }

        private void RunWorkerAction(string cmd)
        {
            int? dev = SelectedMicIndex();
            string devName = (_micCombo.SelectedItem ?? "").ToString();
            _enrollStatus.Text = cmd == "auto-detect" ? "Auto-detecting active microphone... Speak now." : "Testing microphone for 2 seconds...";
            ThreadPool.QueueUserWorkItem(delegate
            {
                string args = cmd == "test-mic" && dev.HasValue
                    ? string.Format("test-mic --device-index {0} --device-name \"{1}\"", dev.Value, devName.Replace("\"", ""))
                    : cmd;
                string outJson = RunWorkerCapture(args);
                try
                {
                    var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(outJson);
                    BeginInvoke((MethodInvoker)delegate
                    {
                        if (d != null && d.ContainsKey("msg"))
                        {
                            bool ok = d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]);
                            _enrollStatus.Text = Convert.ToString(d["msg"]);
                            _enrollStatus.ForeColor = ok ? SuccessGreen : WarnAmber;
                        }
                        if (cmd == "auto-detect" && d != null && d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]))
                        {
                            LoadMicsAsync();
                        }
                    });
                }
                catch { }
            });
        }

        private void RecordSelectedTake()
        {
            int take = _selectedTake;
            string phrase = _phraseBox.Text;
            int? dev = SelectedMicIndex();
            _enrollStatus.Text = string.Format("Listening for Take {0}... Say \"{1}\" clearly.", take, phrase);
            _enrollStatus.ForeColor = AccentBlue;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string devArg = dev.HasValue ? ("--device-index " + dev.Value) : "";
                string args = string.Format("record-take --take {0} --phrase \"{1}\" {2} --session-dir \"{3}\"",
                    take, phrase.Replace("\"", ""), devArg, _sessionDir);
                RunWorkerStream(args, delegate(Dictionary<string, object> d)
                {
                    string tp = d.ContainsKey("type") ? Convert.ToString(d["type"]) : "";
                    if (tp == "level")
                    {
                        int lv = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["rms"]) * 100)));
                        int pr = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["progress"]) * 100)));
                        _levelBar.Value = lv;
                        _takeProgressBar.Value = pr;
                    }
                    else if (tp == "result")
                    {
                        bool ok = d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]);
                        _enrollStatus.Text = Convert.ToString(d["msg"]);
                        _enrollStatus.ForeColor = ok ? SuccessGreen : DangerRed;
                        if (ok)
                        {
                            _takeDone[take - 1] = true;
                            int nextTake = take;
                            for (int i = 0; i < 5; i++) { if (!_takeDone[i]) { nextTake = i + 1; break; } }
                            SelectTake(nextTake);
                            bool all5 = true;
                            for (int i = 0; i < 5; i++) if (!_takeDone[i]) all5 = false;
                            _enrollSaveBtn.Enabled = all5;
                            _phraseBox.ReadOnly = true;
                        }
                    }
                });
            });
        }

        private void ResetEnrollmentTakes()
        {
            try { if (Directory.Exists(_sessionDir)) Directory.Delete(_sessionDir, true); } catch { }
            for (int i = 0; i < 5; i++) _takeDone[i] = false;
            _phraseBox.ReadOnly = false;
            _enrollSaveBtn.Enabled = false;
            _enrollNextBtn.Visible = false;
            SelectTake(1);
            _enrollStatus.Text = "All takes cleared. Ready from Take 1.";
            _enrollStatus.ForeColor = TextSecondary;
        }

        private void FinalizeEnrollment()
        {
            string phrase = _phraseBox.Text;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string json = RunWorkerCapture(string.Format("finalize --phrase \"{0}\" --session-dir \"{1}\"", phrase.Replace("\"", ""), _sessionDir));
                var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json);
                BeginInvoke((MethodInvoker)delegate
                {
                    bool ok = d != null && d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]);
                    _enrollStatus.Text = d != null && d.ContainsKey("msg") ? Convert.ToString(d["msg"]) : "Done";
                    _enrollStatus.ForeColor = ok ? SuccessGreen : DangerRed;
                    if (ok) { _enrollNextBtn.Visible = true; RefreshOverview(); }
                });
            });
        }

        private void RunLiveTest()
        {
            int? dev = SelectedMicIndex();
            _enrollStatus.Text = "Live Test: Speak your passphrase now...";
            _enrollStatus.ForeColor = AccentBlue;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string args = dev.HasValue ? ("live-test --device-index " + dev.Value) : "live-test";
                RunWorkerStream(args, delegate(Dictionary<string, object> d)
                {
                    string tp = d.ContainsKey("type") ? Convert.ToString(d["type"]) : "";
                    if (tp == "level")
                    {
                        _levelBar.Value = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["rms"]) * 100)));
                        _takeProgressBar.Value = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["progress"]) * 100)));
                    }
                    else if (tp == "result")
                    {
                        bool ok = d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]);
                        string detail = d.ContainsKey("detail") ? Convert.ToString(d["detail"]) : "";
                        double score = d.ContainsKey("score") ? Convert.ToDouble(d["score"]) : 0.0;
                        _enrollStatus.Text = ok
                            ? string.Format("LIVE TEST PASSED (similarity {0:F2}): {1}", score, detail)
                            : string.Format("LIVE TEST FAILED: {0}", detail);
                        _enrollStatus.ForeColor = ok ? SuccessGreen : DangerRed;
                    }
                });
            });
        }

        private Panel BuildVaultPanel()
        {
            var root = new Panel { AutoScroll = true };
            root.Controls.Add(new Label { Text = "Required so Windows 11 LogonUI can unlock your desktop after voice authentication succeeds.", ForeColor = TextSecondary, Dock = DockStyle.Top, Height = 26 });
            root.Controls.Add(new Label { Text = "DPAPI Windows Password Vault", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 34 });

            var card = new Panel { Dock = DockStyle.Top, Height = 390, BackColor = BgCard, Padding = new Padding(18), Margin = new Padding(0, 12, 0, 0) };
            _vaultBadge = new Label { Text = "Checking vault...", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 14), Width = 620, Height = 24 };

            card.Controls.Add(new Label { Text = "Credential Type", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 46), AutoSize = true });
            _credTypeCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(18, 68), Width = 280 };
            _credTypeCombo.Items.AddRange(new object[] { "Windows Password", "Windows Hello PIN" });
            _credTypeCombo.SelectedIndex = 0;
            _credTypeCombo.SelectedIndexChanged += delegate
            {
                bool pin = _credTypeCombo.SelectedIndex == 1;
                _vaultPassLabel.Text = pin ? "Windows Hello PIN (4+ characters)" : "Windows / Microsoft Account Password";
                _vaultFeedback.Text = pin
                    ? "PIN mode saves your PIN in DPAPI. Note: Windows LSA may require your account password on Microsoft Account logins."
                    : "Encrypted locally via Windows CryptProtectData (DPAPI). Never stored in plaintext.";
            };

            card.Controls.Add(new Label { Text = "Windows Username", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 102), AutoSize = true });
            _vaultUserBox = new TextBox { Text = Environment.UserName, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(18, 124), Width = 440 };

            _vaultPassLabel = new Label { Text = "Windows / Microsoft Account Password", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 158), AutoSize = true };
            _vaultPassBox = new TextBox { UseSystemPasswordChar = true, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(18, 180), Width = 440 };

            card.Controls.Add(new Label { Text = "Confirm Password / PIN", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 214), AutoSize = true });
            _vaultConfirmBox = new TextBox { UseSystemPasswordChar = true, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(18, 236), Width = 440 };

            _vaultShowCheck = new CheckBox { Text = "Show characters", ForeColor = TextSecondary, Location = new Point(18, 268), AutoSize = true };
            _vaultShowCheck.CheckedChanged += delegate
            {
                bool show = _vaultShowCheck.Checked;
                _vaultPassBox.UseSystemPasswordChar = !show;
                _vaultConfirmBox.UseSystemPasswordChar = !show;
            };

            _vaultFeedback = new Label { Text = "Encrypted locally via Windows CryptProtectData (DPAPI).", ForeColor = TextSecondary, Location = new Point(18, 298), Width = 640, Height = 24 };
            var saveBtn = MakeButton("Encrypt & Save to DPAPI Vault", AccentBlue, delegate { SaveVault(); });
            saveBtn.Location = new Point(18, 334);
            _vaultNextBtn = MakeButton("Next: Finish & Overview ->", SuccessGreen, delegate { ShowView("overview"); });
            _vaultNextBtn.Location = new Point(250, 334);
            _vaultNextBtn.Visible = false;

            card.Controls.AddRange(new Control[] { _vaultBadge, _credTypeCombo, _vaultUserBox, _vaultPassLabel, _vaultPassBox, _vaultConfirmBox, _vaultShowCheck, _vaultFeedback, saveBtn, _vaultNextBtn });
            root.Controls.Add(card);
            RefreshVaultStatus();
            return root;
        }

        private void RefreshVaultStatus()
        {
            if (_vaultBadge == null) return;
            bool ok = File.Exists(Path.Combine(_baseDir, "service", "vault.dat"));
            _vaultBadge.Text = ok ? "Vault Status: Encrypted credential (service/vault.dat) is saved." : "Vault Status: Not configured yet.";
            _vaultBadge.ForeColor = ok ? SuccessGreen : WarnAmber;
        }

        private void SaveVault()
        {
            string user = (_vaultUserBox.Text ?? "").Trim();
            string pass = _vaultPassBox.Text ?? "";
            string conf = _vaultConfirmBox.Text ?? "";
            bool isPin = _credTypeCombo.SelectedIndex == 1;

            if (string.IsNullOrEmpty(user) || string.IsNullOrEmpty(pass) || pass != conf)
            {
                _vaultFeedback.Text = "Enter username and matching password/PIN.";
                _vaultFeedback.ForeColor = DangerRed;
                return;
            }
            if (isPin && pass.Trim().Length < 4)
            {
                _vaultFeedback.Text = "Windows Hello PIN must be at least 4 characters.";
                _vaultFeedback.ForeColor = DangerRed;
                return;
            }

            if (!isPin)
            {
                IntPtr token;
                string dom = ".";
                string usr = user;
                if (user.Contains("\\")) { var parts = user.Split(new[] { '\\' }, 2); dom = parts[0]; usr = parts[1]; }
                if (!NativeMethods.LogonUserW(usr, dom, pass, 2, 0, out token))
                {
                    int err = Marshal.GetLastWin32Error();
                    if (err == 1326 || err == 86)
                    {
                        _vaultFeedback.Text = "Windows rejected this password. Check your password or switch to Windows Hello PIN mode.";
                        _vaultFeedback.ForeColor = DangerRed;
                        return;
                    }
                }
                else
                {
                    NativeMethods.CloseHandle(token);
                }
            }

            string runner = Path.Combine(_baseDir, "service", "VaultTestRunner.exe");
            if (!File.Exists(runner))
            {
                _vaultFeedback.Text = "VaultTestRunner.exe missing. Run One-Click Setup first.";
                _vaultFeedback.ForeColor = DangerRed;
                return;
            }
            var psi = new ProcessStartInfo
            {
                FileName = runner,
                Arguments = string.Format("store \"{0}\" \"{1}\"", user.Replace("\"", "\\\""), pass.Replace("\"", "\\\"")),
                WorkingDirectory = Path.Combine(_baseDir, "service"),
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            using (var p = Process.Start(psi))
            {
                string stdout = p.StandardOutput.ReadToEnd();
                p.WaitForExit(15000);
                if (p.ExitCode == 0 && stdout.Contains("SUCCESS"))
                {
                    _vaultPassBox.Clear();
                    _vaultConfirmBox.Clear();
                    _vaultFeedback.Text = string.Format("Credentials for '{0}' encrypted with Windows DPAPI.", user);
                    _vaultFeedback.ForeColor = SuccessGreen;
                    _vaultNextBtn.Visible = true;
                    RefreshVaultStatus();
                    RefreshOverview();
                }
                else
                {
                    _vaultFeedback.Text = "DPAPI vault encryption failed.";
                    _vaultFeedback.ForeColor = DangerRed;
                }
            }
        }

        private Panel BuildSettingsPanel()
        {
            var root = new Panel { AutoScroll = true };
            root.Controls.Add(new Label { Text = "Sensitivity, liveness anti-spoof, and Lock Screen repair controls.", ForeColor = TextSecondary, Dock = DockStyle.Top, Height = 26 });
            root.Controls.Add(new Label { Text = "Repair & Security Settings", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = TextPrimary, Dock = DockStyle.Top, Height = 34 });

            var card = new Panel { Dock = DockStyle.Top, Height = 250, BackColor = BgCard, Padding = new Padding(18), Margin = new Padding(0, 12, 0, 0) };
            card.Controls.Add(new Label { Text = "Speaker Verification Sensitivity", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), Location = new Point(18, 16), AutoSize = true });
            _sensCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = BgInput, ForeColor = TextPrimary, Location = new Point(18, 40), Width = 280 };
            _sensCombo.Items.AddRange(new object[] { "Balanced (0.72)", "Strict (0.78)", "Relaxed (0.65)" });
            _sensCombo.SelectedIndex = 0;

            _livenessCheck = new CheckBox { Text = "Enable Anti-Spoof Liveness Detection", Checked = true, ForeColor = TextPrimary, Location = new Point(18, 78), AutoSize = true };
            _settingsFeedback = new Label { Text = "Changes apply to service/VoiceAuthService and Lock Screen immediately.", ForeColor = TextSecondary, Location = new Point(18, 114), Width = 620, Height = 24 };

            var applyBtn = MakeButton("Save Security Settings", AccentBlue, delegate { SaveSettings(); });
            applyBtn.Location = new Point(18, 152);
            var restartBtn = MakeButton("Restart VoiceAuthService", BgWindow, delegate { RestartService(); });
            restartBtn.Location = new Point(210, 152);
            var regBtn = MakeButton("Re-register Lock Screen DLL", BgWindow, delegate { RunCommandLogged("cmd.exe", string.Format("/c \"{0}\"", Path.Combine(_baseDir, "register_provider.bat"))); _settingsFeedback.Text = "Re-registered VoiceCredentialProvider.dll."; _settingsFeedback.ForeColor = SuccessGreen; });
            regBtn.Location = new Point(420, 152);

            card.Controls.AddRange(new Control[] { _sensCombo, _livenessCheck, _settingsFeedback, applyBtn, restartBtn, regBtn });
            root.Controls.Add(card);
            return root;
        }

        private void SaveSettings()
        {
            string vpPath = Path.Combine(_baseDir, "user_voiceprint.dat");
            if (!File.Exists(vpPath))
            {
                _settingsFeedback.Text = "Enroll voice first before saving voiceprint threshold.";
                _settingsFeedback.ForeColor = WarnAmber;
                return;
            }
            try
            {
                var ser = new JavaScriptSerializer();
                var data = ser.Deserialize<Dictionary<string, object>>(File.ReadAllText(vpPath, Encoding.UTF8));
                double thr = _sensCombo.SelectedIndex == 1 ? 0.78 : (_sensCombo.SelectedIndex == 2 ? 0.65 : 0.72);
                data["threshold"] = thr;
                data["liveness_enabled"] = _livenessCheck.Checked;
                File.WriteAllText(vpPath, ser.Serialize(data), Encoding.UTF8);
                _settingsFeedback.Text = string.Format("Saved threshold {0:F2} and liveness={1}.", thr, _livenessCheck.Checked);
                _settingsFeedback.ForeColor = SuccessGreen;
            }
            catch (Exception ex)
            {
                _settingsFeedback.Text = "Failed saving settings: " + ex.Message;
                _settingsFeedback.ForeColor = DangerRed;
            }
        }

        private void RestartService()
        {
            try
            {
                using (var sc = new ServiceController("VoiceAuthService"))
                {
                    if (sc.Status == ServiceControllerStatus.Running)
                    {
                        sc.Stop();
                        sc.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(10));
                    }
                    sc.Start();
                    sc.WaitForStatus(ServiceControllerStatus.Running, TimeSpan.FromSeconds(10));
                }
                _settingsFeedback.Text = "VoiceAuthService restarted cleanly.";
                _settingsFeedback.ForeColor = SuccessGreen;
                RefreshOverview();
            }
            catch (Exception ex)
            {
                _settingsFeedback.Text = "Service restart failed: " + ex.Message;
                _settingsFeedback.ForeColor = DangerRed;
            }
        }

        private string RunWorkerCapture(string workerArgs)
        {
            string py = ResolvePythonExe();
            string workerScript = Path.Combine(_baseDir, "enrollment_app", "enroll_worker.py");
            var psi = new ProcessStartInfo
            {
                FileName = py,
                Arguments = string.Format("\"{0}\" {1}", workerScript, workerArgs),
                WorkingDirectory = _baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            using (var p = Process.Start(psi))
            {
                string outTxt = p.StandardOutput.ReadToEnd();
                p.WaitForExit(30000);
                return (outTxt ?? "").Trim();
            }
        }

        private void RunWorkerStream(string workerArgs, Action<Dictionary<string, object>> onJson)
        {
            string py = ResolvePythonExe();
            string workerScript = Path.Combine(_baseDir, "enrollment_app", "enroll_worker.py");
            var psi = new ProcessStartInfo
            {
                FileName = py,
                Arguments = string.Format("\"{0}\" {1}", workerScript, workerArgs),
                WorkingDirectory = _baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            var ser = new JavaScriptSerializer();
            using (var p = Process.Start(psi))
            {
                string line;
                while ((line = p.StandardOutput.ReadLine()) != null)
                {
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    try
                    {
                        var obj = ser.Deserialize<Dictionary<string, object>>(line);
                        if (obj != null) BeginInvoke((MethodInvoker)delegate { onJson(obj); });
                    }
                    catch { }
                }
                p.WaitForExit(30000);
            }
        }

        private void RunCommandLogged(string fileName, string args)
        {
            var psi = new ProcessStartInfo
            {
                FileName = fileName,
                Arguments = args,
                WorkingDirectory = _baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            using (var p = Process.Start(psi))
            {
                string line;
                while ((line = p.StandardOutput.ReadLine()) != null) AppendSetupLog(line);
                p.WaitForExit(60000);
            }
        }

        private string ResolvePythonExe()
        {
            string pyTxt = Path.Combine(_baseDir, "service", "python_path.txt");
            if (File.Exists(pyTxt))
            {
                string p = File.ReadAllText(pyTxt, Encoding.UTF8).Trim();
                if (File.Exists(p)) return p;
            }
            string localPy = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Python", "Python312", "python.exe");
            if (File.Exists(localPy)) return localPy;
            return "python.exe";
        }

        private string ResolveBaseDir()
        {
            string exeDir = AppDomain.CurrentDomain.BaseDirectory;
            if (File.Exists(Path.Combine(exeDir, "VERSION"))) return exeDir;
            string parent = Directory.GetParent(exeDir.TrimEnd('\\')).FullName;
            if (File.Exists(Path.Combine(parent, "VERSION"))) return parent;
            return exeDir;
        }

        private string ReadVersion()
        {
            try { return File.ReadAllText(Path.Combine(_baseDir, "VERSION"), Encoding.UTF8).Trim(); }
            catch { return "3.0.0"; }
        }

        private static bool IsAdmin()
        {
            try
            {
                using (var id = WindowsIdentity.GetCurrent())
                    return new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator);
            }
            catch { return false; }
        }

        private static Button MakeButton(string text, Color bg, EventHandler onClick)
        {
            var b = new Button
            {
                Text = text,
                AutoSize = true,
                MinimumSize = new Size(110, 34),
                FlatStyle = FlatStyle.Flat,
                BackColor = bg,
                ForeColor = TextPrimary,
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
                Padding = new Padding(10, 4, 10, 4),
                Cursor = Cursors.Hand,
            };
            b.FlatAppearance.BorderColor = BorderSubtle;
            b.Click += onClick;
            return b;
        }
    }
}
