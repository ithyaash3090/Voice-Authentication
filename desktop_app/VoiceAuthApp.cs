using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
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

    internal static class Theme
    {
        internal static readonly Color BgWindow = Color.FromArgb(0x14, 0x16, 0x1B);
        internal static readonly Color BgSidebar = Color.FromArgb(0x1A, 0x1D, 0x24);
        internal static readonly Color BgCard = Color.FromArgb(0x20, 0x24, 0x2C);
        internal static readonly Color BgCardAlt = Color.FromArgb(0x26, 0x2B, 0x35);
        internal static readonly Color Border = Color.FromArgb(0x2F, 0x35, 0x42);
        internal static readonly Color TextPrimary = Color.FromArgb(0xF3, 0xF5, 0xF8);
        internal static readonly Color TextSecondary = Color.FromArgb(0xA1, 0xA9, 0xB8);
        internal static readonly Color TextMuted = Color.FromArgb(0x7A, 0x82, 0x91);
        internal static readonly Color Accent = Color.FromArgb(0x00, 0x78, 0xD4);
        internal static readonly Color AccentHover = Color.FromArgb(0x18, 0x86, 0xDC);
        internal static readonly Color AccentSoft = Color.FromArgb(0x19, 0x35, 0x4F);
        internal static readonly Color Success = Color.FromArgb(0x2E, 0xCC, 0x71);
        internal static readonly Color SuccessSoft = Color.FromArgb(0x17, 0x37, 0x28);
        internal static readonly Color Warning = Color.FromArgb(0xF3, 0x9C, 0x12);
        internal static readonly Color WarningSoft = Color.FromArgb(0x3A, 0x2C, 0x16);
        internal static readonly Color Danger = Color.FromArgb(0xE7, 0x4C, 0x3C);

        internal static GraphicsPath RoundedRect(Rectangle r, int radius)
        {
            var path = new GraphicsPath();
            int d = Math.Max(2, radius * 2);
            if (r.Width < d) d = r.Width;
            if (r.Height < d) d = r.Height;
            path.AddArc(r.X, r.Y, d, d, 180, 90);
            path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            path.CloseFigure();
            return path;
        }
    }

    internal sealed class RoundedCard : Panel
    {
        public int CornerRadius { get; set; }
        public Color BorderColor { get; set; }
        public float BorderWidth { get; set; }

        public RoundedCard()
        {
            CornerRadius = 10;
            BorderColor = Theme.Border;
            BorderWidth = 1f;
            BackColor = Theme.BgCard;
            DoubleBuffered = true;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaintBackground(PaintEventArgs e)
        {
            Color parentBg = Parent != null ? Parent.BackColor : Theme.BgWindow;
            using (var bgBrush = new SolidBrush(parentBg))
                e.Graphics.FillRectangle(bgBrush, ClientRectangle);

            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new Rectangle(0, 0, Math.Max(1, Width - 1), Math.Max(1, Height - 1));
            using (var path = Theme.RoundedRect(rect, CornerRadius))
            using (var fill = new SolidBrush(BackColor))
            {
                e.Graphics.FillPath(fill, path);
                if (BorderWidth > 0)
                {
                    using (var pen = new Pen(BorderColor, BorderWidth))
                        e.Graphics.DrawPath(pen, path);
                }
            }
        }
    }

    internal sealed class FluentButton : Control
    {
        public int CornerRadius { get; set; }
        public Color FillColor { get; set; }
        public Color HoverColor { get; set; }
        public ContentAlignment TextAlign { get; set; }
        private bool _hover = false;

        public FluentButton()
        {
            CornerRadius = 8;
            FillColor = Theme.BgCardAlt;
            HoverColor = Color.FromArgb(0x32, 0x39, 0x46);
            TextAlign = ContentAlignment.MiddleCenter;
            ForeColor = Theme.TextPrimary;
            Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
            Cursor = Cursors.Hand;
            DoubleBuffered = true;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }

        protected override void OnPaint(PaintEventArgs e)
        {
            Color parentBg = Parent != null ? Parent.BackColor : Theme.BgWindow;
            using (var pBrush = new SolidBrush(parentBg))
                e.Graphics.FillRectangle(pBrush, ClientRectangle);

            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            Color bg = !Enabled ? Color.FromArgb(0x22, 0x26, 0x2E) : (_hover ? HoverColor : FillColor);
            Color fg = !Enabled ? Theme.TextMuted : ForeColor;

            var rect = new Rectangle(0, 0, Math.Max(1, Width - 1), Math.Max(1, Height - 1));
            using (var path = Theme.RoundedRect(rect, CornerRadius))
            using (var fill = new SolidBrush(bg))
                e.Graphics.FillPath(fill, path);

            bool multiline = Text != null && Text.IndexOf('\n') >= 0;
            bool isIcon = Width <= 44;
            TextFormatFlags flags = TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix;
            if (multiline) flags |= TextFormatFlags.WordBreak;
            else flags |= TextFormatFlags.SingleLine;
            if (TextAlign == ContentAlignment.MiddleLeft) flags |= TextFormatFlags.Left;
            else flags |= TextFormatFlags.HorizontalCenter;

            var textRect = isIcon
                ? new Rectangle(0, 0, Width, Height)
                : new Rectangle(Padding.Left + 6, 0, Math.Max(1, Width - Padding.Horizontal - 12), Height);
            TextRenderer.DrawText(e.Graphics, Text, Font, textRect, fg, flags);
        }
    }

    internal sealed class FluentPillBar : Control
    {
        private int _value = 0;
        public int Value
        {
            get { return _value; }
            set { _value = Math.Max(0, Math.Min(100, value)); Invalidate(); }
        }
        public Color TrackColor { get; set; }
        public Color FillColor { get; set; }

        public FluentPillBar()
        {
            TrackColor = Color.FromArgb(0x36, 0x3D, 0x4A);
            FillColor = Theme.Accent;
            Height = 10;
            DoubleBuffered = true;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Color parentBg = Parent != null ? Parent.BackColor : Theme.BgCard;
            using (var pBrush = new SolidBrush(parentBg))
                e.Graphics.FillRectangle(pBrush, ClientRectangle);

            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            int r = Math.Max(2, Height / 2);
            var fullRect = new Rectangle(0, 0, Math.Max(1, Width - 1), Math.Max(1, Height - 1));
            using (var trackPath = Theme.RoundedRect(fullRect, r))
            using (var trackBrush = new SolidBrush(TrackColor))
                e.Graphics.FillPath(trackBrush, trackPath);

            int fillW = (int)(Width * (_value / 100.0));
            if (fillW > 2)
            {
                var fillRect = new Rectangle(0, 0, Math.Max(r * 2, fillW - 1), Math.Max(1, Height - 1));
                using (var fillPath = Theme.RoundedRect(fillRect, r))
                using (var fillBrush = new SolidBrush(FillColor))
                    e.Graphics.FillPath(fillBrush, fillPath);
            }
        }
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
        private readonly string _baseDir;
        private readonly string _sessionDir;
        private readonly EventWaitHandle _showEvent;
        private readonly bool _startMinimized;
        private bool _exiting = false;
        private bool _trayNotified = false;
        private bool _isMaximized = false;
        private Rectangle _restoreBounds;
        private Point _dragStart;
        private bool _dragging = false;

        private NotifyIcon _trayIcon;
        private Panel _titlebar;
        private FluentButton _maxRestoreBtn;
        private Panel _sidebar;
        private Panel _contentHost;
        private FluentButton _statusPill;
        private readonly Dictionary<string, FluentButton> _navButtons = new Dictionary<string, FluentButton>();
        private readonly Dictionary<string, Panel> _views = new Dictionary<string, Panel>();
        private string _activeTab = "overview";

        // Overview
        private RoundedCard _ovBanner;
        private Label _ovBannerTitle;
        private Label _ovBannerSub;
        private readonly Dictionary<string, FluentButton> _ovBadges = new Dictionary<string, FluentButton>();
        private readonly Dictionary<string, Label> _ovDetails = new Dictionary<string, Label>();
        private Label _ovMicLabel;

        // Setup
        private TextBox _setupLog;
        private FluentButton _setupRunBtn;
        private FluentButton _setupNextBtn;

        // Enroll
        private ComboBox _micCombo;
        private readonly List<int?> _micIndices = new List<int?>();
        private TextBox _phraseBox;
        private Label _phrasePreview;
        private readonly FluentButton[] _takeButtons = new FluentButton[5];
        private readonly bool[] _takeDone = new bool[5];
        private int _selectedTake = 1;
        private Label _enrollVerifyLbl;
        private Label _enrollStyleLbl;
        private FluentButton _micIdleBtn;
        private FluentPillBar _levelBar;
        private FluentPillBar _takeProgressBar;
        private Label _enrollCheckLbl;
        private FluentButton _enrollSaveBtn;
        private FluentButton _enrollNextBtn;

        // Vault
        private Label _vaultBadge;
        private ComboBox _credTypeCombo;
        private TextBox _vaultUserBox;
        private Label _vaultPassLabel;
        private TextBox _vaultPassBox;
        private TextBox _vaultConfirmBox;
        private CheckBox _vaultShowCheck;
        private Label _vaultFeedback;
        private FluentButton _vaultNextBtn;

        // Settings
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
            FormBorderStyle = FormBorderStyle.None;
            BackColor = Theme.BgWindow;
            ForeColor = Theme.TextPrimary;
            Font = new Font("Segoe UI", 9.5f);
            StartPosition = FormStartPosition.Manual;
            DoubleBuffered = true;

            Rectangle work = Screen.PrimaryScreen != null ? Screen.PrimaryScreen.WorkingArea : new Rectangle(0, 0, 1280, 720);
            int w = Math.Min(Math.Max(780, (int)(work.Width * 0.68)), Math.Max(1040, work.Width - 36));
            int h = Math.Min(Math.Max(540, (int)(work.Height * 0.78)), Math.Max(720, work.Height - 36));
            w = Math.Min(w, Math.Max(640, work.Width - 20));
            h = Math.Min(h, Math.Max(480, work.Height - 20));
            MinimumSize = new Size(Math.Min(740, w), Math.Min(480, h));
            Size = new Size(w, h);
            Location = new Point(work.Left + Math.Max(8, work.Width - w - 16), work.Top + Math.Max(8, work.Height - h - 16));
            _restoreBounds = Bounds;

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
                int round = 2; // DWMWCP_ROUND
                NativeMethods.DwmSetWindowAttribute(Handle, 33, ref round, 4);
                int borderColor = 0x0042352F; // #2F3542
                NativeMethods.DwmSetWindowAttribute(Handle, 34, ref borderColor, 4);
            }
            catch { }
        }

        protected override void WndProc(ref Message m)
        {
            const int WM_NCHITTEST = 0x0084;
            if (m.Msg == WM_NCHITTEST && !_isMaximized)
            {
                Point p = PointToClient(new Point(m.LParam.ToInt32() & 0xFFFF, (m.LParam.ToInt32() >> 16) & 0xFFFF));
                const int grip = 8;
                bool left = p.X < grip;
                bool right = p.X >= Width - grip;
                bool top = p.Y < grip;
                bool bottom = p.Y >= Height - grip;

                if (top && left) { m.Result = (IntPtr)13; return; }      // HTTOPLEFT
                if (top && right) { m.Result = (IntPtr)14; return; }     // HTTOPRIGHT
                if (bottom && left) { m.Result = (IntPtr)16; return; }   // HTBOTTOMLEFT
                if (bottom && right) { m.Result = (IntPtr)17; return; }  // HTBOTTOMRIGHT
                if (left) { m.Result = (IntPtr)10; return; }             // HTLEFT
                if (right) { m.Result = (IntPtr)11; return; }            // HTRIGHT
                if (top) { m.Result = (IntPtr)12; return; }              // HTTOP
                if (bottom) { m.Result = (IntPtr)15; return; }           // HTBOTTOM
            }
            base.WndProc(ref m);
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
                            BeginInvoke((MethodInvoker)RestoreFromTray);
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

        private void ToggleMaximizeRestore()
        {
            Rectangle work = Screen.FromControl(this).WorkingArea;
            if (!_isMaximized)
            {
                _restoreBounds = Bounds;
                Bounds = work;
                _isMaximized = true;
                _maxRestoreBtn.Text = "❐";
            }
            else
            {
                if (_restoreBounds.Width < 400 || _restoreBounds.Height < 300)
                    _restoreBounds = new Rectangle(work.Left + 40, work.Top + 40, Math.Min(1000, work.Width - 80), Math.Min(680, work.Height - 80));
                Bounds = _restoreBounds;
                _isMaximized = false;
                _maxRestoreBtn.Text = "□";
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
            // Custom Fluent Titlebar (exact match to screenshot)
            _titlebar = new Panel { Dock = DockStyle.Top, Height = 36, BackColor = Theme.BgSidebar };
            var tbLabel = new Label
            {
                Text = IsAdmin() ? "VoiceAuth  •  Administrator" : "VoiceAuth for Windows 11",
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
                ForeColor = Theme.TextMuted,
                Location = new Point(14, 8),
                AutoSize = true,
            };
            var closeBtn = new FluentButton { Text = "✕", Size = new Size(34, 26), CornerRadius = 6, FillColor = Color.Transparent, HoverColor = Theme.Danger, ForeColor = Theme.TextSecondary, Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(_titlebar.Width - 42, 5) };
            _maxRestoreBtn = new FluentButton { Text = "□", Size = new Size(34, 26), CornerRadius = 6, FillColor = Color.Transparent, HoverColor = Theme.BgCardAlt, ForeColor = Theme.TextSecondary, Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(_titlebar.Width - 80, 5) };
            var minBtn = new FluentButton { Text = "—", Size = new Size(34, 26), CornerRadius = 6, FillColor = Color.Transparent, HoverColor = Theme.BgCardAlt, ForeColor = Theme.TextSecondary, Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(_titlebar.Width - 118, 5) };

            closeBtn.Click += delegate { HideToTray(); };
            _maxRestoreBtn.Click += delegate { ToggleMaximizeRestore(); };
            minBtn.Click += delegate { HideToTray(); };

            MouseEventHandler dragDown = delegate(object s, MouseEventArgs e)
            {
                if (e.Button == MouseButtons.Left && !_isMaximized) { _dragging = true; _dragStart = e.Location; }
            };
            MouseEventHandler dragMove = delegate(object s, MouseEventArgs e)
            {
                if (_dragging && !_isMaximized) Location = new Point(Location.X + e.X - _dragStart.X, Location.Y + e.Y - _dragStart.Y);
            };
            MouseEventHandler dragUp = delegate { _dragging = false; };
            EventHandler dblClick = delegate { ToggleMaximizeRestore(); };

            _titlebar.MouseDown += dragDown; _titlebar.MouseMove += dragMove; _titlebar.MouseUp += dragUp; _titlebar.DoubleClick += dblClick;
            tbLabel.MouseDown += dragDown; tbLabel.MouseMove += dragMove; tbLabel.MouseUp += dragUp; tbLabel.DoubleClick += dblClick;

            _titlebar.Controls.AddRange(new Control[] { tbLabel, minBtn, _maxRestoreBtn, closeBtn });

            // Body container
            var body = new Panel { Dock = DockStyle.Fill, BackColor = Theme.BgWindow };
            _sidebar = new Panel { Dock = DockStyle.Left, Width = 216, BackColor = Theme.BgSidebar, Padding = new Padding(14, 16, 14, 14) };
            _contentHost = new Panel { Dock = DockStyle.Fill, BackColor = Theme.BgWindow, Padding = new Padding(26, 18, 26, 18) };

            body.Controls.Add(_contentHost);
            body.Controls.Add(_sidebar);
            Controls.Add(body);
            Controls.Add(_titlebar);

            var brand = new Label { Text = "VoiceAuth", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Dock = DockStyle.Top, Height = 32 };
            var sub = new Label { Text = "Windows 11 Biometric Login", Font = new Font("Segoe UI", 8.5f), ForeColor = Theme.TextMuted, Dock = DockStyle.Top, Height = 24 };
            _statusPill = new FluentButton
            {
                Text = "Checking...",
                Dock = DockStyle.Top,
                Height = 30,
                CornerRadius = 8,
                FillColor = Theme.BgCardAlt,
                HoverColor = Theme.BgCardAlt,
                ForeColor = Theme.TextSecondary,
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                Cursor = Cursors.Default,
            };
            var footer = new Label
            {
                Text = string.Format("v{0}  |  100% Offline  |  DPAPI", ReadVersion()),
                Font = new Font("Segoe UI", 8.5f),
                ForeColor = Theme.TextMuted,
                Dock = DockStyle.Bottom,
                Height = 22,
                TextAlign = ContentAlignment.MiddleCenter,
            };

            var navPanel = new Panel { Dock = DockStyle.Fill, Padding = new Padding(0, 18, 0, 0), BackColor = Theme.BgSidebar };
            _sidebar.Controls.Add(navPanel);
            _sidebar.Controls.Add(footer);
            _sidebar.Controls.Add(_statusPill);
            _sidebar.Controls.Add(sub);
            _sidebar.Controls.Add(brand);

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
                var btn = new FluentButton
                {
                    Text = label,
                    Dock = DockStyle.Top,
                    Height = 40,
                    CornerRadius = 8,
                    FillColor = Color.Transparent,
                    HoverColor = Theme.BgCardAlt,
                    ForeColor = Theme.TextSecondary,
                    Font = new Font("Segoe UI", 10f, FontStyle.Bold),
                    TextAlign = ContentAlignment.MiddleLeft,
                    Padding = new Padding(8, 0, 0, 0),
                };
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
                kv.Value.FillColor = active ? Theme.AccentSoft : Color.Transparent;
                kv.Value.HoverColor = active ? Theme.AccentSoft : Theme.BgCardAlt;
                kv.Value.ForeColor = active ? Theme.TextPrimary : Theme.TextSecondary;
                kv.Value.Invalidate();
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
            var root = new Panel { AutoScroll = true, BackColor = Theme.BgWindow };

            var top = new Panel { Dock = DockStyle.Top, Height = 58, BackColor = Theme.BgWindow };
            top.Controls.Add(new Label { Text = "Windows 11 Voice Unlock Overview", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Location = new Point(0, 0), AutoSize = true });
            top.Controls.Add(new Label { Text = "Check system readiness before locking your PC with Win + L.", Font = new Font("Segoe UI", 9.5f), ForeColor = Theme.TextSecondary, Location = new Point(0, 32), AutoSize = true });

            var verBtn = new FluentButton { Text = "v" + ReadVersion(), Size = new Size(112, 36), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(top.Width - 278, 4) };
            var refBtn = new FluentButton { Text = "Refresh Checks", Size = new Size(148, 36), FillColor = Theme.BgCardAlt, Anchor = AnchorStyles.Top | AnchorStyles.Right, Location = new Point(top.Width - 150, 4) };
            verBtn.Click += delegate { ShowView("setup"); };
            refBtn.Click += delegate { RefreshOverview(); };
            top.Controls.AddRange(new Control[] { verBtn, refBtn });

            _ovBanner = new RoundedCard { Dock = DockStyle.Top, Height = 68, BackColor = Theme.BgCard, BorderColor = Theme.Success, BorderWidth = 1.5f, Padding = new Padding(16, 12, 16, 10) };
            _ovBannerTitle = new Label { Text = "Probing system readiness...", Font = new Font("Segoe UI", 11f, FontStyle.Bold), ForeColor = Theme.Success, Dock = DockStyle.Top, Height = 24, BackColor = Theme.BgCard };
            _ovBannerSub = new Label { Text = "Checking offline AI models, voiceprint, DPAPI vault, service, and Lock Screen DLL.", Font = new Font("Segoe UI", 9f), ForeColor = Theme.TextSecondary, Dock = DockStyle.Top, Height = 20, BackColor = Theme.BgCard };
            _ovBanner.Controls.Add(_ovBannerSub);
            _ovBanner.Controls.Add(_ovBannerTitle);

            var spacer1 = new Panel { Dock = DockStyle.Top, Height = 12, BackColor = Theme.BgWindow };
            var spacer2 = new Panel { Dock = DockStyle.Top, Height = 14, BackColor = Theme.BgWindow };

            var diagCard = new RoundedCard { Dock = DockStyle.Top, Height = 268, BackColor = Theme.BgCard, Padding = new Padding(18, 12, 18, 12) };
            var grid = new TableLayoutPanel { Dock = DockStyle.Top, Height = 216, BackColor = Theme.BgCard, ColumnCount = 3 };
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 180));
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 96));
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));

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
                grid.RowStyles.Add(new RowStyle(SizeType.Absolute, 35));
                var lbl = new Label { Text = rows[i, 1], Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), ForeColor = Theme.TextPrimary, BackColor = Theme.BgCard, TextAlign = ContentAlignment.MiddleLeft, Dock = DockStyle.Fill };
                var badge = new FluentButton { Text = "...", CornerRadius = 6, FillColor = Theme.BgCardAlt, HoverColor = Theme.BgCardAlt, ForeColor = Theme.TextSecondary, Font = new Font("Segoe UI", 8.5f, FontStyle.Bold), Dock = DockStyle.Fill, Margin = new Padding(6, 5, 10, 5), Cursor = Cursors.Default };
                var detail = new Label { Text = "Checking...", Font = new Font("Segoe UI", 9f), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, TextAlign = ContentAlignment.MiddleLeft, Dock = DockStyle.Fill };
                grid.Controls.Add(lbl, 0, i);
                grid.Controls.Add(badge, 1, i);
                grid.Controls.Add(detail, 2, i);
                _ovBadges[rk] = badge;
                _ovDetails[rk] = detail;
            }
            _ovMicLabel = new Label { Dock = DockStyle.Bottom, Height = 26, Font = new Font("Segoe UI", 9f), ForeColor = Theme.Success, BackColor = Theme.BgCard, TextAlign = ContentAlignment.MiddleLeft };
            diagCard.Controls.Add(_ovMicLabel);
            diagCard.Controls.Add(grid);

            var actions = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 56, Padding = new Padding(0, 10, 0, 0), BackColor = Theme.BgWindow };
            var b1 = new FluentButton { Text = "1. Run One-Click Setup", Size = new Size(196, 40), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Margin = new Padding(0, 0, 16, 0) };
            var b2 = new FluentButton { Text = "2. Enroll Voice", Size = new Size(152, 40), FillColor = Theme.BgCardAlt, Margin = new Padding(0, 0, 16, 0) };
            var b3 = new FluentButton { Text = "3. Save Windows Password", Size = new Size(216, 40), FillColor = Theme.BgCardAlt };
            b1.Click += delegate { ShowView("setup"); };
            b2.Click += delegate { ShowView("enroll"); };
            b3.Click += delegate { ShowView("security"); };
            actions.Controls.AddRange(new Control[] { b1, b2, b3 });

            root.Controls.Add(actions);
            root.Controls.Add(spacer2);
            root.Controls.Add(diagCard);
            root.Controls.Add(spacer1);
            root.Controls.Add(_ovBanner);
            root.Controls.Add(top);
            return root;
        }

        private void RefreshOverview()
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                bool modelsOk = File.Exists(Path.Combine(_baseDir, "models", "ecapa_tdnn.onnx")) &&
                                Directory.Exists(Path.Combine(_baseDir, "models", "vosk-model-small-en-us-0.15"));
                bool vpOk = File.Exists(Path.Combine(_baseDir, "user_voiceprint.dat"));
                bool vaultOk = File.Exists(Path.Combine(_baseDir, "service", "vault.dat"));

                bool svcOk = false;
                string svcDetail = "VoiceAuthService not found.";
                try
                {
                    using (var sc = new ServiceController("VoiceAuthService"))
                    {
                        svcOk = (sc.Status == ServiceControllerStatus.Running);
                        svcDetail = string.Format("VoiceAuthService is {0} (LocalSystem).", sc.Status);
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
                        byte[] req = Encoding.UTF8.GetBytes("CMD:STATUS\n");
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
                        provOk = (rk != null);
                }
                catch { }

                string micTxt = "Active Microphone: Select and test in Enroll Voice tab.";
                string micCfg = Path.Combine(_baseDir, "mic_config.json");
                if (File.Exists(micCfg))
                {
                    try
                    {
                        var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(micCfg, Encoding.UTF8));
                        if (data != null && data.ContainsKey("device_name"))
                            micTxt = "Active Microphone (Verified): " + Convert.ToString(data["device_name"]);
                    }
                    catch { }
                }

                bool allReady = modelsOk && vpOk && vaultOk && svcOk && pipeOk && provOk;
                BeginInvoke((MethodInvoker)delegate
                {
                    SetOverviewRow("models", modelsOk, modelsOk ? "ECAPA-TDNN ONNX and Vosk ASR ready." : "Run One-Click Setup to download models.");
                    SetOverviewRow("voiceprint", vpOk, vpOk ? string.Format("Enrolled (192-dim embedding, user '{0}').", Environment.UserName) : "Enroll Voice in Tab 3.");
                    SetOverviewRow("vault", vaultOk, vaultOk ? "Encrypted Windows logon credential present." : "Save Windows Password/PIN in Tab 4.");
                    SetOverviewRow("service", svcOk, svcDetail);
                    SetOverviewRow("pipe", pipeOk, pipeDetail);
                    SetOverviewRow("provider", provOk, provOk ? "VoiceCredentialProvider.dll registered with LogonUI." : "Run One-Click Setup to register.");

                    _ovMicLabel.Text = micTxt;
                    _ovMicLabel.ForeColor = File.Exists(micCfg) ? Theme.Success : Theme.Warning;
                    _ovBanner.BorderColor = allReady ? Theme.Success : Theme.Warning;
                    _ovBanner.Invalidate();
                    _ovBannerTitle.Text = allReady ? "Ready for Windows 11 Lock Screen (Win + L)" : "Action Needed Before Locking";
                    _ovBannerTitle.ForeColor = allReady ? Theme.Success : Theme.Warning;
                    _ovBannerSub.Text = allReady ? "All biometric models, service IPC, DPAPI vault, and LogonUI tile checks passed." : "Complete the highlighted steps below.";
                    _statusPill.Text = allReady ? "Lock Screen Ready" : "Setup Incomplete";
                    _statusPill.FillColor = allReady ? Theme.SuccessSoft : Theme.WarningSoft;
                    _statusPill.HoverColor = _statusPill.FillColor;
                    _statusPill.ForeColor = allReady ? Theme.Success : Theme.Warning;
                    _statusPill.Invalidate();
                });
            });
        }

        private void SetOverviewRow(string key, bool ok, string detail)
        {
            if (_ovBadges.ContainsKey(key))
            {
                _ovBadges[key].Text = ok ? "READY" : "MISSING";
                _ovBadges[key].FillColor = ok ? Theme.SuccessSoft : Theme.WarningSoft;
                _ovBadges[key].HoverColor = _ovBadges[key].FillColor;
                _ovBadges[key].ForeColor = ok ? Theme.Success : Theme.Warning;
                _ovBadges[key].Invalidate();
            }
            if (_ovDetails.ContainsKey(key)) _ovDetails[key].Text = detail;
        }

        private Panel BuildSetupPanel()
        {
            var root = new Panel { AutoScroll = true, BackColor = Theme.BgWindow };
            var hdr = new Label { Text = "One-Click Silent Setup", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Dock = DockStyle.Top, Height = 34 };
            var sub = new Label { Text = "Downloads AI models, installs VoiceAuthService, and registers VoiceCredentialProvider.dll.", Font = new Font("Segoe UI", 9.5f), ForeColor = Theme.TextSecondary, Dock = DockStyle.Top, Height = 26 };

            var btnRow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 46, Padding = new Padding(0, 6, 0, 6), BackColor = Theme.BgWindow };
            _setupRunBtn = new FluentButton { Text = "Run Complete One-Click Setup", Size = new Size(240, 40), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Margin = new Padding(0, 0, 16, 0) };
            _setupRunBtn.Click += delegate { RunOneClickSetup(); };
            _setupNextBtn = new FluentButton { Text = "Next: Enroll Your Voice ->", Size = new Size(220, 40), FillColor = Theme.Success, HoverColor = Theme.Success };
            _setupNextBtn.Visible = false;
            _setupNextBtn.Click += delegate { ShowView("enroll"); };
            btnRow.Controls.AddRange(new Control[] { _setupRunBtn, _setupNextBtn });

            _setupLog = new TextBox
            {
                Dock = DockStyle.Fill,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = Theme.BgCard,
                ForeColor = Theme.TextPrimary,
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
            var root = new Panel { AutoScroll = true, BackColor = Theme.BgWindow };
            var hdr = new Label { Text = "Guided Voice Enrollment & Live Test", UseMnemonic = false, Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Dock = DockStyle.Top, Height = 36 };

            // Card 1: Microphone (exact match to screenshot 2)
            var micCard = new RoundedCard { Dock = DockStyle.Top, Height = 90, BackColor = Theme.BgCard, Padding = new Padding(14) };
            micCard.Controls.Add(new Label { Text = "Microphone:", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Location = new Point(14, 14), AutoSize = true });
            _micCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, FlatStyle = FlatStyle.Flat, Location = new Point(112, 10), Width = 470, Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right };
            var testMicBtn = new FluentButton { Text = "Test Mic (2s)", Size = new Size(128, 34), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Location = new Point(14, 48) };
            var autoMicBtn = new FluentButton { Text = "Auto-Detect Mic", Size = new Size(150, 34), FillColor = Theme.BgCardAlt, Location = new Point(156, 48) };
            var refMicBtn = new FluentButton { Text = "Refresh", Size = new Size(100, 34), FillColor = Theme.BgCardAlt, Location = new Point(320, 48) };
            testMicBtn.Click += delegate { RunWorkerAction("test-mic"); };
            autoMicBtn.Click += delegate { RunWorkerAction("auto-detect"); };
            refMicBtn.Click += delegate { LoadMicsAsync(); };
            micCard.Controls.AddRange(new Control[] { _micCombo, testMicBtn, autoMicBtn, refMicBtn });

            var sp1 = new Panel { Dock = DockStyle.Top, Height = 10, BackColor = Theme.BgWindow };

            // Card 2: Passphrase
            var phraseCard = new RoundedCard { Dock = DockStyle.Top, Height = 76, BackColor = Theme.BgCard, Padding = new Padding(14) };
            phraseCard.Controls.Add(new Label { Text = "Target Passphrase (speak clearly across 5 voice modulations):", Font = new Font("Segoe UI", 9f), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Location = new Point(14, 10), AutoSize = true });
            _phraseBox = new TextBox { Text = "hello hello", BackColor = Color.FromArgb(0x2A, 0x2F, 0x3A), ForeColor = Theme.TextPrimary, BorderStyle = BorderStyle.FixedSingle, Location = new Point(14, 34), Width = 520, Font = new Font("Segoe UI", 10.5f, FontStyle.Bold) };
            _phrasePreview = new Label { Text = "\"hello hello\"", Font = new Font("Segoe UI", 10f, FontStyle.Bold), ForeColor = Theme.Accent, BackColor = Theme.BgCard, Location = new Point(548, 37), AutoSize = true };
            _phraseBox.TextChanged += delegate { _phrasePreview.Text = "\"" + _phraseBox.Text.Trim() + "\""; };
            phraseCard.Controls.AddRange(new Control[] { _phraseBox, _phrasePreview });

            var sp2 = new Panel { Dock = DockStyle.Top, Height = 10, BackColor = Theme.BgWindow };

            // Row 3: 5 Take cards
            var takesFlow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 62, BackColor = Theme.BgWindow, Padding = new Padding(0) };
            string[] takeNames = { "Take 1\nNormal Voice", "Take 2\nSoft / Morning", "Take 3\nFirm / Clear", "Take 4\nFast Cadence", "Take 5\nVaried Pitch" };
            for (int i = 0; i < 5; i++)
            {
                int idx = i + 1;
                var tb = new FluentButton
                {
                    Text = takeNames[i],
                    Size = new Size(128, 52),
                    CornerRadius = 8,
                    FillColor = (idx == 1) ? Theme.Accent : Theme.BgCard,
                    HoverColor = (idx == 1) ? Theme.AccentHover : Theme.BgCardAlt,
                    Font = new Font("Segoe UI", 8.5f, FontStyle.Bold),
                    Margin = new Padding(0, 0, 10, 0),
                };
                tb.Click += delegate { SelectTake(idx); };
                _takeButtons[i] = tb;
                takesFlow.Controls.Add(tb);
            }

            var sp3 = new Panel { Dock = DockStyle.Top, Height = 10, BackColor = Theme.BgWindow };

            // Card 4: Live Meter & Controls (exact match to screenshot 2)
            var meterCard = new RoundedCard { Dock = DockStyle.Top, Height = 236, BackColor = Theme.BgCard, Padding = new Padding(16) };
            _enrollVerifyLbl = new Label { Text = "Click 'Test Mic (2s)' or press 'MIC IDLE' to record Take 1.", Font = new Font("Segoe UI", 9.5f), ForeColor = Theme.Success, BackColor = Theme.BgCard, Dock = DockStyle.Top, Height = 24, TextAlign = ContentAlignment.MiddleCenter };
            _enrollStyleLbl = new Label { Text = "Style Guide (Normal Voice): Speak naturally at your normal desk distance.", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), ForeColor = Theme.AccentHover, BackColor = Theme.BgCard, Dock = DockStyle.Top, Height = 24, TextAlign = ContentAlignment.MiddleCenter };

            var pillRow = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 50, BackColor = Theme.BgCard, FlowDirection = FlowDirection.LeftToRight, Padding = new Padding(6, 6, 0, 0) };
            _micIdleBtn = new FluentButton { Text = "MIC IDLE (Record Take)", Size = new Size(204, 36), CornerRadius = 18, FillColor = Theme.BgCardAlt, Margin = new Padding(0, 0, 12, 0) };
            _micIdleBtn.Click += delegate { RecordSelectedTake(); };
            _enrollSaveBtn = new FluentButton { Text = "Save Voiceprint", Size = new Size(146, 36), FillColor = Theme.Success, HoverColor = Theme.Success, Enabled = false, Margin = new Padding(0, 0, 12, 0) };
            _enrollSaveBtn.Click += delegate { FinalizeEnrollment(); };
            var resetBtn = new FluentButton { Text = "Reset Takes from First", Size = new Size(184, 36), FillColor = Theme.BgCardAlt, Margin = new Padding(0, 0, 12, 0) };
            resetBtn.Click += delegate { ResetEnrollmentTakes(); };
            var liveBtn = new FluentButton { Text = "Live Test Mic", Size = new Size(124, 36), FillColor = Theme.BgCardAlt };
            liveBtn.Click += delegate { RunLiveTest(); };
            pillRow.Controls.AddRange(new Control[] { _micIdleBtn, _enrollSaveBtn, resetBtn, liveBtn });

            var lblAc = new Label { Text = "Acoustic Input Level", Font = new Font("Segoe UI", 8.5f), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Dock = DockStyle.Top, Height = 20, TextAlign = ContentAlignment.MiddleCenter };
            _levelBar = new FluentPillBar { Dock = DockStyle.Top, Height = 10, Value = 4 };
            var spBar = new Panel { Dock = DockStyle.Top, Height = 8, BackColor = Theme.BgCard };
            var lblPr = new Label { Text = "Take Progress", Font = new Font("Segoe UI", 8.5f), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Dock = DockStyle.Top, Height = 20, TextAlign = ContentAlignment.MiddleCenter };
            _takeProgressBar = new FluentPillBar { Dock = DockStyle.Top, Height = 10, Value = 0 };
            _enrollCheckLbl = new Label { Text = "Single Voice Check: Ready  |  Phrase Match: Ready", Font = new Font("Segoe UI", 8.5f), ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Dock = DockStyle.Top, Height = 26, TextAlign = ContentAlignment.MiddleCenter };
            _enrollNextBtn = new FluentButton { Text = "Next: Save Windows Password ->", Dock = DockStyle.Bottom, Height = 30, FillColor = Theme.Success, HoverColor = Theme.Success, Visible = false };
            _enrollNextBtn.Click += delegate { ShowView("security"); };

            meterCard.Controls.Add(_enrollNextBtn);
            meterCard.Controls.Add(_enrollCheckLbl);
            meterCard.Controls.Add(_takeProgressBar);
            meterCard.Controls.Add(lblPr);
            meterCard.Controls.Add(spBar);
            meterCard.Controls.Add(_levelBar);
            meterCard.Controls.Add(lblAc);
            meterCard.Controls.Add(pillRow);
            meterCard.Controls.Add(_enrollStyleLbl);
            meterCard.Controls.Add(_enrollVerifyLbl);

            root.Controls.Add(meterCard);
            root.Controls.Add(sp3);
            root.Controls.Add(takesFlow);
            root.Controls.Add(sp2);
            root.Controls.Add(phraseCard);
            root.Controls.Add(sp1);
            root.Controls.Add(micCard);
            root.Controls.Add(hdr);
            return root;
        }

        private void SelectTake(int take)
        {
            _selectedTake = take;
            string[] guides =
            {
                "Style Guide (Normal Voice): Speak naturally at your normal desk distance.",
                "Style Guide (Soft / Morning): Speak gently in a low, relaxed morning voice.",
                "Style Guide (Firm / Clear): Speak firmly and clearly with steady volume.",
                "Style Guide (Fast Cadence): Speak the exact same phrase slightly faster.",
                "Style Guide (Varied Pitch): Speak slightly higher or deeper intonation."
            };
            _enrollStyleLbl.Text = guides[Math.Max(0, Math.Min(4, take - 1))];
            for (int i = 0; i < 5; i++)
            {
                if (_takeDone[i])
                {
                    _takeButtons[i].FillColor = Theme.SuccessSoft;
                    _takeButtons[i].HoverColor = Theme.SuccessSoft;
                    _takeButtons[i].ForeColor = Theme.Success;
                }
                else if ((i + 1) == _selectedTake)
                {
                    _takeButtons[i].FillColor = Theme.Accent;
                    _takeButtons[i].HoverColor = Theme.AccentHover;
                    _takeButtons[i].ForeColor = Theme.TextPrimary;
                }
                else
                {
                    _takeButtons[i].FillColor = Theme.BgCard;
                    _takeButtons[i].HoverColor = Theme.BgCardAlt;
                    _takeButtons[i].ForeColor = Theme.TextPrimary;
                }
                _takeButtons[i].Invalidate();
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
                    if (d != null && d.ContainsKey("devices") && d.ContainsKey("indices"))
                    {
                        var devs = d["devices"] as System.Collections.IList;
                        var idxs = d["indices"] as System.Collections.IList;
                        if (devs != null && idxs != null)
                        {
                            object sel = d.ContainsKey("selected_index") ? d["selected_index"] : null;
                            BeginInvoke((MethodInvoker)delegate
                            {
                                _micCombo.Items.Clear();
                                _micIndices.Clear();
                                int selPos = 0;
                                int count = Math.Min(devs.Count, idxs.Count);
                                for (int i = 0; i < count; i++)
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
                }
                catch { }
            });
        }

        private void RunWorkerAction(string cmd)
        {
            int? dev = SelectedMicIndex();
            string devName = (_micCombo.SelectedItem ?? "").ToString();
            _enrollVerifyLbl.Text = cmd == "auto-detect" ? "Auto-detecting active microphone... Speak now." : "Testing microphone for 2 seconds...";
            _enrollVerifyLbl.ForeColor = Theme.AccentHover;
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
                            _enrollVerifyLbl.Text = Convert.ToString(d["msg"]);
                            _enrollVerifyLbl.ForeColor = ok ? Theme.Success : Theme.Warning;
                        }
                        if (cmd == "auto-detect" && d != null && d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]))
                            LoadMicsAsync();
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
            _phraseBox.Enabled = false;
            _micIdleBtn.Text = "RECORDING...";
            _enrollVerifyLbl.Text = string.Format("Listening for Take {0}... Say \"{1}\" clearly.", take, phrase);
            _enrollVerifyLbl.ForeColor = Theme.AccentHover;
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
                        _levelBar.Value = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["rms"]) * 100)));
                        _takeProgressBar.Value = Math.Min(100, Math.Max(0, (int)(Convert.ToDouble(d["progress"]) * 100)));
                    }
                    else if (tp == "result")
                    {
                        _micIdleBtn.Text = "MIC IDLE (Record Take)";
                        bool ok = d.ContainsKey("ok") && Convert.ToBoolean(d["ok"]);
                        _enrollVerifyLbl.Text = Convert.ToString(d["msg"]);
                        _enrollVerifyLbl.ForeColor = ok ? Theme.Success : Theme.Danger;
                        if (ok)
                        {
                            _takeDone[take - 1] = true;
                            int nextTake = take;
                            for (int i = 0; i < 5; i++) { if (!_takeDone[i]) { nextTake = i + 1; break; } }
                            SelectTake(nextTake);
                            bool all5 = true;
                            for (int i = 0; i < 5; i++) if (!_takeDone[i]) all5 = false;
                            _enrollSaveBtn.Enabled = all5;
                            _phraseBox.Enabled = all5;
                            _phraseBox.ReadOnly = !all5;
                        }
                        else
                        {
                            bool anyDone = false;
                            for (int i = 0; i < 5; i++) if (_takeDone[i]) anyDone = true;
                            _phraseBox.Enabled = !anyDone;
                            _phraseBox.ReadOnly = anyDone;
                        }
                    }
                });
            });
        }

        private void ResetEnrollmentTakes()
        {
            try { if (Directory.Exists(_sessionDir)) Directory.Delete(_sessionDir, true); } catch { }
            for (int i = 0; i < 5; i++) _takeDone[i] = false;
            _phraseBox.Enabled = true;
            _phraseBox.ReadOnly = false;
            _enrollSaveBtn.Enabled = false;
            _enrollNextBtn.Visible = false;
            _takeProgressBar.Value = 0;
            SelectTake(1);
            _enrollVerifyLbl.Text = "All takes cleared. Ready from Take 1.";
            _enrollVerifyLbl.ForeColor = Theme.TextSecondary;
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
                    _enrollVerifyLbl.Text = d != null && d.ContainsKey("msg") ? Convert.ToString(d["msg"]) : "Done";
                    _enrollVerifyLbl.ForeColor = ok ? Theme.Success : Theme.Danger;
                    if (ok)
                    {
                        _phraseBox.Enabled = true;
                        _phraseBox.ReadOnly = false;
                        _enrollNextBtn.Visible = true;
                        RefreshOverview();
                    }
                });
            });
        }

        private void RunLiveTest()
        {
            int? dev = SelectedMicIndex();
            _enrollVerifyLbl.Text = "Live Test: Speak your passphrase now...";
            _enrollVerifyLbl.ForeColor = Theme.AccentHover;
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
                        _enrollVerifyLbl.Text = ok
                            ? string.Format("LIVE TEST PASSED (similarity {0:F2}): {1}", score, detail)
                            : string.Format("LIVE TEST FAILED: {0}", detail);
                        _enrollVerifyLbl.ForeColor = ok ? Theme.Success : Theme.Danger;
                    }
                });
            });
        }

        private Panel BuildVaultPanel()
        {
            var root = new Panel { AutoScroll = true, BackColor = Theme.BgWindow };
            root.Controls.Add(new Label { Text = "Required so Windows 11 LogonUI can unlock your desktop after voice authentication succeeds.", ForeColor = Theme.TextSecondary, Dock = DockStyle.Top, Height = 26 });
            root.Controls.Add(new Label { Text = "DPAPI Windows Password Vault", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Dock = DockStyle.Top, Height = 34 });

            var card = new RoundedCard { Dock = DockStyle.Top, Height = 400, BackColor = Theme.BgCard, Padding = new Padding(20) };
            _vaultBadge = new Label { Text = "Checking vault...", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 16), Width = 620, Height = 24 };

            card.Controls.Add(new Label { Text = "Credential Type", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 48), AutoSize = true });
            _credTypeCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, Location = new Point(20, 70), Width = 280 };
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

            card.Controls.Add(new Label { Text = "Windows Username", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 106), AutoSize = true });
            _vaultUserBox = new TextBox { Text = Environment.UserName, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, BorderStyle = BorderStyle.FixedSingle, Location = new Point(20, 128), Width = 440 };

            _vaultPassLabel = new Label { Text = "Windows / Microsoft Account Password", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 164), AutoSize = true };
            _vaultPassBox = new TextBox { UseSystemPasswordChar = true, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, BorderStyle = BorderStyle.FixedSingle, Location = new Point(20, 186), Width = 440 };

            card.Controls.Add(new Label { Text = "Confirm Password / PIN", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 222), AutoSize = true });
            _vaultConfirmBox = new TextBox { UseSystemPasswordChar = true, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, BorderStyle = BorderStyle.FixedSingle, Location = new Point(20, 244), Width = 440 };

            _vaultShowCheck = new CheckBox { Text = "Show password characters", ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Location = new Point(20, 276), AutoSize = true };
            _vaultShowCheck.CheckedChanged += delegate
            {
                bool show = _vaultShowCheck.Checked;
                _vaultPassBox.UseSystemPasswordChar = !show;
                _vaultConfirmBox.UseSystemPasswordChar = !show;
            };

            _vaultFeedback = new Label { Text = "Encrypted locally via Windows CryptProtectData (DPAPI). Never stored in plaintext.", ForeColor = Theme.TextMuted, BackColor = Theme.BgCard, Location = new Point(20, 308), Width = 640, Height = 24 };
            var saveBtn = new FluentButton { Text = "Encrypt & Save to DPAPI Vault", Size = new Size(240, 40), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Location = new Point(20, 344) };
            saveBtn.Click += delegate { SaveVault(); };
            _vaultNextBtn = new FluentButton { Text = "Next: Finish & Overview ->", Size = new Size(228, 40), FillColor = Theme.Success, HoverColor = Theme.Success, Location = new Point(278, 344), Visible = false };
            _vaultNextBtn.Click += delegate { ShowView("overview"); };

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
            _vaultBadge.ForeColor = ok ? Theme.Success : Theme.Warning;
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
                _vaultFeedback.ForeColor = Theme.Danger;
                return;
            }
            if (isPin && pass.Trim().Length < 4)
            {
                _vaultFeedback.Text = "Windows Hello PIN must be at least 4 characters.";
                _vaultFeedback.ForeColor = Theme.Danger;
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
                        _vaultFeedback.Text = "Windows rejected this password. Enter your real Windows/Microsoft password or switch to Windows Hello PIN mode.";
                        _vaultFeedback.ForeColor = Theme.Danger;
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
                _vaultFeedback.ForeColor = Theme.Danger;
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
                    _vaultFeedback.ForeColor = Theme.Success;
                    _vaultNextBtn.Visible = true;
                    RefreshVaultStatus();
                    RefreshOverview();
                }
                else
                {
                    _vaultFeedback.Text = "DPAPI vault encryption failed.";
                    _vaultFeedback.ForeColor = Theme.Danger;
                }
            }
        }

        private Panel BuildSettingsPanel()
        {
            var root = new Panel { AutoScroll = true, BackColor = Theme.BgWindow };
            root.Controls.Add(new Label { Text = "Sensitivity, liveness anti-spoof, and Lock Screen repair controls.", ForeColor = Theme.TextSecondary, Dock = DockStyle.Top, Height = 26 });
            root.Controls.Add(new Label { Text = "Repair & Security Settings", Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.TextPrimary, Dock = DockStyle.Top, Height = 34 });

            var card = new RoundedCard { Dock = DockStyle.Top, Height = 240, BackColor = Theme.BgCard, Padding = new Padding(20) };
            card.Controls.Add(new Label { Text = "Speaker Verification Sensitivity", Font = new Font("Segoe UI", 9.5f, FontStyle.Bold), BackColor = Theme.BgCard, Location = new Point(20, 18), AutoSize = true });
            _sensCombo = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, BackColor = Theme.BgCardAlt, ForeColor = Theme.TextPrimary, Location = new Point(20, 42), Width = 280 };
            _sensCombo.Items.AddRange(new object[] { "Balanced (0.72)", "Strict (0.78)", "Relaxed (0.65)" });
            _sensCombo.SelectedIndex = 0;

            _livenessCheck = new CheckBox { Text = "Enable Anti-Spoof Liveness Detection", Checked = true, ForeColor = Theme.TextPrimary, BackColor = Theme.BgCard, Location = new Point(20, 82), AutoSize = true };
            _settingsFeedback = new Label { Text = "Changes apply to service/VoiceAuthService and Lock Screen immediately.", ForeColor = Theme.TextSecondary, BackColor = Theme.BgCard, Location = new Point(20, 118), Width = 620, Height = 24 };

            var applyBtn = new FluentButton { Text = "Save Security Settings", Size = new Size(188, 38), FillColor = Theme.Accent, HoverColor = Theme.AccentHover, Location = new Point(20, 158) };
            applyBtn.Click += delegate { SaveSettings(); };
            var restartBtn = new FluentButton { Text = "Restart VoiceAuthService", Size = new Size(198, 38), FillColor = Theme.BgCardAlt, Location = new Point(224, 158) };
            restartBtn.Click += delegate { RestartService(); };
            var regBtn = new FluentButton { Text = "Re-register Lock Screen DLL", Size = new Size(212, 38), FillColor = Theme.BgCardAlt, Location = new Point(438, 158) };
            regBtn.Click += delegate { RunCommandLogged("cmd.exe", string.Format("/c \"{0}\"", Path.Combine(_baseDir, "register_provider.bat"))); _settingsFeedback.Text = "Re-registered VoiceCredentialProvider.dll."; _settingsFeedback.ForeColor = Theme.Success; };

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
                _settingsFeedback.ForeColor = Theme.Warning;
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
                _settingsFeedback.ForeColor = Theme.Success;
            }
            catch (Exception ex)
            {
                _settingsFeedback.Text = "Failed saving settings: " + ex.Message;
                _settingsFeedback.ForeColor = Theme.Danger;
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
                _settingsFeedback.ForeColor = Theme.Success;
                RefreshOverview();
            }
            catch (Exception ex)
            {
                _settingsFeedback.Text = "Service restart failed: " + ex.Message;
                _settingsFeedback.ForeColor = Theme.Danger;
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
    }
}
