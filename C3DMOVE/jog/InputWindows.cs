using System;
using System.Runtime.InteropServices;

namespace C3DMove.Jog
{
    internal static partial class Input
    {
        [StructLayout(LayoutKind.Sequential)]
        struct Msg
        {
            public IntPtr Window;
            public uint Id;
            public UIntPtr WParam;
            public IntPtr LParam;
            public uint Time;
            public int X, Y;
            public uint Reserved;
        }

        [DllImport("user32.dll", EntryPoint = "PeekMessageW")]
        [return: MarshalAs(UnmanagedType.Bool)]
        static extern bool PeekMessage(out Msg message, IntPtr window, uint low, uint high, uint flags);
        [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
        [DllImport("user32.dll")] static extern void PostQuitMessage(int code);

        static bool Held(int key) { return GetAsyncKeyState(key) < 0; }

        static bool Take(IntPtr window, uint first, uint last, out Msg m)
        {
            if (window == IntPtr.Zero) throw new InvalidOperationException("INPUT_WINDOW");
            if (!PeekMessage(out m, window, first, last, 3)) return false;
            if (m.Id == 0x12)  // WM_QUIT is returned even for a restricted message range.
            {
                PostQuitMessage(unchecked((int)m.WParam.ToUInt64()));
                throw new InvalidOperationException("QUIT");
            }
            return true;
        }

    }
}
