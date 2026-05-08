using System.Windows;
using System.Windows.Controls;
using Hardcodet.Wpf.TaskbarNotification;

namespace PomodoroTimer;

public partial class App : Application
{
    private TaskbarIcon? _trayIcon;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        // Tray icon is created on demand when window hides
    }

    public void ShowTrayIcon()
    {
        if (_trayIcon != null) return;

        _trayIcon = new TaskbarIcon
        {
            Icon = CreateIcon(),
            ToolTipText = "番茄时钟",
        };

        _trayIcon.TrayMouseDoubleClick += (_, _) => RestoreWindow();

        var menu = new ContextMenu();
        var showItem = new MenuItem { Header = "显示窗口" };
        showItem.Click += (_, _) => RestoreWindow();
        menu.Items.Add(showItem);

        menu.Items.Add(new Separator());

        var exitItem = new MenuItem { Header = "退出" };
        exitItem.Click += (_, _) =>
        {
            _trayIcon?.Dispose();
            Current.Shutdown();
        };
        menu.Items.Add(exitItem);

        _trayIcon.ContextMenu = menu;
    }

    public void HideTrayIcon()
    {
        _trayIcon?.Dispose();
        _trayIcon = null;
    }

    private void RestoreWindow()
    {
        if (MainWindow == null) return;
        MainWindow.Show();
        MainWindow.WindowState = WindowState.Normal;
        MainWindow.Activate();
        HideTrayIcon();
    }

    private static System.Drawing.Icon CreateIcon()
    {
        var bmp = new System.Drawing.Bitmap(16, 16);
        using (var g = System.Drawing.Graphics.FromImage(bmp))
        {
            g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            g.Clear(System.Drawing.Color.Transparent);

            using var bodyBrush = new System.Drawing.SolidBrush(System.Drawing.Color.FromArgb(0xC7, 0x5B, 0x49));
            g.FillEllipse(bodyBrush, 2, 3, 12, 11);

            using var hlBrush = new System.Drawing.SolidBrush(System.Drawing.Color.FromArgb(80, 255, 255, 255));
            g.FillEllipse(hlBrush, 5, 5, 5, 4);

            using var stemPen = new System.Drawing.Pen(System.Drawing.Color.FromArgb(0x2E, 0xCC, 0x71), 1.5f);
            g.DrawLine(stemPen, 8, 3, 8, 1);
            g.DrawLine(stemPen, 8, 1, 10, 2);
        }

        return System.Drawing.Icon.FromHandle(bmp.GetHicon());
    }
}
