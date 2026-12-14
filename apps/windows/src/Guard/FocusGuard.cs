using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace NextAI.GamingAgent.Windows.Guard
{
    /// <summary>
    /// FocusGuard - Ensures inputs are only dispatched to the authorized game window
    /// Bảo vệ tiêu điểm cửa sổ: Chỉ cho phép thao tác chuột/phím khi đúng cửa sổ game mục tiêu
    /// 
    /// Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 9
    /// </summary>
    public class FocusGuard
    {
        [DllImport("user32.dll")]
        private static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll", SetLastError = true)]
        private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);

        public string TargetProcessName { get; set; }
        public IntPtr ExpectedHwnd { get; set; }

        public FocusGuard(string targetProcessName, IntPtr expectedHwnd = default)
        {
            TargetProcessName = targetProcessName;
            ExpectedHwnd = expectedHwnd;
        }

        public bool IsTargetInForeground()
        {
            IntPtr currentHwnd = GetForegroundWindow();
            if (currentHwnd == IntPtr.Zero) return false;

            if (ExpectedHwnd != IntPtr.Zero && currentHwnd == ExpectedHwnd)
            {
                return true;
            }

            GetWindowThreadProcessId(currentHwnd, out uint pid);
            try
            {
                Process proc = Process.GetProcessById((int)pid);
                return string.Equals(proc.ProcessName, TargetProcessName, StringComparison.OrdinalIgnoreCase);
            }
            catch
            {
                return false;
            }
        }
    }
}
