// Exercise the production sampler with a controlled clock, cursor,
// input queue and window ownership. No Windows or AutoCAD calls.
using System;
using System.Collections.Generic;

namespace C3DMove.Jog
{
    internal sealed class Pointer
    {
        internal readonly FocusRecovery Recovery = new FocusRecovery();
        internal readonly IntPtr ViewHandle = new IntPtr(1);
        internal IntPtr Owner = new IntPtr(1);
        internal long ElapsedMs;
        internal bool CanFocus = true, ReturnFocus = true, InView = true, Active = true;
        internal int Attempts;
        internal void CheckView() { if (!Active) throw new InvalidOperationException("DRAWING_CHANGED"); }
        internal bool Inside() => InView;
        internal bool IsDrawingOwner(IntPtr owner) => owner == ViewHandle;
        internal bool OwnsDrawingKey(IntPtr hwnd) =>
            Active && CanFocus && InView && hwnd == Owner && IsDrawingOwner(hwnd);
        internal IntPtr InputOwner(string stage, int mask)
        {
            if (Owner == new IntPtr(-1)) throw new InvalidOperationException("FOCUS_LOST_FOREGROUND " + stage);
            return Owner;
        }
        internal bool Veto;
        internal string RestoreGate(IntPtr owner) =>
            CanFocus && InView && Owner == owner ? null : "CAPTURE";
        internal string RestoreDrawingFocus(IntPtr owner)
        {
            if (RestoreGate(owner) != null) throw new Exception("wrong target");
            if (Veto) return "OWNER_CHANGED";
            ++Attempts;
            if (ReturnFocus) Owner = ViewHandle;
            return null;
        }
    }

    internal static partial class Input
    {
        struct Msg
        {
            public IntPtr Window;
            public uint Id;
            public UIntPtr WParam;
            public IntPtr LParam;
        }
        static readonly HashSet<int> Keys = new HashSet<int>();
        static readonly List<Msg> messages = new List<Msg>();
        static void Post(uint id, int key = 0, int flags = 0, int window = 1)
        {
            messages.Add(new Msg { Window = new IntPtr(window), Id = id,
                WParam = new UIntPtr((uint)key), LParam = new IntPtr(flags) });
        }
        static bool Held(int vk) => Keys.Contains(vk);
        static Action onRead;
        static int reads;
        static bool Take(IntPtr window, uint first, uint last, out Msg m)
        {
            if (window != new IntPtr(1)) throw new Exception("sibling or null HWND read");
            ++reads;
            var action = onRead;
            onRead = null;
            action?.Invoke();
            // PeekMessage for drawing 1 can also return messages from its
            // child 3. A sibling (2) is never included in that HWND filter.
            for (int i = 0; i < messages.Count; ++i)
            {
                var candidate = messages[i];
                if (candidate.Id < first || candidate.Id > last ||
                    (candidate.Window != window && candidate.Window != new IntPtr(3))) continue;
                m = candidate;
                messages.RemoveAt(i);
                return true;
            }
            m = default(Msg);
            return false;
        }

        static void Assert(bool ok) { if (!ok) throw new Exception("assertion"); }
        static void Throws(Action action, string expected)
        {
            try { action(); }
            catch (InvalidOperationException e) when (e.Message.StartsWith(expected, StringComparison.Ordinal)) { return; }
            throw new Exception("missing " + expected);
        }
        static int count;
        static void Test(string name, Action<Pointer> run)
        {
            reads = 0;
            onRead = null;
            Keys.Clear();
            messages.Clear();
            run(new Pointer());
            ++count;
            Console.WriteLine("PASS " + name);
        }
        static void Main()
        {
            foreach (int vk in new[] {37, 39})
            {
                Test("single held arrow during sibling transfer " + vk, p => {
                    Keys.Add(vk);
                    p.Owner = new IntPtr(2);
                    var wait = Read(p, true);
                    Assert(reads == 0 && p.Attempts == 1 && wait.PauseReason == "FOCUS_WAIT");
                    var back = Read(p, true);
                    Assert(back.CleanArrow && back.PauseReason == "DRAWING_REFOCUS" && !back.Click);
                    Assert(back.Mask == (vk == 37 ? 1 : 2) && Read(p, true).PauseReason == null);
                });
            }
            Test("empty focus returns without taking keys", p => {
                p.Owner = IntPtr.Zero;
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT" && p.Attempts == 0 && reads == 0);
                p.Owner = p.ViewHandle;
                Assert(Read(p, true).PauseReason == "DRAWING_REFOCUS");
                Assert(Read(p, true).PauseReason == null);
            });
            Test("focus lost after queue and release never fabricates a tick", p => {
                Keys.Add(37);
                onRead = () => { p.Owner = IntPtr.Zero; Keys.Clear(); };
                var s = Read(p, false);
                Assert(s.PauseReason == "FOCUS_WAIT" && s.Mask == 0 && p.Attempts == 0);
            });
            Test("permit cannot call focus and a poll tries once", p => {
                Keys.Add(39);
                p.Owner = new IntPtr(2);
                p.ReturnFocus = false;
                Assert(Read(p, false).PauseReason == "FOCUS_WAIT" && p.Attempts == 0);
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT" && p.Attempts == 1);
                p.ElapsedMs = 399;
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT" && p.Attempts == 1 && reads == 0);
                ++p.ElapsedMs;
                Throws(() => Read(p, true), "FOCUS_LOST_CONTROL POLL_IN MASK=2 RETRY=1");
            });
            Test("empty focus timeout with no arrow", p => {
                p.Owner = IntPtr.Zero;
                Read(p, true);
                p.ElapsedMs = 401;
                Throws(() => Read(p, true), "FOCUS_LOST_EMPTY POLL_IN MASK=0 RETRY=0");
            });
            Test("R6A release and neutral POLL_IN can recover before the timeout", p => {
                Keys.Add(39);
                Assert(Read(p, true).Mask == 2);
                Keys.Clear();
                p.Owner = new IntPtr(2);
                p.ElapsedMs = 16150;
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT");
                p.ElapsedMs += 47;
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT" && p.Attempts == 0);
                ++p.ElapsedMs;
                Assert(Read(p, true).PauseReason == "FOCUS_WAIT" && p.Attempts == 1);
                var baseline = Read(p, true);
                Assert(baseline.Mask == 0 && baseline.PauseReason == "DRAWING_REFOCUS");
                Assert(Read(p, true).PauseReason == null);
            });
            Test("an intervening button or changing owner restarts neutral delay", p => {
                p.Owner = new IntPtr(2);
                Read(p, true);
                p.ElapsedMs = 50;
                Keys.Add(1);
                Read(p, true);
                Keys.Clear();
                Read(p, true);
                p.ElapsedMs = 120;
                p.Owner = new IntPtr(3);
                Read(p, true);
                Assert(p.Attempts == 0);
                p.ElapsedMs += 49;
                Read(p, true);
                Assert(p.Attempts == 1);
            });
            Test("late veto does not consume the one focus request", p => {
                p.Owner = new IntPtr(2);
                p.Veto = true;
                Keys.Add(37);
                Read(p, true);
                Assert(p.Attempts == 0);
                p.Veto = false;
                Read(p, true);
                Assert(p.Attempts == 1);
            });
            Test("neutral timeout names blocked control gate", p => {
                p.Owner = new IntPtr(2);
                p.CanFocus = false;
                Read(p, true);
                p.ElapsedMs = 250;
                Read(p, true);
                p.ElapsedMs = 402;
                Throws(() => Read(p, true), "FOCUS_LOST_CONTROL POLL_IN MASK=0 RETRY=0 GATE=CAPTURE");
                Assert(p.Attempts == 0 && reads == 0);
            });
            Test("a real but unsuccessful neutral retry is reported once", p => {
                p.Owner = new IntPtr(2);
                p.ReturnFocus = false;
                for (int i = 0; i < 8; i++) {
                    p.ElapsedMs = i * 50;
                    Read(p, true);
                }
                p.ElapsedMs = 401;
                Throws(() => Read(p, true), "FOCUS_LOST_CONTROL POLL_IN MASK=0 RETRY=1 GATE=NOT_RETURNED");
                Assert(p.Attempts == 1 && reads == 0);
            });
            Test("blocked GUI, cursor outside, mouse or opposing keys", p => {
                Keys.Add(39);
                p.Owner = new IntPtr(2);
                p.CanFocus = false;
                Read(p, true);
                p.CanFocus = true;
                p.InView = false;
                Read(p, true);
                p.InView = true;
                foreach (int key in new[] { 1, 4, 5, 6, 37 })
                {
                    Keys.Add(key);
                    Read(p, true);
                    Keys.Remove(key);
                }
                Assert(p.Attempts == 0 && reads == 0);
            });
            Test("real foreground and document changes abort", p => {
                Keys.Add(37);
                p.Owner = new IntPtr(-1);
                Throws(() => Read(p, true), "FOCUS_LOST_FOREGROUND POLL_IN");
                p.Owner = p.ViewHandle;
                onRead = () => p.Owner = new IntPtr(-1);
                Throws(() => Read(p, true), "FOCUS_LOST_FOREGROUND POLL_OUT");
                p.Active = false;
                Throws(() => Read(p, true), "DRAWING_CHANGED");
                Assert(p.Attempts == 0);
            });
            Test("Esc cancels and Alt prevents focus recovery", p => {
                p.Owner = IntPtr.Zero;
                Keys.Add(37);
                Keys.Add(18);
                Assert(Read(p, true).PauseReason == "KEY_PAUSE");
                Keys.Add(27);
                Throws(() => Read(p, true), "USER_CANCELLED");
                Assert(p.Attempts == 0 && reads == 0);
            });
            const int enter = 13, scanEnter = 0x1C << 16;
            const int extended = 1 << 24, alt = 1 << 29, repeat = 1 << 30;
            const int up = unchecked((int)0xC0000000);
            foreach (int extra in new[] { 0, extended })
            {
                Test("fresh drawing Enter down, held, repeated and released " + extra, p => {
                    var neutral = Read(p, true);
                    Assert(!neutral.EnterDown && !neutral.EnterPressed && neutral.Mask == 0);
                    Keys.Add(enter);
                    Post(0x100, enter, scanEnter | extra | 1);
                    var edge = Read(p, true);
                    Assert(edge.EnterPressed && edge.EnterDown && !edge.Click && edge.PauseReason == null);
                    var held = Read(p, false);
                    Assert(held.EnterDown && !held.EnterPressed && !held.Click);
                    Post(0x100, enter, scanEnter | extra | repeat | 2);
                    var echoed = Read(p, true);
                    Assert(!echoed.EnterPressed && echoed.EnterDown);
                    Keys.Remove(enter);
                    Post(0x101, enter, scanEnter | extra | up | 1);
                    var released = Read(p, true);
                    Assert(!released.EnterDown && !released.EnterPressed && messages.Count == 0);
                });
            }
            Test("held Enter across startup and release do not fabricate an edge", p => {
                Keys.Add(enter);
                var prior = Read(p, true);
                Assert(prior.EnterDown && !prior.EnterPressed && !prior.Click);
                Post(0x100, enter, scanEnter | repeat | 1);
                onRead = () => Keys.Remove(enter);
                var released = Read(p, true);
                Assert(!released.EnterDown && !released.EnterPressed && !released.Click);
            });
            Test("press and release between samples preserve one queued Enter edge", p => {
                Post(0x100, enter, scanEnter | 1);
                Post(0x101, enter, scanEnter | up | 1);
                var tap = Read(p, false);
                Assert(tap.EnterPressed && !tap.EnterDown && !tap.Click && messages.Count == 0);
                Assert(!Read(p, false).EnterPressed);
            });
            Test("a new physical level at queue exit is not a key message", p => {
                onRead = () => Keys.Add(enter);
                var pending = Read(p, false);
                Assert(pending.EnterDown && !pending.EnterPressed);
                Post(0x100, enter, scanEnter | 1);
                var received = Read(p, true);
                Assert(received.EnterPressed && received.EnterDown);
            });
            Test("Enter key-up, character and Alt-context messages never confirm", p => {
                Post(0x101, enter, scanEnter | up | 1);
                Post(0x102, enter, scanEnter | 1);
                Post(0x100, enter, scanEnter | alt | 1);
                var s = Read(p, false);
                Assert(!s.EnterPressed && !s.Click);
                Assert(messages.Count == 1 && messages[0].Id == 0x102);
            });
            Test("IME Enter is a key pause", p => {
                Post(0x100, 0xE5, scanEnter | 1);
                var s = Read(p, true);
                Assert(!s.EnterPressed && !s.Click && s.PauseReason == "KEY_PAUSE");
            });
            Test("two fresh Enter presses in one read are ambiguous", p => {
                Post(0x100, enter, scanEnter | 1);
                Post(0x101, enter, scanEnter | up | 1);
                Post(0x100, enter, scanEnter | 1);
                var s = Read(p, false);
                Assert(s.PauseReason == "KEY_PAUSE" && !s.Click && messages.Count == 0);
            });
            Test("sibling focus and its queued Enter never authorize drawing input", p => {
                p.Owner = new IntPtr(2);
                Post(0x100, enter, scanEnter | 1, window: 2);
                var lost = Read(p, false);
                Assert(!lost.EnterPressed && lost.PauseReason == "FOCUS_WAIT" && reads == 0);
                p.Owner = p.ViewHandle;
                var back = Read(p, true);
                Assert(!back.EnterPressed && back.PauseReason == "DRAWING_REFOCUS");
                Assert(!Read(p, true).EnterPressed && messages.Count == 1);
            });
            Test("Enter and right-button levels during a focus gap never dequeue input", p => {
                p.Owner = IntPtr.Zero;
                Keys.Add(enter);
                var held = Read(p, true);
                Assert(held.EnterDown && !held.EnterPressed && !held.Click);
                Keys.Clear();
                Keys.Add(2);
                var right = Read(p, true);
                Assert(right.PauseReason == "KEY_PAUSE" && !right.Click);
                Assert(p.Attempts == 0 && reads == 0);
            });
            Test("a child HWND message is not an exact owner Enter", p => {
                Post(0x100, enter, scanEnter | 1, window: 3);
                var s = Read(p, false);
                Assert(!s.EnterPressed && !s.Click && messages.Count == 0);
            });
            Test("drawing HWND alone cannot bypass menu and pointer checks", p => {
                p.CanFocus = false;
                Post(0x100, enter, scanEnter | 1);
                Assert(!Read(p, false).EnterPressed);
                p.CanFocus = true;
                p.InView = false;
                Post(0x100, enter, scanEnter | 1);
                Assert(!Read(p, false).EnterPressed);
            });
            Test("focus transfer during queue read cannot approve Enter", p => {
                Post(0x100, enter, scanEnter | 1);
                onRead = () => p.Owner = new IntPtr(2);
                var s = Read(p, false);
                Assert(!s.EnterPressed && s.PauseReason != null && !s.Click && p.Attempts == 0);
            });
            Test("later Esc cancels Enter in the same read", p => {
                foreach (int key in new[] { 27, 0xE5 })
                {
                    Post(0x100, enter, scanEnter | 1);
                    Post(0x100, key, (0x01 << 16) | 1);
                    Throws(() => Read(p, true), "USER_CANCELLED");
                }
                Post(0x100, enter, scanEnter | 1);
                onRead = () => Keys.Add(27);
                Throws(() => Read(p, false), "USER_CANCELLED");
            });
            Test("right click and right double-click pause instead of cancelling", p => {
                Keys.Add(2);
                var held = Read(p, true);
                Assert(held.PauseReason == "KEY_PAUSE" && !held.Click && !held.EnterPressed);
                Keys.Clear();
                foreach (uint id in new uint[] { 0x204, 0x205, 0x206 })
                {
                    Post(id);
                    var s = Read(p, false);
                    Assert(s.PauseReason == "KEY_PAUSE" && !s.Click && !s.EnterPressed);
                }
                Assert(Read(p, true).PauseReason == null);
            });
            Test("ordinary left and right arrow queues retain clean physical levels", p => {
                foreach (int vk in new[] { 37, 39 })
                {
                    Keys.Add(vk);
                    Post(0x100, vk, extended | 1);
                    var s = Read(p, true);
                    Assert(s.CleanArrow && s.Mask == (vk == 37 ? 1 : 2) && s.PauseReason == null &&
                           !s.EnterDown && !s.EnterPressed && !s.Click);
                    Keys.Remove(vk);
                    Post(0x101, vk, extended | up | 1);
                    Assert(Read(p, false).Mask == 0);
                }
            });
            Console.WriteLine("Input scenarios " + count);
        }
    }
}
