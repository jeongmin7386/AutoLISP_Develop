using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.ApplicationServices;
using Application = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace C3DMove.Jog
{
    // AutoCAD can translate a drawing key between polls. Arrow movement
    // always comes from live levels. An Enter edge must be checked again
    // on the editor thread against the next complete drawing sample.
    internal sealed class ArrowFilter
    {
        readonly List<Action> detach = new List<Action>();
        readonly int thread = Environment.CurrentManagedThreadId;
        volatile bool active;
        bool closing;
        Pointer pointer;
        IntPtr returnOwner;
        bool duplicateReturn;

        internal void Attach(Document doc, Pointer view)
        {
            try
            {
                // Register fallbacks before enabling interception. An interrupted
                // LISP command might not get as far as its normal JOG_END.
                detach.Add(() => doc.LispCancelled -= Finished);
                doc.LispCancelled += Finished;
                detach.Add(() => doc.LispEnded -= Finished);
                doc.LispEnded += Finished;
                detach.Add(() => doc.CommandCancelled -= Finished);
                doc.CommandCancelled += Finished;
                detach.Add(() => doc.CommandFailed -= Finished);
                doc.CommandFailed += Finished;
                detach.Add(() => doc.CommandEnded -= Finished);
                doc.CommandEnded += Finished;
                var documents = Application.DocumentManager;
                detach.Add(() => documents.DocumentToBeDeactivated -= Finished);
                documents.DocumentToBeDeactivated += Finished;
                detach.Add(() => Application.PreTranslateMessage -= OnMessage);
                Application.PreTranslateMessage += OnMessage;
                pointer = view;
                active = true;
            }
            catch (Exception)
            {
                // Optional assistance. A host without the event still uses
                // the ordinary poll and focus checks.
                Detach();
            }
        }

        void Finished(object sender, EventArgs e) { Detach(); }

        internal bool Detach()
        {
            active = false;
            pointer = null;
            returnOwner = IntPtr.Zero;
            duplicateReturn = false;
            if (closing) return false;
            closing = true;
            try
            {
                for (int i = detach.Count - 1; i >= 0; --i)
                {
                    try { detach[i](); detach.RemoveAt(i); }
                    catch (Exception) { /* disabled, retry on JOG_END */ }
                }
                return detach.Count == 0;
            }
            finally { closing = false; }
        }

        internal void TakeEnter(ref Sample sample)
        {
            var owner = returnOwner;
            if (owner == IntPtr.Zero) return;
            bool duplicate = duplicateReturn;
            returnOwner = IntPtr.Zero;
            duplicateReturn = false;
            if (!active || duplicate || sample.Focus != owner || !pointer.OwnsDrawingKey(owner))
            {
                if (sample.PauseReason == null) sample.PauseReason = "KEY_PAUSE";
                return;
            }
            sample.KeyDown(0x0D, 0);
        }

        void OnMessage(object sender, PreTranslateMessageEventArgs e)
        {
            try
            {
                if (!active || Environment.CurrentManagedThreadId != thread || e.Handled) return;
                var msg = e.Message;
                if ((msg.message != 0x100 && msg.message != 0x101) || msg.hwnd == IntPtr.Zero ||
                    (msg.lParam.ToInt64() & 0x20000000) != 0) return; // exclude Alt context
                long key = msg.wParam.ToInt64();
                if (key != 0x25 && key != 0x27 && key != 0x0D) return;
                // A Win32-only ownership check. Never query the CAD document
                // or run a command from the pre-translation callback.
                if (!pointer.OwnsDrawingKey(msg.hwnd) || !active) return;
                e.Handled = true;
                if (key == 0x0D && msg.message == 0x100 && (msg.lParam.ToInt64() & 0x40000000) == 0)
                {
                    duplicateReturn |= returnOwner != IntPtr.Zero;
                    returnOwner = msg.hwnd;
                }
            }
            catch (Exception) { /* uncertain ownership: let AutoCAD handle it */ }
        }
    }
}
