using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace PomodoroTimer.Helpers;

internal static class NativeMethods
{
    // ── DwmSetWindowAttribute (Win11: acrylic/mica backdrop, rounded corners) ──

    private const int DWMWA_WINDOW_CORNER_PREFERENCE = 33;
    private const int DWMWA_SYSTEMBACKDROP_TYPE = 38;

    private const int DWMWCP_ROUND = 2;
    private const int DWMSBT_TABBEDWINDOW = 3; // acrylic backdrop

    [DllImport("dwmapi.dll", PreserveSig = true)]
    private static extern int DwmSetWindowAttribute(
        IntPtr hwnd, int attr, ref int attrValue, int attrSize);

    // ── SetWindowCompositionAttribute (Win10: acrylic blur) ──

    private enum AccentState
    {
        ACCENT_DISABLED = 0,
        ACCENT_ENABLE_GRADIENT = 1,
        ACCENT_ENABLE_TRANSPARENTGRADIENT = 2,
        ACCENT_ENABLE_BLURBEHIND = 3,
        ACCENT_ENABLE_ACRYLICBLURBEHIND = 4,
        ACCENT_ENABLE_HOSTBACKDROP = 5,
        ACCENT_INVALID_STATE = 6,
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct AccentPolicy
    {
        public AccentState AccentState;
        public uint AccentFlags;
        public uint GradientColor;
        public uint AnimationId;
    }

    private enum WindowCompositionAttribute
    {
        WCA_ACCENT_POLICY = 19,
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WindowCompositionAttributeData
    {
        public WindowCompositionAttribute Attribute;
        public IntPtr Data;
        public int SizeOfData;
    }

    [DllImport("user32.dll")]
    private static extern int SetWindowCompositionAttribute(
        IntPtr hwnd, ref WindowCompositionAttributeData data);

    // ── Public API ──

    public static void EnableAcrylic(Window window, uint tintColor = 0xE0F6F0EB)
    {
        var hwnd = new WindowInteropHelper(window).EnsureHandle();
        var osBuild = Environment.OSVersion.Version.Build;

        if (osBuild >= 22000) // Windows 11
        {
            // Acrylic backdrop
            int backdrop = DWMSBT_TABBEDWINDOW;
            DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE,
                ref backdrop, sizeof(int));

            // Rounded corners
            int cornerPref = DWMWCP_ROUND;
            DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE,
                ref cornerPref, sizeof(int));
        }
        else // Windows 10 — fallback to SetWindowCompositionAttribute
        {
            var accent = new AccentPolicy
            {
                AccentState = AccentState.ACCENT_ENABLE_ACRYLICBLURBEHIND,
                GradientColor = tintColor,
            };

            var data = new WindowCompositionAttributeData
            {
                Attribute = WindowCompositionAttribute.WCA_ACCENT_POLICY,
                Data = Marshal.AllocHGlobal(Marshal.SizeOf(accent)),
                SizeOfData = Marshal.SizeOf(accent),
            };

            try
            {
                Marshal.StructureToPtr(accent, data.Data, false);
                SetWindowCompositionAttribute(hwnd, ref data);
            }
            finally
            {
                Marshal.FreeHGlobal(data.Data);
            }
        }
    }

    public static void SetDarkMode(Window window, bool enable)
    {
        var hwnd = new WindowInteropHelper(window).EnsureHandle();
        if (Environment.OSVersion.Version.Build < 22000) return;

        const int DWMWA_USE_IMMERSIVE_DARK_MODE = 20;
        int useDark = enable ? 1 : 0;
        DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
            ref useDark, sizeof(int));
    }
}
