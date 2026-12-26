// Synchronous drawing input for AutoCAD 2022 x64. No hooks, worker threads,
// DB writes, or nested application message loop. All calls are on the editor
// thread inside the bounded START/END session.
using System;
using System.Threading;

namespace C3DMove.Jog
{
    internal static partial class Input
    {
        static void Levels(ref Sample sample)
        {
            sample.Buttons(Held(27), Held(13), Held(2), Held(18), Held(4));
            sample.KeyLevels(Held(37), Held(39), Held(16), Held(17));
            sample.Down = Held(1);
        }

        static bool DrawingInput(Pointer pointer, bool poll, string stage, ref Sample sample)
        {
            Levels(ref sample);
            IntPtr owner = pointer.InputOwner(stage, sample.Mask);
            if (pointer.IsDrawingOwner(owner))
            {
                sample.ObserveFocus(owner);
                return true;
            }

            // The drawing is still foreground. Do not dequeue anything
            // for a sibling control, even if a physical arrow is held.
            sample.Inside = pointer.Inside();
            string gate = !poll ? "CHECK_ONLY" :
                !sample.Inside ? "OUTSIDE" :
                !sample.CleanPointer || Held(5) || Held(6) ? "POINTER_BUSY" :
                sample.PauseReason != null || (sample.Mask != 0 && !sample.CleanArrow) ? "KEY_BUSY" :
                pointer.RestoreGate(owner);
            if (pointer.Recovery.Wait(pointer.ElapsedMs, owner, stage, sample.Mask, gate))
            {
                pointer.Recovery.Requested(pointer.RestoreDrawingFocus(owner));
                // Re-check even on a successful call. Only a later full
                // sample may establish that drawing input really resumed.
                pointer.InputOwner("REFOCUS", sample.Mask);
            }
            sample.Focus = IntPtr.Zero;
            if (sample.PauseReason == null) sample.PauseReason = "FOCUS_WAIT";
            return false;
        }

        internal static Sample Read(Pointer pointer, bool wait)
        {
            if (wait) Thread.Sleep(12);
            pointer.CheckView();
            var result = new Sample();
            if (!DrawingInput(pointer, wait, wait ? "POLL_IN" : "CHECK_IN", ref result)) return result;
            // Consume only the drawing's current input. Never run arbitrary
            // menu/command callbacks while LISP owns an assembly transaction.
            Msg m;
            int budget = 128;
            while (budget > 0 && Take(result.Focus, 0x100, 0x101, out m))
            {
                --budget;
                if (m.Id != 0x100) continue;
                int key = (int)m.WParam.ToUInt64();
                long flags = m.LParam.ToInt64();
                if (key == 0x0D)
                {
                    // PeekMessage(hwnd) can also return a child control's input.
                    // Ignore autorepeat. Keep draining so a later Esc can veto.
                    if ((flags & 0x40000000) != 0) continue;
                    if ((flags & 0x20000000) != 0 || m.Window != result.Focus ||
                        !pointer.OwnsDrawingKey(m.Window))
                    {
                        result.PauseReason = "KEY_PAUSE";
                        continue;
                    }
                }
                result.KeyDown(key, (int)((flags >> 16) & 0xFF));
            }
            while (budget > 0 && Take(pointer.ViewHandle, 0x200, 0x20e, out m))
            {
                --budget;
                result.MouseMessage(m.Id);
            }
            result.Busy = budget == 0;
            result.Inside = pointer.Inside();
            if (!DrawingInput(pointer, wait, wait ? "POLL_OUT" : "CHECK_OUT", ref result)) return result;
            pointer.Recovery.Recovered(ref result);
            return result;
        }
    }
}
