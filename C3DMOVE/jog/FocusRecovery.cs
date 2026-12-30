using System;

namespace C3DMove.Jog
{
    // One restoration request per interruption. No elapsed interruption
    // time or keystroke is turned into travel. The bridge must rebase.
    internal sealed class FocusRecovery
    {
        const long TimeoutMs = 400;
        const long NeutralDelayMs = 48;
        long since = -1, neutralSince = -1;
        IntPtr neutralOwner;
        bool attempted;
        string blocked;

        internal bool Wait(long now, IntPtr owner, string stage, int mask, string gate)
        {
            if (since < 0) since = now;
            if (now < since || now - since >= TimeoutMs)
                throw new InvalidOperationException("FOCUS_LOST_" +
                    (owner == IntPtr.Zero ? "EMPTY" : "CONTROL") +
                    " " + stage + " MASK=" + mask + " RETRY=" + (attempted ? 1 : 0) +
                    " GATE=" + (attempted ? "NOT_RETURNED" : blocked ?? "NO_POLL"));
            if (attempted) return false;
            blocked = gate;
            if (gate != null || mask != 0) neutralSince = -1;
            if (gate != null) return false;
            // A key may have already been released when the input window
            // changes. Require stable, button-free neutral samples for that
            // same control before asking the document for focus.
            if (mask == 0)
            {
                if (neutralSince < 0 || neutralOwner != owner)
                {
                    neutralOwner = owner;
                    neutralSince = now;
                }
                if (now - neutralSince < NeutralDelayMs)
                {
                    blocked = "NEUTRAL_WAIT";
                    return false;
                }
            }
            return true;
        }

        internal void Requested(string gate)
        {
            // A last-moment GUI change may veto the request. Do not count a
            // retry, or exhaust its budget, until Focus() was really called.
            attempted = gate == null;
            blocked = gate;
            if (!attempted) neutralSince = -1;
        }

        internal void Recovered(ref Sample sample)
        {
            if (since < 0) return;
            since = neutralSince = -1;
            attempted = false;
            blocked = null;
            // The first full drawing sample is a barrier, never a click,
            // orbit, or travel. A mixed key still requires full release.
            if (sample.PauseReason == null) sample.PauseReason = "DRAWING_REFOCUS";
        }
    }
}
