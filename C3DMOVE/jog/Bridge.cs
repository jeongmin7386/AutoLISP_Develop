// Distinct assemblies and LISP names isolate loaded builds in AutoCAD 2022.
// The LISP core alone owns the solver, collision decision and DWG commit.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Reflection;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Runtime;
using Application = Autodesk.AutoCAD.ApplicationServices.Core.Application;
using static C3DMove.Jog.Wire;

#if JOG_R19
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R19")]
[assembly: AssemblyVersion("25.0.2022.19")]
#elif JOG_R18
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R18")]
[assembly: AssemblyVersion("24.0.2022.18")]
#elif JOG_R12
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R12")]
[assembly: AssemblyVersion("23.0.2022.12")]
#elif JOG_R11
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R11")]
[assembly: AssemblyVersion("22.0.2022.11")]
#elif JOG_R10A
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R10A")]
[assembly: AssemblyVersion("21.0.2022.10")]
#elif JOG_R10
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R10")]
[assembly: AssemblyVersion("20.0.2022.10")]
#elif JOG_R9
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R9")]
[assembly: AssemblyVersion("19.0.2022.9")]
#elif JOG_R8
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R8")]
[assembly: AssemblyVersion("18.0.2022.8")]
#else
[assembly: AssemblyTitle("C3DMOVE L27 Jog for AutoCAD 2022 - test build R7")]
[assembly: AssemblyVersion("17.0.2022.7")]
#endif
[assembly: CommandClass(typeof(C3DMove.Jog.Bridge))]

namespace C3DMove.Jog
{
    public static class Bridge
    {
#if JOG_R19
        const string Abi = "_25", Revision = "L27-R19";
        const int BoundaryParts = 16;
#elif JOG_R18
        const string Abi = "_24", Revision = "L27-R18";
        const int BoundaryParts = 16;
#elif JOG_R12
        const string Abi = "_23", Revision = "L27-R12";
        const int BoundaryParts = 16;
#elif JOG_R11
        const string Abi = "_22", Revision = "L27-R11";
        const int BoundaryParts = 16;
#elif JOG_R10A
        const string Abi = "_21", Revision = "L27-R10A";
        const int BoundaryParts = 16;
#elif JOG_R10
        const string Abi = "_20", Revision = "L27-R10";
        const int BoundaryParts = 16;
#elif JOG_R9
        const string Abi = "_19", Revision = "L27-R9";
        const int BoundaryParts = 16;
#elif JOG_R8
        const string Abi = "_18", Revision = "L27-R8";
        const int BoundaryParts = 2;
#else
        const string Abi = "_17", Revision = "L27-R7";
#endif
        sealed class Session
        {
            internal readonly Document Doc;
            internal readonly string Token = Guid.NewGuid().ToString("N");
            internal readonly Stopwatch Clock = Stopwatch.StartNew();
            internal readonly Pointer Pointer;
            internal readonly Preview Preview;
            internal readonly ArrowFilter Arrows = new ArrowFilter();
            internal List<Pose> Shown;
            internal int Sequence, Mask;
            internal bool Released, ClickPending, ClickIssued, Confirmed, Failed, CanShow;
            bool rotated, awaitingView;
            IntPtr lastFocus;
            int enterSequence = -1;
            bool enterEdge;
            IntPtr enterOwner;
            string pendingPause;
            int interruptedKey;
            bool keyRebase, keyBaseline;
            internal Session(Document doc)
            {
                Doc = doc;
                Pointer = new Pointer(doc);
                Preview = new Preview(doc);
            }

            internal Sample Read(bool wait)
            {
                Require(!Failed && !Confirmed && Shown != null, "PREVIEW_REQUIRED");
                Require(Clock.Elapsed.TotalMinutes < 15, "SESSION_TIMEOUT");
                Preview.Check();
                var sample = Input.Read(Pointer, wait);
                Arrows.TakeEnter(ref sample);
                if (sample.PauseReason == null && lastFocus != IntPtr.Zero && lastFocus != sample.Focus)
                    sample.PauseReason = "DRAWING_FOCUS_CHANGED";
                if (sample.Focus != IntPtr.Zero) lastFocus = sample.Focus;
                Preview.Check();
                SampleEnter(ref sample, wait);
                return sample;
            }

            // Freeze at the last *acknowledged* frame. A permit may observe
            // the key before Poll or before the key-down message arrives.
            // Only Poll may turn a verified press and release into a click.
            void SampleEnter(ref Sample s, bool polling)
            {
                bool waiting = enterSequence >= 0;
                if (!waiting && !s.EnterDown && !s.EnterPressed) return;
                if (!Released || keyBaseline || rotated || awaitingView || ClickIssued || ClickPending ||
                    s.PauseReason != null || pendingPause != null || !s.Inside || s.Busy ||
                    s.Click || s.Down || s.Middle || s.Navigation ||
                    !Pointer.OwnsDrawingKey(s.Focus) ||
                    (waiting && (enterOwner != s.Focus || enterSequence != Sequence ||
                                 (enterEdge && s.EnterPressed))))
                {
                    enterSequence = -1;
                    enterEdge = false;
                    if (s.PauseReason == null) s.PauseReason = "KEY_PAUSE";
                    return;
                }
                enterSequence = Sequence;
                enterOwner = s.Focus;
                enterEdge |= s.EnterPressed;
                if (!polling || s.EnterDown) return;
                enterSequence = -1;
                if (enterEdge) s.Click = true;
                else s.PauseReason = "KEY_PAUSE"; // bare level, no drawing key-down
                enterEdge = false;
            }

            // A same-drawing interruption may keep a held arrow only if it
            // was already safe to jog and the exact levels match across the
            // pause, confirmed drawing focus and next fresh baseline sample.
            // Click consent never crosses an interruption.
            void Interrupt(Sample s, string reason)
            {
                // A second focus change before the first tick starts a new
                // recovery cycle only for the exact same held direction and modifiers.
                if ((reason == "FOCUS_WAIT" || reason == "DRAWING_REFOCUS") &&
                    !ClickPending && !rotated && s.CleanArrow && (!keyBaseline || s.Mask == Mask))
                {
                    if (Released) interruptedKey = s.Mask;
                    else if (interruptedKey != s.Mask) interruptedKey = 0;
                }
                else interruptedKey = 0;
                keyRebase = reason == "DRAWING_REFOCUS" && interruptedKey != 0;
                keyBaseline = Released = ClickPending = CanShow = false;
                Pointer.StopOrbit();
            }

            internal ResultBuffer Poll()
            {
                Require(!ClickIssued, "CLICK_ALREADY_ISSUED");
                Require(!awaitingView, "ORBIT_RECEIPT_REQUIRED");
                CanShow = false;
                var s = Read(true);
                double ms = Clock.Elapsed.TotalMilliseconds;
                if (s.PauseReason != null || pendingPause != null)
                {
                    string reason = s.PauseReason ?? pendingPause;
                    // A key interruption in the preceding permit always
                    // requires release, even if focus then returns.
                    if (pendingPause == "KEY_PAUSE") reason = pendingPause;
                    pendingPause = null;
                    Interrupt(s, reason);
                    return Reply("PAUSE", Token, ms, reason);
                }
                if (enterSequence >= 0) return Reply("CONFIRM_WAIT", Token, ms);
                bool resumeKey = keyRebase && s.CleanArrow && s.Mask == interruptedKey;
                keyRebase = false;
                interruptedKey = 0;
                if (keyBaseline)
                {
                    keyBaseline = false;
                    if (!s.CleanArrow || s.Mask != Mask)
                    {
                        Released = ClickPending = false;
                        return Reply("PAUSE", Token, ms, "RELEASE_INPUT");
                    }
                }
                if (resumeKey)
                {
                    // The baseline consumes all interrupted time and cursor
                    // travel. Only the NEXT clean TICK may request motion.
                    Released = keyBaseline = true;
                    Mask = s.Mask;
                    return Reply("REBASE", Token, ms, Pointer.UcsPoint(), Mask);
                }
                if (s.Middle || s.Navigation)
                {
                    // Never run the mechanism solver during a camera gesture.
                    // A left click overlapping navigation cannot confirm a pose.
                    Released = ClickPending = false;
                    bool changed = false;
                    if (s.Middle && s.Inside && s.Mask == 4 && !s.Busy && !s.Click && !s.Down)
                        Preview.ViewChange(() => changed = Pointer.OrbitStep());
                    else Pointer.StopOrbit();
                    rotated |= changed;
                    return Reply("PAUSE", Token, ms, changed ? "ORBIT" : "NAVIGATION");
                }
                Pointer.StopOrbit();
                if (!s.Inside || s.Busy)
                {
                    Require(!s.Click && !ClickPending, "CLICK_OUTSIDE");
                    Released = false;
                    return Reply("PAUSE", Token, ms, "OUTSIDE_OR_BUSY");
                }
                if (!Released)
                {
                    if (s.Down || s.Click || s.Mask != 0) return Reply("PAUSE", Token, ms, "RELEASE_INPUT");
                    Released = true;
                    Mask = 0;
                    awaitingView = rotated;
                    return Reply("REBASE", Token, ms, Pointer.UcsPoint(), 0);
                }
                if (ClickPending || s.Click)
                {
                    Require(!(ClickPending && s.Click), "MULTIPLE_CLICKS");
                    ClickPending = false;
                    ClickIssued = true;
                    Arrows.Detach();
                    return Reply("CLICK", Token, ms);
                }
                if (s.Down)
                {
                    Released = false;
                    return Reply("PAUSE", Token, ms, "RELEASE_MOUSE");
                }
                CanShow = true;
                Mask = s.Mask;
                return Reply("TICK", Token, ms, Pointer.UcsPoint(), Mask);
            }

            internal ResultBuffer ViewReceipt(int sequence)
            {
                Require(!Failed && !Confirmed && awaitingView && Released && !ClickIssued &&
                        !CanShow && sequence == Sequence, "ORBIT_SEQUENCE");
                Pointer.CheckView();
                Require(Pointer.Focused(), "FOCUS_LOST");
                Preview.Check();
                rotated = awaitingView = false;
                return Reply("ORBIT_VIEW", Token, sequence);
            }

            // A click queued while solving belongs to the last displayed
            // sequence, never to the candidate the solver is still computing.
            internal bool Permit(int requested)
            {
                Require(!ClickIssued && requested >= 0 && requested <= 15, "CHECK_STATE");
                if (keyBaseline) return false;
                var s = Read(false);
                if (s.PauseReason != null || pendingPause != null)
                {
                    pendingPause = s.PauseReason ?? pendingPause;
                    Interrupt(s, pendingPause);
                    return false;
                }
                if (enterSequence >= 0)
                {
                    CanShow = false;
                    return false;
                }
                if (s.Middle || s.Navigation)
                {
                    // A gesture can arrive while the solver or graphics are busy.
                    // Stop the frame first. Only Poll is allowed to turn the view.
                    Released = ClickPending = CanShow = false;
                    return false;
                }
                if (s.Click)
                {
                    Require(Released && s.Inside && !s.Busy && !ClickPending, "AMBIGUOUS_CLICK");
                    ClickPending = true;
                }
                // A later check may invalidate an earlier queued click. It
                // must never survive the return to a neutral input baseline.
                if (!s.Inside || s.Busy || (s.Down && !ClickPending)) Released = ClickPending = false;
                if (CanShow && Released && !ClickPending && requested == Mask && requested == s.Mask) return true;
                CanShow = false;
                return false;
            }

            internal ResultBuffer Show(int seq, int mask, List<Pose> rows,
                                       string pathA = null, string pathB = null, double[] bounds = null)
            {
                Require(seq == Sequence + 1 && seq > 0, "FRAME_SEQUENCE");
                if (!Permit(mask)) return Reply("STOP", "INPUT_CHANGED");
                bool marker = false;
                if (bounds == null) Preview.Show(rows);
                else marker = Preview.ShowBoundary(rows, pathA, pathB, bounds);
                // If a key was released during display, revert to the previous
                // complete frame. Never acknowledge an ambiguous click.
                if (!Permit(mask))
                {
                    Require(!ClickPending, "CLICK_DURING_DISPLAY");
                    Preview.Show(Shown);
                    return Reply("STOP", "INPUT_CHANGED");
                }
                CanShow = false;
                Shown = rows;
                Sequence = seq;
                if (bounds != null)
                    return Reply("BOUNDARY_SHOWN", Token, seq, marker ? "SHOWN" : "UNAVAILABLE");
                return Reply("PREVIEW_SHOWN", Token, seq);
            }

            internal ResultBuffer Confirm(int seq)
            {
                Require(ClickIssued && Released && seq == Sequence, "UNCONFIRMED_SEQUENCE");
                var s = Read(false);
                Require(s.Inside && !s.Busy && !s.Click && !s.Navigation && !s.Middle && !awaitingView
                        && s.PauseReason == null && pendingPause == null,
                        "CLICK_CONTEXT_CHANGED");
                Confirmed = true;
                return Reply("PREVIEW_CONFIRMED", Token, Sequence);
            }
        }

        static Session current;
        static bool executing;
        // Inspection has no token, timer or live input. Keep ownership if the
        // host could not erase a transient, even after leaving the prompt.
        static Preview inspection;
        static Document inspectionOwner;

        static void Require(bool ok, string reason)
        {
            if (!ok) throw new InvalidOperationException(reason);
        }

        static Document Active()
        {
            var doc = Application.DocumentManager.MdiActiveDocument;
            Require(doc != null && ((string)Application.GetSystemVariable("ACADVER"))
                  .StartsWith("24.1", StringComparison.Ordinal), "AUTOCAD_2022_REQUIRED");
            return doc;
        }

        static ResultBuffer Run(ResultBuffer args, Func<Wire, Document, ResultBuffer> action,
                                int maxValues = Wire.MaxValues)
        {
            if (executing) return Reply("CANCEL", "REENTRANT_INPUT");
            executing = true;
            try
            {
                var wire = new Wire(args, maxValues);
                return action(wire, Active());
            }
            catch (System.Exception error)
            {
                // Includes malformed packets and failed document/token checks
                // before Owned() can enter the requested operation.
                current?.Arrows.Detach();
                string text = error is Autodesk.AutoCAD.Runtime.Exception ac
                    ? ac.ErrorStatus.ToString() : error.Message;
                return Reply("CANCEL", text.Length > 180 ? text.Substring(0, 180) : text);
            }
            finally { executing = false; }
        }

        static ResultBuffer Owned(ResultBuffer args, Func<Wire, Session, ResultBuffer> action)
        {
            return Run(args, (wire, doc) => {
                var session = current;
                Require(session != null && session.Doc == doc && session.Token == wire.Text(), "TOKEN_OR_DOCUMENT");
                try { return action(wire, session); }
                catch { session.Failed = true; throw; }
            });
        }

        [LispFunction("C3D_JOG_INFO" + Abi)]
        public static ResultBuffer Info(ResultBuffer args) => Run(args, (w, doc) => {
            w.End();
            return Reply("C3D_JOG" + Abi, "ACAD2022", Revision);
        });

        [LispFunction("C3D_JOG_BLOCKTYPES" + Abi)]
        public static ResultBuffer Types(ResultBuffer args) => Run(args, (w, doc) => w.BlockTypes(doc));

        static void CloseInspection()
        {
            inspection.Close();
            inspection = null;
            inspectionOwner = null;
        }

        static void RequireIdle(Document doc)
        {
            Require(current == null, "SESSION_ACTIVE");
            if (inspection == null) return;
            Require(inspectionOwner == doc, "INSPECT_CLEANUP_DOCUMENT");
            CloseInspection();
        }

        static void WaitForInspection(Document doc, string kind)
        {
            string note = kind == "INTERFERENCE"
                ? "노란색은 확인된 간섭의 예상 위치입니다."
                : "주황색은 안전 간격을 보장할 수 없는 구역입니다.";
            var prompt = new PromptStringOptions("\n빨간색은 검사 대상 두 부품입니다. " + note
                + "\n화면을 캡처한 후 Enter를 누르세요. Esc를 누르면 취소됩니다. ") { AllowSpaces = true };
            PromptResult answer;
            try { answer = doc.Editor.GetString(prompt); }
            catch (Autodesk.AutoCAD.Runtime.Exception ex) when (ex.ErrorStatus == ErrorStatus.UserBreak)
            {
                throw new InvalidOperationException("USER_CANCELLED", ex);
            }
            Require(answer.Status != PromptStatus.Cancel, "USER_CANCELLED");
            Require(answer.Status == PromptStatus.None ||
                    (answer.Status == PromptStatus.OK && string.IsNullOrEmpty(answer.StringResult)),
                    "INSPECT_ENTER_REQUIRED");
        }

        // One static fixture view. Lisp supplies the verified initial and safe
        // rows and a region from its rejected step. No movement is committed.
        [LispFunction("C3D_PV_INSPECT" + Abi)]
        public static ResultBuffer Inspect(ResultBuffer args) => Run(args, (w, doc) => {
            RequireIdle(doc);
            var initial = w.Rows();
            var safe = w.Rows();
            string kind = w.Text(), pathA = w.Text(), pathB = w.Text();
            Require(kind == "BOUND_HOLD" || kind == "INTERFERENCE", "ALERT_KIND");
            double[] bounds = w.AlertBounds(kind, pathA, pathB);
            w.End();
            Require(initial.Count == 1 && safe.Count == 1 &&
                    initial[0].Handle == safe[0].Handle, "INSPECT_ONE_PART");
            string root = initial[0].Handle + "/";
            Require(pathA.StartsWith(root, StringComparison.Ordinal) ||
                    pathB.StartsWith(root, StringComparison.Ordinal), "INSPECT_PART_PATH");
            Require(doc.IsActive, "ACTIVE_MODEL_REQUIRED");
            inspection = new Preview(doc);
            inspectionOwner = doc;
            try
            {
                inspection.Begin(initial);
                inspection.Show(safe);
                Require(inspection.Alert(kind, pathA, pathB, bounds), "ALERT_UNAVAILABLE");
                inspection.Check();
                WaitForInspection(doc, kind);
                inspection.Check();
            }
            finally { CloseInspection(); }
            return Reply("INSPECTED", kind);
        }, Wire.InspectValues);

        [LispFunction("C3D_JOG_START" + Abi)]
        public static ResultBuffer Start(ResultBuffer args) => Run(args, (w, doc) => {
            w.End();
            RequireIdle(doc);
            var s = new Session(doc);
            s.Pointer.CheckView();
            Require(s.Pointer.Focused() && s.Pointer.Inside(), "START_IN_DRAWING");
            var result = Reply("READY", s.Token, s.Clock.Elapsed.TotalMilliseconds, s.Pointer.UcsPoint());
            current = s;
            return result;
        });

        [LispFunction("C3D_PV_BEGIN" + Abi)]
        public static ResultBuffer Begin(ResultBuffer args) => Owned(args, (w, s) => {
            Require(!s.Failed && s.Shown == null, "ALREADY_STARTED");
            var rows = w.Rows();
            w.End();
            s.Pointer.CheckView();
            s.Preview.Begin(rows);
            s.Shown = rows;
            s.Arrows.Attach(s.Doc, s.Pointer);
            return Reply("PREVIEW_READY", s.Token, 0);
        });

        [LispFunction("C3D_JOG_POLL" + Abi)]
        public static ResultBuffer Poll(ResultBuffer args) => Owned(args, (w, s) => {
            w.End();
            return s.Poll();
        });

        [LispFunction("C3D_JOG_CHECK" + Abi)]
        public static ResultBuffer Check(ResultBuffer args) => Owned(args, (w, s) => {
            int mask = w.Integer();
            w.End();
            return s.Permit(mask) ? Reply("VALID", s.Token) : Reply("STOP", "INPUT_CHANGED");
        });

        [LispFunction("C3D_JOG_ORBIT" + Abi)]
        public static ResultBuffer ViewReceipt(ResultBuffer args) => Owned(args, (w, s) => {
            int seq = w.Integer();
            w.End();
            return s.ViewReceipt(seq);
        });

        [LispFunction("C3D_PV_SHOW" + Abi)]
        public static ResultBuffer Show(ResultBuffer args) => Owned(args, (w, s) => {
            int seq = w.Integer(), mask = w.Integer();
#if JOG_R18
            var rows = w.DisplayRows();
#else
            var rows = w.Rows();
#endif
            w.End();
            return s.Show(seq, mask, rows);
        });

        [LispFunction("C3D_PV_BOUNDARY" + Abi)]
        public static ResultBuffer Boundary(ResultBuffer args) => Owned(args, (w, s) => {
            int seq = w.Integer(), mask = w.Integer();
            var rows = w.Rows();
            string kind = w.Text(), pathA = w.Text(), pathB = w.Text();
            Require(kind == "BOUND_HOLD", "BOUNDARY_KIND");
            double[] bounds = w.AlertBounds(kind, pathA, pathB);
            w.End();
#if JOG_R8 || JOG_R9 || JOG_R10 || JOG_R10A
            // Present the complete ordered chain, including stationary members,
            // even when only the last reaches a wall. A moving root denotes
            // an INSERT, so its colliding solid needs a descendant path.
            Require(s.Shown != null && rows.Count == s.Shown.Count &&
                    rows.Count <= BoundaryParts, "BOUNDARY_PARTS");
            string rootA = pathA.Split('/')[0], rootB = pathB.Split('/')[0];
            Require(rootA != rootB, "BOUNDARY_PAIR");
            bool moving = false;
            for (int i = 0; i < rows.Count; ++i)
            {
                string handle = rows[i].Handle;
                Require(handle == s.Shown[i].Handle, "BOUNDARY_ORDER");
                Require(pathA != handle && pathB != handle, "BOUNDARY_PAIR");
                moving |= handle == rootA || handle == rootB;
            }
            Require(moving, "BOUNDARY_PAIR");
#else
            Require(s.Shown != null && s.Shown.Count == 1 && rows.Count == 1 &&
                    rows[0].Handle == s.Shown[0].Handle, "BOUNDARY_ONE_PART");
            // Exactly one solid belongs to the moving INSERT. The other
            // belongs to a different root outside this single-part session.
            string moving = rows[0].Handle;
            bool aMoves = pathA.StartsWith(moving + "/", StringComparison.Ordinal);
            bool bMoves = pathB.StartsWith(moving + "/", StringComparison.Ordinal);
            Require(aMoves != bMoves && pathA != moving && pathB != moving, "BOUNDARY_PAIR");
#endif
            return s.Show(seq, mask, rows, pathA, pathB, bounds);
        });

        [LispFunction("C3D_PV_ALERT" + Abi)]
        public static ResultBuffer Alert(ResultBuffer args) => Owned(args, (w, s) => {
            int seq = w.Integer(), mask = w.Integer();
            string kind = w.Text(), pathA = w.Text(), pathB = w.Text();
            double[] bounds = w.AlertBounds(kind, pathA, pathB);
            w.End();
            Require(seq == s.Sequence, "ALERT_SEQUENCE");
            if (!s.Permit(mask)) return Reply("STOP", "INPUT_CHANGED");
            // An alert annotates the last safe frame. It never displays a
            // candidate pose, consumes a click, or advances the sequence.
            bool shown = s.Preview.Alert(kind, pathA, pathB, bounds);
            return Reply(shown ? "ALERT_SHOWN" : "ALERT_UNAVAILABLE", s.Token, seq);
        });

        [LispFunction("C3D_PV_CONFIRM" + Abi)]
        public static ResultBuffer Confirm(ResultBuffer args) => Owned(args, (w, s) => {
            int seq = w.Integer();
            w.End();
            return s.Confirm(seq);
        });

        [LispFunction("C3D_JOG_PRESENT" + Abi)]
        public static ResultBuffer Present(ResultBuffer args) => Owned(args, (w, s) => {
            w.End();
            Require(!s.ClickIssued && !s.Confirmed && !s.Failed && s.Shown != null, "PRESENT_STATE");
            s.Pointer.CheckView();
            Require(s.Pointer.Focused(), "FOCUS_LOST");
            s.Preview.Check();
            s.Doc.Editor.UpdateScreen();
            s.Preview.Check();
            return Reply("PRESENTED", s.Token);
        });

        [LispFunction("C3D_JOG_END" + Abi)]
        public static ResultBuffer End(ResultBuffer args) => Owned(args, (w, s) => {
            w.End();
            // Never report CLOSED if the source changed since confirmation.
            // Invalidate that receipt, detach everything, and allow cleanup retry.
            bool verify = s.Confirmed && !s.Failed;
            bool detached = s.Arrows.Detach();
            try
            {
                if (verify)
                {
                    s.Pointer.CheckView();
                    Require(s.Pointer.Focused(), "FOCUS_LOST");
                    s.Preview.Check();
                }
            }
            finally { s.Preview.Close(); }
            Require(detached, "ARROW_CLEANUP_PENDING");
            var result = Reply("CLOSED", s.Token);
            current = null;
            return result;
        });
    }
}
