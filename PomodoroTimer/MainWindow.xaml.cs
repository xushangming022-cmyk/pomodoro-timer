using System.ComponentModel;
using System.IO;
using System.Text.Json;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Threading;
using PomodoroTimer.Helpers;

namespace PomodoroTimer;

public partial class MainWindow : Window
{
    // ── Settings ──
    private int _focusMinutes = 25;
    private int _shortBreakMinutes = 5;
    private int _longBreakMinutes = 15;
    private int _longBreakInterval = 4;

    // ── State ──
    private bool _isFocus = true;
    private bool _isRunning;
    private bool _isPaused;
    private int _remaining;
    private int _total;
    private int _pomodoroCount;
    private int _todayCount;
    private bool _isDark;
    private bool _isPinned;

    private readonly DispatcherTimer _timer = new() { Interval = TimeSpan.FromSeconds(1) };
    private readonly string _settingsPath;

    // ── Cached brushes (avoid per-tick allocations) ──
    private readonly SolidColorBrush _focusBrush = new(Color.FromRgb(0xC7, 0x5B, 0x49));
    private readonly SolidColorBrush _breakBrush = new(Color.FromRgb(0x2E, 0xCC, 0x71));
    private readonly SolidColorBrush _darkBgBrush = new(Color.FromArgb(0xF0, 0x1E, 0x1E, 0x2E));
    private readonly SolidColorBrush _darkBorderBrush = new(Color.FromArgb(0x30, 0x30, 0x30, 0x40));
    private readonly SolidColorBrush _lightBgBrush = new(Color.FromArgb(0xF8, 0xF8, 0xF8, 0xFA));
    private readonly SolidColorBrush _lightBorderBrush = new(Color.FromArgb(0x20, 0xA0, 0xA0, 0xA0));

    private string CurrentColorHex => _isFocus ? "#C75B49" : "#2ECC71";

    public MainWindow()
    {
        InitializeComponent();
        _settingsPath = Path.Combine(
            Path.GetDirectoryName(System.Reflection.Assembly.GetExecutingAssembly().Location)!,
            "settings.json");
        _timer.Tick += TimerTick;
        LoadSettings();
        SyncAll();
        Loaded += (_, _) =>
        {
            NativeMethods.EnableAcrylic(this, _isDark ? 0xE01E1E2E : 0xE0F6F0EB);
            ApplyTheme();
        };
    }

    // ── Timer Core ──

    private void StartTimer()
    {
        if (!_isRunning)
        {
            if (!_isPaused)
                _total = _remaining;
            _isRunning = true;
            _isPaused = false;
            _timer.Start();
            UpdateButtons();
        }
    }

    private void PauseTimer()
    {
        if (!_isRunning) return;
        _isRunning = false;
        _isPaused = true;
        _timer.Stop();
        UpdateButtons();
        SyncAll();
    }

    private void ResetTimer()
    {
        _timer.Stop();
        _isRunning = false;
        _isPaused = false;
        LoadModeTime();
        UpdateButtons();
        SyncAll();
        SaveSettings();
    }

    private void TimerTick(object? sender, EventArgs e)
    {
        if (_remaining > 0)
        {
            _remaining--;
            SyncAll();
        }
        else
        {
            _timer.Stop();
            _isRunning = false;
            OnPhaseComplete();
        }
    }

    private void OnPhaseComplete()
    {
        PlaySound();
        FlashWindow();

        if (_isFocus)
        {
            _pomodoroCount++;
            _todayCount++;
            MessageBox.Show(
                $"专注完成！已完成 {_todayCount} 个番茄 🎉",
                "时间到！",
                MessageBoxButton.OK,
                MessageBoxImage.Information);
        }
        else
        {
            MessageBox.Show(
                "休息时间到，开始新的专注吧 💪",
                "休息结束",
                MessageBoxButton.OK,
                MessageBoxImage.Information);
        }

        _isFocus = !_isFocus;
        LoadModeTime();
        UpdateButtons();
        SyncAll();
        SaveSettings();
    }

    private void LoadModeTime()
    {
        _remaining = (_isFocus ? _focusMinutes : _shortBreakMinutes) * 60;
        if (!_isFocus && _pomodoroCount > 0 &&
            _pomodoroCount % _longBreakInterval == 0)
            _remaining = _longBreakMinutes * 60;
        _total = _remaining;
    }

    private void UpdateButtons()
    {
        StartBtn.Content = _isPaused ? "继续" : "开始";
        StartBtn.IsEnabled = !_isRunning;
        PauseBtn.IsEnabled = _isRunning;
        ResetBtn.IsEnabled = _isRunning || _isPaused;
    }

    private void SyncAll()
    {
        UpdateArc(Math.Clamp((double)_remaining / _total, 0, 1));

        TimerText.Text = $"{_remaining / 60:D2}:{_remaining % 60:D2}";

        var brush = _isFocus ? _focusBrush : _breakBrush;
        PhaseText.Foreground = brush;
        ModeText.Text = _isFocus ? "专注" : "休息";
        ModeText.Foreground = brush;
        ProgressArc.Stroke = brush;

        if (_isRunning)
            PhaseText.Text = _isFocus ? "专注工作中 💪" : "休息中 😊";
        else if (_isPaused)
            PhaseText.Text = "已暂停 ⏸️";
        else
            PhaseText.Text = _isFocus ? "准备开始专注" : "休息一下吧";

        int nth = (_pomodoroCount % _longBreakInterval) + 1;
        SessionText.Text = $"第 {nth} 轮 · 今日完成 {_todayCount} 个番茄";
        StatsText.Text = $"今日进度: {_todayCount}/8 个番茄";
    }

    private void UpdateArc(double progress)
    {
        double cx = 85, cy = 85, r = 80;
        var geo = new StreamGeometry();

        if (progress <= 0)
        {
            ProgressArc.Data = null;
            return;
        }

        using (var ctx = geo.Open())
        {
            var start = new Point(cx, cy - r);
            ctx.BeginFigure(start, false, false);

            if (progress >= 1)
            {
                ctx.ArcTo(new Point(cx, cy + r), new Size(r, r), 0,
                          false, SweepDirection.Clockwise, true, false);
                ctx.ArcTo(new Point(cx, cy - r), new Size(r, r), 0,
                          false, SweepDirection.Clockwise, true, false);
            }
            else
            {
                double rad = progress * 2 * Math.PI - Math.PI / 2;
                var end = new Point(cx + r * Math.Cos(rad), cy + r * Math.Sin(rad));
                ctx.ArcTo(end, new Size(r, r), 0,
                          progress > 0.5, SweepDirection.Clockwise, true, false);
            }
        }
        geo.Freeze();
        ProgressArc.Data = geo;
    }

    private void PlaySound()
    {
        try
        {
            for (int i = 0; i < 3; i++)
                Console.Beep(800 + i * 200, 200);
        }
        catch { }
    }

    private async void FlashWindow()
    {
        Topmost = true;
        await Task.Delay(600);
        Topmost = _isPinned;
    }

    // ── Theme ──

    private void ApplyTheme()
    {
        if (_isDark)
        {
            RootBorder.Background = _darkBgBrush;
            RootBorder.BorderBrush = _darkBorderBrush;
        }
        else
        {
            RootBorder.Background = _lightBgBrush;
            RootBorder.BorderBrush = _lightBorderBrush;
        }
        NativeMethods.SetDarkMode(this, _isDark);
        NativeMethods.EnableAcrylic(this, _isDark ? 0xE01E1E2E : 0xE0F6F0EB);
        SyncAll();
    }

    // ── Settings Persistence ──

    private void LoadSettings()
    {
        try
        {
            if (!File.Exists(_settingsPath)) { LoadModeTime(); return; }
            var json = File.ReadAllText(_settingsPath);
            var s = JsonSerializer.Deserialize<SettingsData>(json);
            if (s == null) { LoadModeTime(); return; }

            _focusMinutes = s.FocusMinutes;
            _shortBreakMinutes = s.ShortBreakMinutes;
            _longBreakMinutes = s.LongBreakMinutes;
            _longBreakInterval = s.LongBreakInterval;
            _pomodoroCount = s.PomodoroCount;
            _isDark = s.IsDark;
            _isPinned = s.IsPinned;

            _todayCount = DateTime.TryParse(s.SavedDate, out var dt) && dt.Date == DateTime.Today
                ? s.TodayCount : 0;

            if (!string.IsNullOrEmpty(s.Task))
                TaskInput.Text = s.Task;

            DarkToggle.IsChecked = _isDark;
            PinToggle.IsChecked = _isPinned;
            if (_isPinned) Topmost = true;
        }
        catch { }
        LoadModeTime();
    }

    private void SaveSettings()
    {
        try
        {
            var s = new SettingsData
            {
                FocusMinutes = _focusMinutes,
                ShortBreakMinutes = _shortBreakMinutes,
                LongBreakMinutes = _longBreakMinutes,
                LongBreakInterval = _longBreakInterval,
                PomodoroCount = _pomodoroCount,
                TodayCount = _todayCount,
                IsDark = _isDark,
                IsPinned = _isPinned,
                Task = TaskInput.Text.Trim(),
                SavedDate = DateTime.Today.ToString("yyyy-MM-dd"),
            };
            File.WriteAllText(_settingsPath, JsonSerializer.Serialize(s, new JsonSerializerOptions { WriteIndented = true }));
        }
        catch { }
    }

    // ── Event Handlers ──

    private void TitleBar_MouseDown(object sender, MouseButtonEventArgs e)
    {
        if (e.LeftButton == MouseButtonState.Pressed)
            DragMove();
    }

    private void MinBtn_Click(object sender, RoutedEventArgs e) =>
        WindowState = WindowState.Minimized;

    private void CloseBtn_Click(object sender, RoutedEventArgs e)
    {
        SaveSettings();
        Hide();
        ((App)Application.Current).ShowTrayIcon();
    }

    private void StartBtn_Click(object sender, RoutedEventArgs e) => StartTimer();
    private void PauseBtn_Click(object sender, RoutedEventArgs e) => PauseTimer();
    private void ResetBtn_Click(object sender, RoutedEventArgs e) => ResetTimer();

    private void PinToggle_Click(object sender, RoutedEventArgs e)
    {
        _isPinned = PinToggle.IsChecked ?? false;
        Topmost = _isPinned;
        SaveSettings();
    }

    private void DarkToggle_Click(object sender, RoutedEventArgs e)
    {
        _isDark = DarkToggle.IsChecked ?? false;
        ApplyTheme();
        SaveSettings();
    }

    protected override void OnClosing(CancelEventArgs e)
    {
        SaveSettings();
        base.OnClosing(e);
    }

    private class SettingsData
    {
        public int FocusMinutes { get; set; } = 25;
        public int ShortBreakMinutes { get; set; } = 5;
        public int LongBreakMinutes { get; set; } = 15;
        public int LongBreakInterval { get; set; } = 4;
        public int PomodoroCount { get; set; }
        public int TodayCount { get; set; }
        public bool IsDark { get; set; }
        public bool IsPinned { get; set; }
        public string Task { get; set; } = "";
        public string SavedDate { get; set; } = "";
    }
}
