// Offline execution of the real ABI reader and bridge. No AutoCAD, Win32 or
// transient graphics: those interfaces are test doubles from Host.cs only.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Runtime;
using C3DMove.Jog;
using Pointer = C3DMove.Jog.Pointer;

static partial class Tests
{
    static string token;
    static int cases;
    static void Assert(bool b, string msg = "assertion") { if (!b) throw new InvalidOperationException(msg); }
    static void AssertDetached()
    {
        Assert(Application.Listeners == 0 && !Application.DocumentManager.Watching &&
               !Application.DocumentManager.MdiActiveDocument.Watching, "leaked live input handlers");
    }
    static void Test(string name, Action test)
    {
        Host.Reset(); test(); AssertDetached(); ++cases;
#if JOG_R18
        Assert(Preview.Live.Count == 0, "leaked spring graphics");
#endif
        Console.WriteLine("PASS " + name);
    }

    static ResultBuffer Args(params object[] xs)
    {
        var r = new List<TypedValue>();
        foreach (var x in xs)
        {
            if (x is object[] sub)
            {
                r.Add(new TypedValue((int)LispDataType.ListBegin));
                r.AddRange(Args(sub).AsArray());
                r.Add(new TypedValue((int)LispDataType.ListEnd));
            }
            else
            {
                var code = x is string ? LispDataType.Text : x is ObjectId ? LispDataType.ObjectId :
                           x is double ? LispDataType.Double : x is short ? LispDataType.Int16 : LispDataType.Int32;
                r.Add(new TypedValue((int)code, x));
            }
        }
        return new ResultBuffer(r.ToArray());
    }

    static object[] Row(string handle = "A", double x = 0) =>
        new object[] { handle, x, 0.0, 0.0, 1, (short)0, 0, 0, 1, 0, 0, 0, 1 };
    static object[] Rows(double x = 0) => new object[] { Row("A", x) };
#if JOG_R12 || JOG_R18
    static object[] BranchRows(double drive, double travel)
    {
        var upper = Row("3B",16);
        var lower = Row("42",16);
        upper[2] = 6 + travel;
        lower[2] = -9 - travel;
        return new object[] { Row("34",drive), upper, lower };
    }

    static void CheckBranch(double drive, double travel)
    {
        Assert(Preview.Last.Select(p => p.Handle).SequenceEqual(new[] { "34", "3B", "42" }));
        Assert(Preview.Last.Select(p => p.Matrix.ToArray()[3]).SequenceEqual(new[] { drive, 16, 16 }));
        Assert(Preview.Last.Select(p => p.Matrix.ToArray()[7]).SequenceEqual(new[] { 0, 6+travel, -9-travel }));
    }

    static void BranchBoundary(bool interrupt)
    {
        token = (string)Expect(Bridge.Start(null), "READY")[1];
        Expect(Bridge.Begin(Args(token, BranchRows(0,0))), "PREVIEW_READY", token, 0);
        Poll("REBASE"); Poll("TICK");
        Expect(Bridge.Show(Args(token, 1, 0, BranchRows(14,2))), "PREVIEW_SHOWN", token, 1);
        CheckBranch(14,2);
        Poll("TICK");
        if (interrupt)
        {
            Input.Queue.Enqueue(Input.Idle);
            Input.Queue.Enqueue(Enter());
        }
        var result = Bridge.Boundary(Args(token, 2, 0, BranchRows(16,3),
            "BOUND_HOLD", "3B/3A", "45", 16,22,0,30,22,10));
        if (interrupt)
        {
            Expect(result, "STOP", "INPUT_CHANGED");
            CheckBranch(14,2);
            Assert(Preview.AlertKind == null);
            ConfirmEnter(1);
        }
        else
        {
            Expect(result, "BOUNDARY_SHOWN", token, 2, "SHOWN");
            CheckBranch(16,3);
            Assert(Preview.AlertKind == "BOUND_HOLD" && Preview.PathA == "3B/3A" && Preview.PathB == "45");
            Assert(Preview.Bounds.SequenceEqual(new double[] { 16,22,0,30,22,10 }));
            Assert(Preview.ShowCount == 2 && Preview.AlertCount == 1);
            Click(2);
        }
        End();
        Assert(Preview.AlertKind == null);
    }
#endif
#if JOG_R11 || JOG_R12 || JOG_R18
    // C3DEX10_RELAY has two horizontal wedges and a vertical lift.
    static object[] RelayRows(double x, double y, double tail)
    {
        var lift = Row("3B", 26);
        lift[2] = y;
        var wedge = Row("42", tail);
        wedge[2] = 24.0;
        return new object[] { Row("34", x), lift, wedge };
    }

    static void CheckRelay(double x, double y, double tail)
    {
        Assert(Preview.Last.Select(p => p.Handle).SequenceEqual(new[] { "34", "3B", "42" }));
        Assert(Preview.Last.Select(p => p.Matrix.ToArray()[3]).SequenceEqual(new[] { x, 26, tail }));
        Assert(Preview.Last.Select(p => p.Matrix.ToArray()[7]).SequenceEqual(new[] { 0, y, 24 }));
    }
#endif
    static object[] Expect(ResultBuffer r, params object[] expected)
    {
        var v = r.AsArray();
        Assert(v[0].TypeCode == (int)LispDataType.ListBegin &&
               v[v.Length - 1].TypeCode == (int)LispDataType.ListEnd);
        var items = v.Skip(1).Take(v.Length - 2).Select(item => item.Value).ToArray();
        if (!items.Take(expected.Length).SequenceEqual(expected))
            throw new InvalidOperationException("Wanted " + string.Join(" ", expected) +
                                                ", got " + string.Join(" ", items));
        return items;
    }

    static object[] Poll(string name) => Expect(Bridge.Poll(Args(token)), name, token);
    static Sample HeldArrow(int mask, string pause = null) =>
        new Sample { Inside = true, Mask = mask, PauseReason = pause };
    static void FocusPause(int mask, string reason)
    {
        Input.Current = HeldArrow(mask, reason);
        Assert((string)Poll("PAUSE")[3] == reason);
    }
    static void RequireNeutralRebase(int mask)
    {
        Input.Current = HeldArrow(mask);
        Poll("PAUSE");
        Input.Current = Input.Idle;
        Assert((int)Poll("REBASE")[4] == 0);
        Assert((int)Poll("TICK")[4] == 0);
    }
    static void End() => Expect(Bridge.End(Args(token)), "CLOSED", token);
    static void Start()
    {
        var fields = Expect(Bridge.Start(null), "READY");
        Assert(fields.Length == 4 && fields[2] is double);
        token = (string)fields[1];
        Expect(Bridge.Begin(Args(token, Rows())), "PREVIEW_READY", token, 0);
    }
    static void Ready()
    {
        Start();
        Assert(Poll("REBASE").Length == 5);
        Assert(Poll("TICK").Length == 5);
        Expect(Bridge.Check(Args(token, (short)0)), "VALID", token);
    }
    static void Click(int seq)
    {
        Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
        Assert(Poll("CLICK").Length == 3);
        Expect(Bridge.Confirm(Args(token, seq)), "PREVIEW_CONFIRMED", token, seq);
    }

    static Sample Enter(bool held = false, int scan = 0)
    {
        var sample = Input.Idle;
        sample.KeyDown(0x0D, scan);
        sample.Buttons(false, held, false, false, false);
        Assert(sample.EnterPressed && sample.EnterDown == held && !sample.Click && sample.PauseReason == null);
        return sample;
    }
    static void WaitForEnterRelease()
    {
        var wait = Poll("CONFIRM_WAIT");
        Assert(wait.Length == 3 && wait[2] is double ms && ms >= 0);
    }
    static void ConfirmEnter(int seq)
    {
        Assert(Poll("CLICK").Length == 3);
        Expect(Bridge.Confirm(Args(token, seq)), "PREVIEW_CONFIRMED", token, seq);
    }

    static ResultBuffer Alert(int seq = 0, int mask = 0, string kind = "BOUND_HOLD") =>
        Bridge.Alert(Args(token, seq, mask, kind, "36/35", "38", -3.5, (short)0, 5, 1, 0, 7.0));

    static ResultBuffer Boundary(int seq = 1, int mask = 0, object[] rows = null, string kind = "BOUND_HOLD",
                                  string a = "A/35", string b = "38") =>
        Bridge.Boundary(Args(token, seq, mask, rows ?? Rows(7.9), kind, a, b, 17.9, 0, 0, 20, 10, 10));

#if JOG_R8 || JOG_R9 || JOG_R10 || JOG_R10A
    static object[] TwoRows(double x = 0, double y = 20) => new object[] { Row("A", x), Row("B", y) };
    static void ReadyPair()
    {
        token = (string)Expect(Bridge.Start(null), "READY")[1];
        Expect(Bridge.Begin(Args(token, TwoRows())), "PREVIEW_READY", token, 0);
        Poll("REBASE"); Poll("TICK");
    }
#endif

#if JOG_R9 || JOG_R10 || JOG_R10A
    static string HandleAt(int index) => (0x100 + index).ToString("X");
    static object[] Chain(int count, double x = 0) => Enumerable.Range(0, count)
        .Select(i => (object)Row(HandleAt(i), 12 * i + x)).ToArray();

    static void ReadyChain(int count)
    {
        token = (string)Expect(Bridge.Start(null), "READY")[1];
        Expect(Bridge.Begin(Args(token, Chain(count))), "PREVIEW_READY", token, 0);
        Poll("REBASE"); Poll("TICK");
    }

    static void CheckChain(int count, double x)
    {
        Assert(Preview.Last.Count == count);
        for (int i = 0; i < count; i++)
            Assert(Preview.Last[i].Handle == HandleAt(i) && Preview.Last[i].Matrix.ToArray()[3] == 12 * i + x);
    }
#endif

    static object[] Inspection(string kind = "BOUND_HOLD", string a = "A/35", string b = "38") =>
        new object[] { Rows(), Rows(7.9), kind, a, b, -3.5, (short)0, 5, 1, 0, 7.0 };

    static ResultBuffer Inspect() => Bridge.Inspect(Args(Inspection()));

    static void Main()
    {
#if JOG_R19
        const string abi = "_25", revision = "R19";
        var version = new Version(25, 0, 2022, 19);
#elif JOG_R18
        const string abi = "_24", revision = "R18";
        var version = new Version(24, 0, 2022, 18);
#elif JOG_R12
        const string abi = "_23", revision = "R12";
        var version = new Version(23, 0, 2022, 12);
#elif JOG_R11
        const string abi = "_22", revision = "R11";
        var version = new Version(22, 0, 2022, 11);
#elif JOG_R10A
        const string abi = "_21", revision = "R10A";
        var version = new Version(21, 0, 2022, 10);
#elif JOG_R10
        const string abi = "_20", revision = "R10";
        var version = new Version(20, 0, 2022, 10);
#elif JOG_R9
        const string abi = "_19", revision = "R9";
        var version = new Version(19, 0, 2022, 9);
#elif JOG_R8
        const string abi = "_18", revision = "R8";
        var version = new Version(18, 0, 2022, 8);
#else
        const string abi = "_17", revision = "R7";
        var version = new Version(17, 0, 2022, 7);
#endif
        Test(revision + " registers exactly fourteen isolated LISP functions", () => {
            var expected = new Dictionary<string, string> {
                [nameof(Bridge.Info)] = "C3D_JOG_INFO" + abi,
                [nameof(Bridge.Types)] = "C3D_JOG_BLOCKTYPES" + abi,
                [nameof(Bridge.Start)] = "C3D_JOG_START" + abi,
                [nameof(Bridge.Begin)] = "C3D_PV_BEGIN" + abi,
                [nameof(Bridge.Poll)] = "C3D_JOG_POLL" + abi,
                [nameof(Bridge.Check)] = "C3D_JOG_CHECK" + abi,
                [nameof(Bridge.ViewReceipt)] = "C3D_JOG_ORBIT" + abi,
                [nameof(Bridge.Show)] = "C3D_PV_SHOW" + abi,
                [nameof(Bridge.Boundary)] = "C3D_PV_BOUNDARY" + abi,
                [nameof(Bridge.Alert)] = "C3D_PV_ALERT" + abi,
                [nameof(Bridge.Inspect)] = "C3D_PV_INSPECT" + abi,
                [nameof(Bridge.Confirm)] = "C3D_PV_CONFIRM" + abi,
                [nameof(Bridge.Present)] = "C3D_JOG_PRESENT" + abi,
                [nameof(Bridge.End)] = "C3D_JOG_END" + abi
            };
            var assembly = typeof(Bridge).Assembly;
            Assert(assembly.GetName().Version == version);
            Assert(assembly.GetCustomAttribute<AssemblyTitleAttribute>().Title
                           .EndsWith("test build " + revision, StringComparison.Ordinal));
            foreach (var method in typeof(Bridge).GetMethods(BindingFlags.Public | BindingFlags.Static))
                foreach (var entry in method.GetCustomAttributes<LispFunctionAttribute>())
                {
                    Assert(expected.TryGetValue(method.Name, out string name) && name == entry.Name,
                           "Unexpected LISP registration " + entry.Name);
                    expected.Remove(method.Name);
                }
            Assert(expected.Count == 0, "Missing " + string.Join(", ", expected.Values));
        });
#if JOG_R18
        SpringTests();
#endif
        Test("host and protocol", () => {
            Assert(Expect(Bridge.Info(null), "C3D_JOG" + abi, "ACAD2022", "L27-" + revision).Length == 3);
            Application.Version = "26.0";
            Expect(Bridge.Info(null), "CANCEL");
        });
        Test("arrow interception is local to active input and never moves or clicks", () => {
            Assert(!Application.Send(0x100, 37));
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            AssertDetached();
            Expect(Bridge.Begin(Args(token, Rows())), "PREVIEW_READY", token, 0);
            Assert(Application.Listeners == 1);
            foreach (int key in new[] { 37, 39 })
            {
                Assert(Application.Send(0x100, key));
                Assert(Application.Send(0x100, key, flags: 0x40000001));
                Assert(Application.Send(0x101, key));
            }
            Assert(Input.Reads == 0 && Preview.ShowCount == 0);
            Assert((int)Poll("REBASE")[4] == 0);
            Assert((int)Poll("TICK")[4] == 0);
            Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
            Poll("CLICK");
            AssertDetached();
            Assert(!Application.Send(0x100, 39));
            Expect(Bridge.Confirm(Args(token, 0)), "PREVIEW_CONFIRMED", token, 0);
            End();
        });
        Test("filtered keypad Enter with a held arrow confirms one safe frame", () => {
            Ready();
            Input.Current = HeldArrow(2);
            Input.Current.ObserveFocus(new IntPtr(1));
            Poll("TICK");
            Expect(Bridge.Show(Args(token, 1, 2, Rows(7.9))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Alert(1, 2), "ALERT_SHOWN", token, 1);
            Assert(Application.Send(0x100, 13, flags: 0x011C0001));
            Input.Current.EnterDown = true;
            WaitForEnterRelease();
            Assert(Application.Send(0x100, 13, flags: 0x411C0001));
            WaitForEnterRelease();
            Assert(Application.Send(0x101, 13));
            Input.Current.EnterDown = false;
            Assert(Preview.AlertKind == "BOUND_HOLD" && Preview.ShowCount == 1);
            ConfirmEnter(1);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7.9);
            Assert(!Application.Send(0x100, 13));
            End();
        });
        Test("filtered Enter must belong to the current drawing and command", () => {
            Assert(!Application.Send(0x100, 13));
            Ready();
            Input.Current.ObserveFocus(new IntPtr(1));
            Assert(!Application.Send(0x100, 13, window: 2));
            Assert(!Application.Send(0x100, 13, flags: 0x20000000));
            Assert(Application.Send(0x100, 13, flags: 0x40000000));
            Poll("TICK");
            Assert(Application.Send(0x100, 13));
            Input.Current.ObserveFocus(new IntPtr(2));
            Poll("PAUSE");
            End();
            Input.Current = Input.Idle;
            Ready();
            Assert(Application.Send(0x100, 13));
            End();
            Ready();
            Poll("TICK");
            End();
        });
        Test("simultaneous filtered and queued Enter require a fresh press", () => {
            Ready();
            Input.Current.ObserveFocus(new IntPtr(1));
            var press = Enter();
            press.ObserveFocus(new IntPtr(1));
            Assert(Application.Send(0x100, 13));
            Input.Queue.Enqueue(press);
            Poll("PAUSE"); Poll("REBASE"); Poll("TICK");
            Assert(Application.Send(0x100, 13));
            ConfirmEnter(0);
            End();
        });
        Test("a changed source blocks Enter even on a displayed warning", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(7))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Alert(1), "ALERT_SHOWN", token, 1);
            Input.Queue.Enqueue(Enter());
            Poll("CLICK");
            Preview.Dirty = true;
            Expect(Bridge.Confirm(Args(token, 1)), "CANCEL", "PV_SOURCE_CHANGED");
            End();
        });
        Test("ambiguous ownership and unrelated messages pass through", () => {
            Ready();
            foreach (int id in new[] { 0x102, 0x104, 0x105, 0x201, 0x290, 0x291 })
                Assert(!Application.Send(id, 37));
            foreach (int key in new[] { 16, 17, 18, 27, 38, 40, 65, 0xE5 })
                Assert(!Application.Send(0x100, key));
            Assert(!Application.Send(0x100, 37, flags: 0x20000000));
            Assert(!Application.Send(0x100, 37, window: 0));
            Assert(!Application.Send(0x100, 37, window: 2));
            Assert(Application.Send(0x100, 65, handled: true));
            Pointer.Focus = false;
            Assert(!Application.Send(0x100, 39));
            Pointer.Focus = true; Pointer.InView = false;
            Assert(!Application.Send(0x100, 39));
            Pointer.InView = true; Pointer.OwnershipFailure = true;
            Assert(!Application.Send(0x100, 39));
            Pointer.OwnershipFailure = false;
            bool otherThread = true;
            var worker = new System.Threading.Thread(() => otherThread = Application.Send(0x100, 37));
            worker.Start(); worker.Join();
            Assert(!otherThread);
            End();
        });
        Test("partial filter attachment fails open", () => {
            Application.AttachFailure = true;
            Ready();
            AssertDetached();
            Assert(!Application.Send(0x100, 37));
            Click(0); End();
        });
        Test("teardown failure disables interception and retries on END", () => {
            Ready();
            Application.DetachFailure = true;
            Expect(Bridge.End(Args(token)), "CANCEL", "ARROW_CLEANUP_PENDING");
            Assert(Application.Listeners == 1 && !Application.Send(0x100, 39));
            Assert(Preview.CloseCount == 1);
            Application.DetachFailure = false;
            End();
        });
        Test("unexpected host completion removes all live listeners before END", () => {
            foreach (string reason in new[] { "LispEnded", "LispCancelled", "CommandEnded",
                                             "CommandCancelled", "CommandFailed", "Deactivated" })
            {
                Ready();
                Assert(Application.Listeners == 1);
                if (reason == "Deactivated") Application.DocumentManager.Deactivate();
                else Application.DocumentManager.MdiActiveDocument.Finish(reason);
                AssertDetached();
                Assert(!Application.Send(0x100, 37));
                End();
            }
        });
        Test("malformed input, ownership failure and cancellation detach immediately", () => {
            Ready();
            Expect(Bridge.Poll(Args(token, "extra")), "CANCEL");
            AssertDetached(); End();
            Ready();
            Expect(Bridge.End(Args("forged")), "CANCEL", "TOKEN_OR_DOCUMENT");
            AssertDetached(); End();
            Ready();
            Input.Cancel = true;
            Expect(Bridge.Poll(Args(token)), "CANCEL", "USER_CANCELLED");
            AssertDetached(); End();
        });
        Test("inspection displays both warning kinds for Enter without live input", () => {
            var editor = Application.DocumentManager.MdiActiveDocument.Editor;
            Pointer.Focus = Pointer.InView = false;
            Input.Cancel = true;
            Input.Queue.Enqueue(new Sample { Click = true });
            foreach (string kind in new[] { "BOUND_HOLD", "INTERFERENCE" })
            {
                bool hit = kind == "INTERFERENCE";
                var packet = hit ? Inspection(kind, "38", "A/35") : Inspection();
                editor.OnPrompt = prompt => {
                    AssertDetached();
                    Assert(prompt.AllowSpaces && prompt.Message.Contains("빨간색") &&
                           prompt.Message.Contains(hit ? "노란색" : "주황색") &&
                           prompt.Message.Contains("Enter") && prompt.Message.Contains("Esc"));
                    Assert(Preview.Initial.Single().Matrix.ToArray()[3] == 0 &&
                           Preview.Last.Single().Matrix.ToArray()[3] == 7.9 &&
                           Preview.AlertKind == kind && Preview.PathA == (string)packet[3] &&
                           Preview.PathB == (string)packet[4] &&
                           Preview.Bounds.SequenceEqual(new double[] { -3.5, 0, 5, 1, 0, 7 }));
                    return hit ? new PromptResult(PromptStatus.OK, "") : new PromptResult(PromptStatus.None);
                };
                Assert(Expect(Bridge.Inspect(Args(packet)), "INSPECTED", kind).Length == 2);
                Assert(Preview.AlertKind == null);
            }
            Assert(editor.Prompts == 2 && Preview.CloseCount == 2 && Preview.ShowCount == 2);
            Assert(Pointer.Constructions == 0 && Input.Reads == 0 && Input.Queue.Count == 1);
            Expect(Bridge.Start(null), "CANCEL", "START_IN_DRAWING");
        });
        Test("inspection never overlaps a live session or reenters while prompting", () => {
            Ready();
            Expect(Inspect(), "CANCEL", "SESSION_ACTIVE");
            Assert(Preview.CloseCount == 0 && Preview.AlertCount == 0);
            Click(0); End();
            Application.DocumentManager.MdiActiveDocument.Editor.OnPrompt = prompt => {
                Expect(Bridge.Start(null), "CANCEL", "REENTRANT_INPUT");
                Expect(Inspect(), "CANCEL", "REENTRANT_INPUT");
                return new PromptResult(PromptStatus.None);
            };
            Expect(Inspect(), "INSPECTED", "BOUND_HOLD");
            Assert(Preview.CloseCount == 2 && Preview.AlertKind == null);
            Start(); End();
        });
        Test("inspection Esc and prompt exceptions always close", () => {
            var editor = Application.DocumentManager.MdiActiveDocument.Editor;
            editor.OnPrompt = prompt => new PromptResult(PromptStatus.Cancel);
            Expect(Inspect(), "CANCEL", "USER_CANCELLED");
            editor.OnPrompt = prompt => throw new Autodesk.AutoCAD.Runtime.Exception(ErrorStatus.UserBreak);
            Expect(Inspect(), "CANCEL", "USER_CANCELLED");
            editor.OnPrompt = prompt => throw new Autodesk.AutoCAD.Runtime.Exception(ErrorStatus.InvalidInput);
            Expect(Inspect(), "CANCEL", "InvalidInput");
            editor.OnPrompt = prompt => new PromptResult(PromptStatus.OK, "x");
            Expect(Inspect(), "CANCEL", "INSPECT_ENTER_REQUIRED");
            editor.OnPrompt = prompt => new PromptResult(PromptStatus.Error);
            Expect(Inspect(), "CANCEL", "INSPECT_ENTER_REQUIRED");
            Assert(Preview.CloseCount == 5 && Preview.AlertKind == null && editor.Prompts == 5);
        });
        Test("inspection requires exactly one matching part and valid evidence", () => {
            var packet = Inspection();
            var invalid = new List<object[]> {
                Inspection("CLEAR", "-", "-"), Inspection("UNKNOWN"),
                Inspection("INTERFERENCE", "AA/35", "38"), Inspection("INTERFERENCE", "A/35", "A/35"),
                Inspection("INTERFERENCE", "A//35", "38"), packet.Skip(1).ToArray(),
                packet.Take(10).ToArray(), packet.Concat(new object[] { 0 }).ToArray()
            };
            foreach (var change in new Dictionary<int, object> {
                [0] = new object[] { Row(), Row("B") }, [1] = new object[] { Row("B") },
                [5] = double.NaN, [6] = 100, [7] = double.PositiveInfinity })
            {
                var modified = Inspection();
                modified[change.Key] = change.Value;
                invalid.Add(modified);
            }
            foreach (var p in invalid) Expect(Bridge.Inspect(Args(p)), "CANCEL");
            var doc = Application.DocumentManager.MdiActiveDocument;
            doc.IsActive = false;
            Expect(Inspect(), "CANCEL", "ACTIVE_MODEL_REQUIRED");
            Assert(Preview.Initial == null && Preview.CloseCount == 0 && doc.Editor.Prompts == 0);
        });
        Test("inspection budget does not shrink the 256-part live limit", () => {
            Assert(Args(Inspection()).AsArray().Length == 43);
            var rows = Enumerable.Range(1, 256).Select(i => (object)Row(i.ToString("X"))).ToArray();
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, rows)), "PREVIEW_SHOWN", token, 1);
            Assert(Preview.Last.Count == 256);
            End();
        });
        Test("inspection alert failure leaves no prompt and no owned graphics", () => {
            Preview.AlertUnavailable = true;
            Expect(Inspect(), "CANCEL", "ALERT_UNAVAILABLE");
            Preview.AlertUnavailable = false;
            Preview.AlertFailed = true;
            Expect(Inspect(), "CANCEL", "PV_ALERT_FAILED");
            Assert(Application.DocumentManager.MdiActiveDocument.Editor.Prompts == 0 &&
                   Preview.AlertKind == null && Preview.CloseCount == 2);
        });
        Test("inspection checks document and source again after Enter", () => {
            var doc = Application.DocumentManager.MdiActiveDocument;
            doc.Editor.OnPrompt = prompt => {
                Application.DocumentManager.MdiActiveDocument = new Autodesk.AutoCAD.ApplicationServices.Document();
                return new PromptResult(PromptStatus.None);
            };
            Expect(Inspect(), "CANCEL", "PV_DOCUMENT_CHANGED");
            Application.DocumentManager.MdiActiveDocument = doc;
            doc.Editor.OnPrompt = prompt => {
                Preview.Dirty = true;
                return new PromptResult(PromptStatus.None);
            };
            Expect(Inspect(), "CANCEL", "PV_SOURCE_CHANGED");
            Assert(Preview.CloseCount == 2 && Preview.AlertKind == null);
        });
        Test("incomplete inspection cleanup blocks replacement and retries before next inspection", () => {
            var editor = Application.DocumentManager.MdiActiveDocument.Editor;
            Preview.CloseFailed = true;
            Expect(Inspect(), "CANCEL", "PV_CLOSE_FAILED");
            Expect(Inspect(), "CANCEL", "PV_CLOSE_FAILED");
            Assert(editor.Prompts == 1 && Preview.CloseCount == 2);
            Preview.CloseFailed = false;
            Expect(Inspect(), "INSPECTED", "BOUND_HOLD");
            Assert(editor.Prompts == 2 && Preview.CloseCount == 4 && Preview.AlertKind == null);
        });
        Test("incomplete inspection cleanup retries in its owner before live start", () => {
            var doc = Application.DocumentManager.MdiActiveDocument;
            Preview.CloseFailed = true;
            Expect(Inspect(), "CANCEL", "PV_CLOSE_FAILED");
            Expect(Bridge.Start(null), "CANCEL", "PV_CLOSE_FAILED");
            Application.DocumentManager.MdiActiveDocument = new Autodesk.AutoCAD.ApplicationServices.Document();
            Expect(Bridge.Start(null), "CANCEL", "INSPECT_CLEANUP_DOCUMENT");
            Assert(Pointer.Constructions == 0 && Preview.CloseCount == 2);
            Application.DocumentManager.MdiActiveDocument = doc;
            Preview.CloseFailed = false;
            Start();
            Assert(Preview.CloseCount == 3 && Preview.AlertKind == null && Pointer.Constructions == 1);
            End();
        });
        Test("block type ownership", () => {
            var db = Application.DocumentManager.MdiActiveDocument.Database;
            foreach (var id in new[] { db.ModelId, db.BeginId })
                Expect(Bridge.Types(Args(id, new object[] {"A", "B"})),
                       "BLOCKTYPES", id, "A", "STATIC", "B", "DYNAMIC");
            Expect(Bridge.Types(Args(db.ModelId, new object[] {"C"})), "CANCEL");
        });
        Test("show then consent for exact sequence", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(7.9))), "PREVIEW_SHOWN", token, 1);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7.9);
            Click(1); End();
            Expect(Bridge.End(Args(token)), "CANCEL");
        });
        Test("boundary uses one new sequence and accepts Enter after the alert", () => {
            Ready();
            var result = Expect(Boundary(), "BOUNDARY_SHOWN", token, 1, "SHOWN");
            Assert(result.Length == 4 && Preview.ShowCount == 1 && Preview.AlertCount == 1);
            Assert(Preview.AlertKind == "BOUND_HOLD" && Preview.PathA == "A/35" && Preview.PathB == "38");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7.9);
            Input.Queue.Enqueue(Enter(true));
            WaitForEnterRelease();
            ConfirmEnter(1);
            End();
        });
        Test("boundary accepts reversed paths and retains pose when marker is unavailable", () => {
            Ready();
            Preview.AlertUnavailable = true;
            Assert(Expect(Boundary(a: "38/39", b: "A/35"), "BOUNDARY_SHOWN", token, 1, "UNAVAILABLE").Length == 4);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7.9 && Preview.AlertKind == null);
            Click(1); End();
        });
        Test("boundary requires the exact session rows and a distinct obstacle", () => {
            foreach (Func<ResultBuffer> invalid in new Func<ResultBuffer>[] {
                () => Boundary(seq: 0), () => Boundary(seq: 2), () => Boundary(mask: 16),
                () => Boundary(kind: "INTERFERENCE"), () => Boundary(kind: "CLEAR"),
                () => Boundary(rows: new object[] { Row("B") }),
                () => Boundary(rows: new object[] { Row("A"), Row("B") }),
                () => Boundary(a: "AB/35"), () => Boundary(b: "A/36"),
                () => Boundary(b: "A"), () => Boundary(b: "0"), () => Boundary(a: "A//35"),
                () => Bridge.Boundary(Args(token, 1, 0, Rows(), "BOUND_HOLD", "A/F", "F0", 1, 0, 0, 0, 1, 1)),
                () => Bridge.Boundary(Args(token, 1, 0, Rows(), "BOUND_HOLD", "A/F", "F0", 0, 0, 0, 1, 1, 1, 2))
            })
            {
                Ready();
                Expect(invalid(), "CANCEL");
                Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
                End();
            }
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            Expect(Bridge.Begin(Args(token, new object[] { Row("A"), Row("B") })), "PREVIEW_READY", token, 0);
            Poll("REBASE"); Poll("TICK");
#if JOG_R8 || JOG_R9 || JOG_R10 || JOG_R10A
            Expect(Boundary(), "CANCEL", "BOUNDARY_PARTS");
#else
            Expect(Boundary(), "CANCEL", "BOUNDARY_ONE_PART");
#endif
            Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
            End();
        });
#if JOG_R8 || JOG_R9 || JOG_R10 || JOG_R10A
#if JOG_R10 || JOG_R10A
        Test("wedge and lift advance on separate axes in one wall receipt", () => {
            var lift = Row("B", 22);
            lift[2] = 10.0;
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            Expect(Bridge.Begin(Args(token, new object[] { Row("A"), lift })), "PREVIEW_READY", token, 0);
            Poll("REBASE"); Poll("TICK");
            lift[2] = 14.9998;
            var poses = new object[] { Row("A", 19.9996), lift };
            Expect(Bridge.Boundary(Args(token, 1, 0, poses, "BOUND_HOLD", "B/F", "3E",
                         22.0, 24.9998, 0.0, 30.0, 25.0, 10.0)),
                   "BOUNDARY_SHOWN", token, 1, "SHOWN");
            var a = Preview.Last[0].Matrix.ToArray();
            var b = Preview.Last[1].Matrix.ToArray();
            Assert(a[3] == 19.9996 && a[7] == 0 && b[3] == 22 && b[7] == 14.9998);
            Assert(Preview.PathA == "B/F" && Preview.PathB == "3E");
            Click(1); End();
        });
#endif
        Test("two-part boundary with either mover against a wall and both movers together", () => {
            ReadyPair();
            Expect(Boundary(rows: TwoRows(7, 20), a: "A/F", b: "38"), "BOUNDARY_SHOWN", token, 1, "SHOWN");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7 && Preview.Last[1].Matrix.ToArray()[3] == 20);
            Poll("TICK");
            Expect(Boundary(2, rows: TwoRows(8, 21), a: "38", b: "B/C/F"),
                   "BOUNDARY_SHOWN", token, 2, "SHOWN");
            Assert(Preview.PathA == "38" && Preview.PathB == "B/C/F");
            Poll("TICK");
            Expect(Boundary(3, rows: TwoRows(9, 21), a: "B/F", b: "A/F"),
                   "BOUNDARY_SHOWN", token, 3, "SHOWN");
            Assert(Preview.ShowCount == 3 && Preview.AlertCount == 3);
            Assert(Preview.PathA == "B/F" && Preview.PathB == "A/F");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 9 && Preview.Last[1].Matrix.ToArray()[3] == 21);
            Expect(Alert(3), "STOP", "INPUT_CHANGED");
            Click(3); End();
            Assert(Preview.AlertKind == null);
        });
        Test("two-part boundary rejects unordered or stale rows, bare movers, same or unrelated roots", () => {
            foreach (Func<ResultBuffer> invalid in new Func<ResultBuffer>[] {
                () => Boundary(rows: new object[] { Row("B"), Row("A") }),
                () => Boundary(rows: new object[] { Row("A"), Row("C") }),
                () => Boundary(rows: TwoRows(), a: "B/F", b: "B/C"),
                () => Boundary(rows: TwoRows(), a: "B/F", b: "A"),
                () => Boundary(rows: TwoRows(), a: "B", b: "A/F"),
                () => Boundary(rows: TwoRows(), a: "AB/F", b: "BA/F"),
                () => Boundary(seq: 0, rows: TwoRows()),
                () => Boundary(seq: 2, rows: TwoRows())
            })
            {
                ReadyPair();
                Expect(invalid(), "CANCEL");
                Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
                End();
            }
#if !JOG_R9 && !JOG_R10 && !JOG_R10A
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            var three = new object[] { Row("A"), Row("B"), Row("C") };
            Expect(Bridge.Begin(Args(token, three)), "PREVIEW_READY", token, 0);
            Poll("REBASE"); Poll("TICK");
            Expect(Boundary(rows: three), "CANCEL", "BOUNDARY_PARTS");
            Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
            End();
#endif
        });
        Test("two-part rollback restores both previous poses and confirms only their sequence", () => {
            ReadyPair();
            Expect(Bridge.Show(Args(token, 1, 0, TwoRows(9, 21))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Input.Queue.Enqueue(Input.Idle);
            Input.Queue.Enqueue(Enter());
            Expect(Boundary(2, rows: TwoRows(10, 22), a: "B/F"), "STOP", "INPUT_CHANGED");
            Assert(Preview.AlertKind == null && Preview.Last[0].Matrix.ToArray()[3] == 9 &&
                   Preview.Last[1].Matrix.ToArray()[3] == 21);
            ConfirmEnter(1); End();
        });
        Test("two-part unavailable marker retains both accepted poses", () => {
            ReadyPair();
            Preview.AlertUnavailable = true;
            Expect(Boundary(rows: TwoRows(10, 22), a: "B/F"), "BOUNDARY_SHOWN", token, 1, "UNAVAILABLE");
            Assert(Preview.AlertKind == null && Preview.Last[0].Matrix.ToArray()[3] == 10 &&
                   Preview.Last[1].Matrix.ToArray()[3] == 22);
            Click(1); End();
        });
#endif
#if JOG_R12 || JOG_R18
        Test("branch wall receipt contains both opposing poses and the upper pair", () => BranchBoundary(false));
        Test("interrupted branch frame restores both opposing poses and driver", () => BranchBoundary(true));
#endif
#if JOG_R11 || JOG_R12 || JOG_R18
        foreach (bool interrupted in new[] { false, true })
        Test(interrupted ? "relay interrupted during display reverts all three poses" :
                           "relay wall boundary confirms all three poses in one receipt", () => {
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            Expect(Bridge.Begin(Args(token, RelayRows(0,12,24))), "PREVIEW_READY", token, 0);
            Poll("REBASE"); Poll("TICK");
            Expect(Bridge.Show(Args(token, 1, 0, RelayRows(18,16,25))), "PREVIEW_SHOWN", token, 1);
            CheckRelay(18,16,25);
            Poll("TICK");
            if (interrupted)
            {
                Input.Queue.Enqueue(Input.Idle);
                Input.Queue.Enqueue(Enter());
            }
            var result = Bridge.Boundary(Args(token, 2, 0, RelayRows(22,18,27),
                "BOUND_HOLD", "42/41", "45", 48, 26, 0, 48, 48, 10));
            if (interrupted)
            {
                Expect(result, "STOP", "INPUT_CHANGED");
                CheckRelay(18,16,25);
                Assert(Preview.AlertKind == null);
                ConfirmEnter(1);
            }
            else
            {
                Expect(result, "BOUNDARY_SHOWN", token, 2, "SHOWN");
                CheckRelay(22,18,27);
                Assert(Preview.PathA == "42/41" && Preview.PathB == "45");
                Assert(Preview.ShowCount == 2 && Preview.AlertCount == 1);
                Click(2);
            }
            End();
            Assert(Preview.AlertKind == null);
        });
#endif
#if JOG_R9 || JOG_R10 || JOG_R10A
        Test("ordered chain preview and wall boundary for every supported count", () => {
            for (int n = 1; n <= 16; ++n)
            {
                ReadyChain(n);
                Expect(Bridge.Show(Args(token, 1, 0, Chain(n, 6))), "PREVIEW_SHOWN", token, 1);
                CheckChain(n, 6);
                Poll("TICK");
                var last = HandleAt(n - 1) + "/F";
                Expect(Boundary(2, rows: Chain(n, 8), a: "F0", b: last),
                       "BOUNDARY_SHOWN", token, 2, "SHOWN");
                CheckChain(n, 8);
                Assert(Preview.PathA == "F0" && Preview.PathB == last);
                Click(2); End();
                Assert(Preview.AlertKind == null);
            }
        });
        Test("chain boundary annotates an interior pair and leaves stationary poses unchanged", () => {
            ReadyChain(16);
            var rows = Chain(16);
            for (int i = 0; i < 10; ++i) rows[i] = Row(HandleAt(i), 12 * i + 1);
            Expect(Boundary(rows: rows, a: "109/B/F", b: "10A/B/F"),
                   "BOUNDARY_SHOWN", token, 1, "SHOWN");
            Assert(Preview.Last.Count == 16 && Preview.ShowCount == 1 && Preview.AlertCount == 1);
            for (int i = 0; i < 16; ++i)
                Assert(Preview.Last[i].Matrix.ToArray()[3] == 12 * i + (i < 10 ? 1 : 0));
            Click(1); End();
        });
        Test("ordinary movement works beyond 16 but the boundary limit is strict", () => {
            ReadyChain(17);
            Expect(Bridge.Show(Args(token, 1, 0, Chain(17, 2))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Boundary(2, rows: Chain(17, 4), a: "110/F"), "CANCEL", "BOUNDARY_PARTS");
            CheckChain(17, 2);
            Assert(Preview.ShowCount == 1 && Preview.AlertCount == 0);
            End();
        });
        Test("chain rejects missing, reordered, duplicated or substituted tail and invalid pair roots", () => {
            var swapped = Chain(16);
            swapped[14] = Row("10F"); swapped[15] = Row("10E");
            var duplicate = Chain(16); duplicate[15] = Row("10E");
            var foreign = Chain(16); foreign[15] = Row("BAC");
            foreach (Func<ResultBuffer> invalid in new Func<ResultBuffer>[] {
                () => Boundary(rows: Chain(15), a: "100/F"),
                () => Boundary(rows: swapped, a: "100/F"),
                () => Boundary(rows: duplicate, a: "100/F"),
                () => Boundary(rows: foreign, a: "100/F"),
                () => Boundary(rows: Chain(16), a: "10F/F", b: "10F/B"),
                () => Boundary(rows: Chain(16), a: "10F", b: "100/F"),
                () => Boundary(rows: Chain(16), a: "10FF/F", b: "110/F")
            })
            {
                ReadyChain(16);
                Expect(invalid(), "CANCEL");
                Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
                End();
            }
        });
        Test("chain post-display interruption restores all previous poses and confirmation sequence", () => {
            ReadyChain(16);
            Expect(Bridge.Show(Args(token, 1, 0, Chain(16, 4))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Input.Queue.Enqueue(Input.Idle);
            Input.Queue.Enqueue(Enter());
            Expect(Boundary(2, rows: Chain(16, 7), a: "10F/F"), "STOP", "INPUT_CHANGED");
            CheckChain(16, 4);
            Assert(Preview.AlertKind == null);
            ConfirmEnter(1); End();
        });
#endif
        Test("boundary stops before drawing on a pending click", () => {
            Ready();
            Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
            Expect(Boundary(), "STOP", "INPUT_CHANGED");
            Assert(Preview.ShowCount == 0 && Preview.AlertCount == 0);
            Poll("CLICK");
            Expect(Bridge.Confirm(Args(token, 0)), "PREVIEW_CONFIRMED", token, 0);
            End();
        });
        Test("boundary rolls back after a released arrow and allows a fresh retry", () => {
            Ready();
            Input.Current = HeldArrow(2);
            Poll("TICK");
            Input.Queue.Enqueue(Input.Current);
            Input.Current = Input.Idle;
            Expect(Boundary(mask: 2), "STOP", "INPUT_CHANGED");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 0 && Preview.AlertKind == null);
            Poll("TICK");
            Expect(Boundary(), "BOUNDARY_SHOWN", token, 1, "SHOWN");
            Poll("TICK");
            Expect(Bridge.Show(Args(token, 2, 0, Rows(4))), "PREVIEW_SHOWN", token, 2);
            Assert(Preview.AlertKind == null);
            Click(2); End();
        });
        Test("Enter during boundary redraw confirms only the previous sequence", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(4))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Input.Queue.Enqueue(Input.Idle);
            Input.Queue.Enqueue(Enter());
            Expect(Boundary(2), "STOP", "INPUT_CHANGED");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 4 && Preview.AlertKind == null);
            ConfirmEnter(1); End();
        });
        Test("click during boundary redraw is ambiguous and cannot confirm", () => {
            Ready();
            Input.Queue.Enqueue(Input.Idle);
            Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
            Expect(Boundary(), "CANCEL", "CLICK_DURING_DISPLAY");
            Expect(Bridge.Confirm(Args(token, 1)), "CANCEL");
            End();
        });
        Test("boundary drawing failure invalidates session", () => {
            Ready();
            Preview.AlertFailed = true;
            Expect(Boundary(), "CANCEL", "PV_ALERT_FAILED");
            Expect(Bridge.Poll(Args(token)), "CANCEL");
            End();
        });
        Test("zero-thickness alert before first frame preserves sequence zero", () => {
            Ready();
            var start = Preview.Last;
            Assert(Expect(Alert(), "ALERT_SHOWN", token, 0).Length == 3);
            Assert(Preview.AlertKind == "BOUND_HOLD" && Preview.PathA == "36/35" && Preview.PathB == "38");
            Assert(Preview.Bounds.SequenceEqual(new double[] { -3.5, 0, 5, 1, 0, 7 }));
            Assert(Preview.Last == start && Preview.ShowCount == 0);
            Click(0); End();
            Assert(Preview.AlertKind == null);
        });
        Test("interference never replaces the last safe pose or changes click consent", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(6))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            var safe = Preview.Last;
            Expect(Alert(1, 0, "INTERFERENCE"), "ALERT_SHOWN", token, 1);
            Assert(Preview.AlertKind == "INTERFERENCE" && Preview.Last == safe && Preview.ShowCount == 1);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 6);
            Click(1); End();
        });
        Test("CLEAR and the next safe preview both remove the alert", () => {
            Ready();
            Expect(Alert(), "ALERT_SHOWN", token, 0);
            Poll("TICK");
            Expect(Bridge.Alert(Args(token, 0, 0, "CLEAR", "-", "-", 0, 0, 0, 0, 0, 0)),
                   "ALERT_SHOWN", token, 0);
            Assert(Preview.AlertKind == null && Preview.ShowCount == 0);
            Expect(Bridge.Show(Args(token, 1, 0, Rows(6))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Alert(1), "ALERT_SHOWN", token, 1);
            Poll("TICK");
            Expect(Bridge.Show(Args(token, 2, 0, Rows(4))), "PREVIEW_SHOWN", token, 2);
            Assert(Preview.AlertKind == null && Preview.ShowCount == 2);
            Click(2); End();
        });
        Test("blocked click while solving belongs to last safe frame", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(4))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
            Expect(Alert(1), "STOP", "INPUT_CHANGED");
            Assert(Preview.AlertCount == 0);
            Poll("CLICK");
            Expect(Bridge.Confirm(Args(token, 1)), "PREVIEW_CONFIRMED", token, 1);
            End();
        });
        Test("alert checks input mask and stops on navigation", () => {
            Ready();
            Input.Current = new Sample { Inside = true, Mask = 2 };
            Poll("TICK");
            Input.Current = Input.Idle;
            Expect(Alert(0, 2), "STOP", "INPUT_CHANGED");
            Poll("TICK");
            Input.Queue.Enqueue(new Sample { Inside = true, Middle = true, Mask = 4, Click = true });
            Expect(Alert(), "STOP", "INPUT_CHANGED");
            Assert(Preview.AlertCount == 0);
            Poll("REBASE"); Poll("TICK");
            Click(0); End();
        });
        Test("alert is never consent without a click", () => {
            Ready();
            Expect(Alert(), "ALERT_SHOWN", token, 0);
            Expect(Bridge.Confirm(Args(token, 0)), "CANCEL", "UNCONFIRMED_SEQUENCE");
            End();
        });
        Test("alert rejects forged token, changed document and stale sequence", () => {
            Ready();
            Expect(Bridge.Alert(Args("forged", 0, 0, "CLEAR", "-", "-", 0, 0, 0, 0, 0, 0)),
                   "CANCEL", "TOKEN_OR_DOCUMENT");
            var doc = Application.DocumentManager.MdiActiveDocument;
            Application.DocumentManager.MdiActiveDocument = new Autodesk.AutoCAD.ApplicationServices.Document();
            Expect(Alert(), "CANCEL", "TOKEN_OR_DOCUMENT");
            Application.DocumentManager.MdiActiveDocument = doc;
            Expect(Bridge.Show(Args(token, 1, 0, Rows(6))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Alert(), "CANCEL", "ALERT_SEQUENCE");
            Assert(Preview.AlertCount == 0);
            End();
        });
        Test("malformed alert packets fail closed", () => {
            var invalid = new List<object[]> {
                new object[] { 0, 0, "UNKNOWN", "36/35", "38", 0, 0, 0, 1, 1, 1 },
                new object[] { 0, 0, "CLEAR", "36/35", "-", 0, 0, 0, 0, 0, 0 },
                new object[] { 0, 0, "CLEAR", "-", "-", 0, 0, 0, 0, 0, 1 },
                new object[] { 0, 0, "CLEAR", "-", "-", 0, 0, 0, 0, 0 },
                new object[] { 0, 0, "CLEAR", "-", "-", 0, 0, 0, 0, 0, 0, 0 },
                new object[] { 0, 16, "INTERFERENCE", "36/35", "38", 0, 0, 0, 1, 1, 1 },
                new object[] { 0, 0, "INTERFERENCE", "36/35", "38", 1, 0, 0, 0, 1, 1 },
                new object[] { 0, 0, "BOUND_HOLD", "36/35", "38", 0, 0, 0, 1, 1, double.NaN },
                new object[] { 0, 0, "BOUND_HOLD", "36/35", "38", 0, 0, 0, 1, double.PositiveInfinity, 1 },
                new object[] { 0, 0, "BOUND_HOLD", "36/35", "38", new object[] {0, 0, 0, 1, 1, 1} }
            };
            foreach (var path in new[] { "0", "000A", "ab", "G1", "A/", "/A", "A//B", "38",
                         "8000000000000000", string.Join("/", Enumerable.Repeat("A", 26)) })
                invalid.Add(new object[] { 0, 0, "BOUND_HOLD", path, "38", 0, 0, 0, 1, 1, 1 });
            foreach (var packet in invalid)
            {
                Ready();
                Expect(Bridge.Alert(Args(new object[] {token}.Concat(packet).ToArray())), "CANCEL");
                Expect(Bridge.Poll(Args(token)), "CANCEL");
                Assert(Preview.AlertCount == 0);
                End();
            }
        });
        Test("unavailable alert leaves last safe pose usable", () => {
            Ready();
            Preview.AlertUnavailable = true;
            Assert(Expect(Alert(), "ALERT_UNAVAILABLE", token, 0).Length == 3);
            Assert(Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("alert graphics exception invalidates session until cleanup", () => {
            Ready();
            Preview.AlertFailed = true;
            Expect(Alert(), "CANCEL", "PV_ALERT_FAILED");
            Expect(Bridge.Poll(Args(token)), "CANCEL");
            End();
        });
        Test("orbit refreshes alert without advancing sequence", () => {
            Ready();
            Expect(Alert(), "ALERT_SHOWN", token, 0);
            Input.Current = new Sample { Inside = true, Middle = true, Mask = 4 };
            Poll("PAUSE"); Poll("PAUSE");
            Assert(Pointer.Turns == 1 && Preview.AlertRefreshes > 0 && Preview.AlertKind == "BOUND_HOLD");
            Input.Current = Input.Idle;
            Poll("REBASE");
            Expect(Bridge.ViewReceipt(Args(token, 0)), "ORBIT_VIEW", token, 0);
            Poll("TICK");
            Click(0); End();
        });
        Test("cancel and retry clean up the outstanding alert", () => {
            Ready();
            Expect(Alert(), "ALERT_SHOWN", token, 0);
            Input.Cancel = true;
            Expect(Bridge.Poll(Args(token)), "CANCEL", "USER_CANCELLED");
            Preview.CloseFailed = true;
            Expect(Bridge.End(Args(token)), "CANCEL");
            Expect(Bridge.Start(null), "CANCEL");
            Assert(Preview.AlertKind != null);
            Preview.CloseFailed = false;
            End();
            Assert(Preview.AlertKind == null && Preview.CloseCount == 2);
        });
        Test("rebase after selection release and leaving view", () => {
            Start();
            Input.Current = new Sample { Inside = true, Down = true };
            Poll("PAUSE");
            Input.Current = new Sample { Inside = true };
            Poll("REBASE"); Poll("TICK");
            Input.Current = new Sample();
            Poll("PAUSE");
            Input.Current = new Sample { Inside = true, Mask = 2 };
            Poll("PAUSE");
            Input.Current = new Sample { Inside = true };
            Poll("REBASE");
            End();
        });
        Test("arrow and IME repeats never latch a jog after release", () => {
            Ready();
            var sample = Input.Idle;
            foreach (int key in new[] { 0x25, 0x27, 0x10, 0x11, 0xA0, 0xA1, 0xA2, 0xA3 })
                sample.KeyDown(key, 0);
            foreach (int scan in new[] { 0x4B, 0x4D, 0x2A, 0x36, 0x1D })
                sample.KeyDown(0xE5, scan);
            Assert(sample.PauseReason == null && !sample.Click && sample.Mask == 0);
            sample.KeyLevels(true, false, true, false);
            Input.Current = sample;
            Assert((int)Poll("TICK")[4] == 5);
            Expect(Bridge.Show(Args(token, 1, 5, Rows(-1))), "PREVIEW_SHOWN", token, 1);
            sample.KeyLevels(false, true, false, true);
            Input.Current = sample;
            Assert((int)Poll("TICK")[4] == 10);
            Input.Queue.Enqueue(sample);
            sample.KeyDown(0xE5, 0x4D);
            sample.KeyLevels(false, false, false, false);
            Input.Current = sample;
            Expect(Bridge.Show(Args(token, 2, 10, Rows(3))), "STOP", "INPUT_CHANGED");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == -1 && (int)Poll("TICK")[4] == 0);
            Click(1); End();
        });
        Test("IME and ordinary escape both cancel", () => {
            foreach (var input in new[] { (0x1B, 0), (0xE5, 0x01) })
            {
                var sample = Input.Idle;
                bool cancelled = false;
                try { sample.KeyDown(input.Item1, input.Item2); }
                catch (InvalidOperationException ex) { cancelled = ex.Message == "USER_CANCELLED"; }
                Assert(cancelled);
            }
        });
        Test("Alt in the drawing invalidates pending Enter without cancelling CMOVE", () => {
            foreach (var input in new[] { (0x12, 0), (0xA4, 0), (0xA5, 0), (0xE5, 0x38) })
            {
                Ready();
                Input.Queue.Enqueue(Enter(true));
                WaitForEnterRelease();
                var alt = Input.Idle;
                alt.KeyDown(input.Item1, input.Item2);
                Input.Queue.Enqueue(alt);
                Assert((string)Poll("PAUSE")[3] == "KEY_PAUSE");
                Poll("REBASE"); Poll("TICK");
                Click(0); End();
            }
        });
        Test("IME enter and right button messages or levels pause without confirmation", () => {
            var ime = Input.Idle;
            ime.KeyDown(0xE5, 0x1C);
            var right = Input.Idle;
            right.Buttons(false, false, true, false, false);
            var down = Input.Idle;
            down.MouseMessage(0x204);
            var up = Input.Idle;
            up.MouseMessage(0x205);
            var twice = Input.Idle;
            twice.MouseMessage(0x206);
            foreach (var pause in new[] { ime, right, down, up, twice })
            {
                Assert(pause.PauseReason == "KEY_PAUSE" && !pause.EnterPressed && !pause.Click);
                Ready();
                Input.Queue.Enqueue(pause);
                Assert((string)Poll("PAUSE")[3] == "KEY_PAUSE");
                Poll("REBASE"); Poll("TICK");
                Click(0); End();
            }
        });
        Test("a clean Enter tap confirms the displayed sequence", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(4))), "PREVIEW_SHOWN", token, 1);
            Input.Queue.Enqueue(Enter());
            ConfirmEnter(1);
            Assert(Preview.ShowCount == 1 && Preview.Last[0].Matrix.ToArray()[3] == 4);
            End();
        });
        Test("held Enter on an orange alert waits for release and keeps the last safe pose", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(7))), "PREVIEW_SHOWN", token, 1);
            Poll("TICK");
            Expect(Alert(1), "ALERT_SHOWN", token, 1);
            Input.Queue.Enqueue(Enter(true, 0x1C));
            Input.Queue.Enqueue(new Sample { Inside = true, EnterDown = true });
            WaitForEnterRelease();
            WaitForEnterRelease();
            Assert(Preview.AlertKind == "BOUND_HOLD" && Preview.ShowCount == 1);
            ConfirmEnter(1);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 7);
            End();
        });
        Test("Enter during a permit check stops the candidate and confirms the prior sequence", () => {
            Ready();
            Input.Queue.Enqueue(Enter(true));
            Expect(Bridge.Check(Args(token, 0)), "STOP", "INPUT_CHANGED");
            Input.Queue.Enqueue(new Sample { Inside = true, EnterDown = true });
            WaitForEnterRelease();
            ConfirmEnter(0);
            Assert(Preview.ShowCount == 0);
            End();
        });
        foreach (bool afterDisplay in new[] { false, true })
        {
            Test("Enter during Show confirms the prior complete pose, after display=" + afterDisplay, () => {
                Ready();
                Expect(Bridge.Show(Args(token, 1, 0, Rows(4))), "PREVIEW_SHOWN", token, 1);
                Poll("TICK");
                if (afterDisplay) Input.Queue.Enqueue(Input.Idle);
                Input.Queue.Enqueue(Enter());
                Expect(Bridge.Show(Args(token, 2, 0, Rows(7))), "STOP", "INPUT_CHANGED");
                Assert(Preview.ShowCount == (afterDisplay ? 3 : 1) && Preview.Last[0].Matrix.ToArray()[3] == 4);
                ConfirmEnter(1);
                End();
            });
        }
        Test("startup Enter and bare key levels cannot create consent on release", () => {
            var held = new Sample { Inside = true, EnterDown = true };
            Start();
            Input.Queue.Enqueue(Enter(true));
            Input.Queue.Enqueue(held);
            Poll("PAUSE"); Poll("PAUSE");
            Poll("REBASE"); Poll("TICK");
            Input.Queue.Enqueue(held);
            WaitForEnterRelease();
            Poll("PAUSE");
            Poll("REBASE"); Poll("TICK");
            Click(0); End();
        });
        Test("a second Enter, competing click, navigation or focus interruption invalidates Enter", () => {
            foreach (var conflict in new[] {
                Enter(), new Sample { Inside = true, Click = true },
                new Sample { Inside = true, Middle = true }, new Sample { Inside = true, Navigation = true },
                HeldArrow(0, "KEY_PAUSE"), HeldArrow(0, "DRAWING_FOCUS_CHANGED"), HeldArrow(0, "FOCUS_WAIT")
            })
            {
                Ready();
                Input.Queue.Enqueue(Enter(true));
                WaitForEnterRelease();
                Input.Queue.Enqueue(conflict);
                Poll("PAUSE");
                RequireNeutralRebase(1);
                Click(0); End();
            }
        });
        Test("a focus owner change before Enter release cancels the pending confirmation", () => {
            Ready();
            var press = Enter(true);
            press.ObserveFocus(new IntPtr(1));
            Input.Queue.Enqueue(press);
            WaitForEnterRelease();
            var release = Input.Idle;
            release.ObserveFocus(new IntPtr(2));
            Input.Current = release;
            Assert((string)Poll("PAUSE")[3] == "DRAWING_FOCUS_CHANGED");
            Poll("REBASE"); Poll("TICK");
            Assert(Preview.ShowCount == 0);
            End();
        });
        Test("a second Enter or competing click in one sample cannot confirm", () => {
            foreach (bool duplicate in new[] { true, false })
            {
                Ready();
                var mixed = Enter();
                if (duplicate) mixed.KeyDown(0x0D, 0x1C);
                else mixed.MouseMessage(0x201);
                Input.Queue.Enqueue(mixed);
                Poll("PAUSE");
                RequireNeutralRebase(2);
                Click(0); End();
            }
        });
        Test("escape cancels while waiting for Enter release", () => {
            Ready();
            Input.Queue.Enqueue(Enter(true));
            WaitForEnterRelease();
            Input.Cancel = true;
            Expect(Bridge.Poll(Args(token)), "CANCEL", "USER_CANCELLED");
            Expect(Bridge.Confirm(Args(token, 0)), "CANCEL");
            End();
        });
        Test("extra keys pause without consuming a click or carrying held input through rebase", () => {
            Ready();
            var sample = Input.Idle;
            sample.KeyDown(0x41, 0x1E);
            sample.MouseMessage(0x201);
            Input.Queue.Enqueue(sample);
            Assert((string)Poll("PAUSE")[3] == "KEY_PAUSE");
            Input.Current = new Sample { Inside = true, Mask = 2 };
            Assert((string)Poll("PAUSE")[3] == "RELEASE_INPUT");
            Input.Current = Input.Idle;
            Poll("REBASE"); Poll("TICK");
            sample = Input.Idle;
            sample.KeyDown(0xE5, 0x30);
            Input.Queue.Enqueue(sample);
            Expect(Bridge.Show(Args(token, 1, 0, Rows(3))), "STOP", "INPUT_CHANGED");
            Assert((string)Poll("PAUSE")[3] == "KEY_PAUSE");
            Poll("REBASE"); Poll("TICK");
            Assert(Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("initial neutral focus recovery requires a fresh input baseline", () => {
            Start();
            FocusPause(0, "FOCUS_WAIT");
            FocusPause(0, "DRAWING_REFOCUS");
            Input.Current = Input.Idle;
            Assert((int)Poll("REBASE")[4] == 0);
            Assert((int)Poll("TICK")[4] == 0 && Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("a released arrow recovers neutral focus before taking a fresh direction", () => {
            Ready();
            Input.Current = HeldArrow(2);
            Assert((int)Poll("TICK")[4] == 2);
            Expect(Bridge.Show(Args(token, 1, 2, Rows(4))), "PREVIEW_SHOWN", token, 1);
            FocusPause(0, "FOCUS_WAIT");
            FocusPause(0, "DRAWING_REFOCUS");
            Input.Current = Input.Idle;
            Assert((int)Poll("REBASE")[4] == 0 && Preview.ShowCount == 1);
            Input.Current = HeldArrow(1);
            Assert((int)Poll("TICK")[4] == 1);
            Expect(Bridge.Show(Args(token, 2, 1, Rows(3))), "PREVIEW_SHOWN", token, 2);
            Input.Current = Input.Idle;
            Assert((int)Poll("TICK")[4] == 0);
            Click(2); End();
        });
        Test("a second permit encountering a pause discards a pending click", () => {
            foreach (var interrupted in new[] {
                HeldArrow(0, "FOCUS_WAIT"), HeldArrow(0, "DRAWING_REFOCUS"),
                HeldArrow(0, "KEY_PAUSE"), HeldArrow(0, "DRAWING_FOCUS_CHANGED"),
                new Sample { Inside = true, Middle = true }, new Sample { Inside = true, Navigation = true },
                new Sample { Inside = true, Busy = true }, new Sample()
            })
            {
                Ready();
                Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
                Expect(Bridge.Check(Args(token, 0)), "STOP", "INPUT_CHANGED");
                Input.Queue.Enqueue(interrupted);
                Expect(Bridge.Check(Args(token, 0)), "STOP", "INPUT_CHANGED");
                if (interrupted.PauseReason != null)
                    Assert((string)Poll("PAUSE")[3] == interrupted.PauseReason);
                Assert((int)Poll("REBASE")[4] == 0);
                Assert((int)Poll("TICK")[4] == 0);
                Click(0); End();
            }
        });
        Test("two focus interruptions before the first tick preserve only the same clean arrow", () => {
            Ready();
            for (int i = 0; i < 2; i++)
            {
                FocusPause(2, "FOCUS_WAIT");
                FocusPause(2, "DRAWING_REFOCUS");
                Input.Current = HeldArrow(2);
                Assert((int)Poll("REBASE")[4] == 2 && Preview.ShowCount == 0);
                Expect(Bridge.Check(Args(token, 2)), "STOP", "INPUT_CHANGED");
            }
            Assert((int)Poll("TICK")[4] == 2);
            Expect(Bridge.Show(Args(token, 1, 2, Rows(1))), "PREVIEW_SHOWN", token, 1);
            Input.Current = Input.Idle;
            Assert((int)Poll("TICK")[4] == 0);
            Click(1); End();
        });
        Test("a changed key or click during a second interruption requires full release", () => {
            foreach (var sample in new[] {
                HeldArrow(1, "FOCUS_WAIT"), HeldArrow(6, "FOCUS_WAIT"),
                new Sample { Inside = true, Mask = 2, Click = true, PauseReason = "FOCUS_WAIT" }
            })
            {
                Ready();
                FocusPause(2, "FOCUS_WAIT");
                FocusPause(2, "DRAWING_REFOCUS");
                Input.Current = HeldArrow(2);
                Assert((int)Poll("REBASE")[4] == 2);
                Input.Current = sample;
                Assert((string)Poll("PAUSE")[3] == "FOCUS_WAIT");
                FocusPause(sample.Mask, "DRAWING_REFOCUS");
                RequireNeutralRebase(sample.Mask);
                Click(0); End();
            }
            Assert(Preview.ShowCount == 0);
        });
        foreach (int mask in new[] { 1, 2 })
        {
            Test("same held arrow resumes only after drawing refocus and rebase, mask " + mask, () => {
                Ready();
                FocusPause(mask, "FOCUS_WAIT");
                FocusPause(mask, "DRAWING_REFOCUS");
                Input.Current = HeldArrow(mask);
                Assert((int)Poll("REBASE")[4] == mask && Preview.ShowCount == 0);
                Assert((int)Poll("TICK")[4] == mask);
                Expect(Bridge.Show(Args(token, 1, mask, Rows(mask == 1 ? -1 : 1))), "PREVIEW_SHOWN", token, 1);
                Input.Current = Input.Idle;
                Assert((int)Poll("TICK")[4] == 0);
                Click(1); End();
            });
        }
        Test("a click at focus rebase is discarded and requires neutral input", () => {
            Ready();
            FocusPause(1, "FOCUS_WAIT");
            FocusPause(1, "DRAWING_REFOCUS");
            Input.Current = new Sample { Inside = true, Mask = 1, Click = true };
            Poll("PAUSE");
            RequireNeutralRebase(1);
            Assert(Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("a click after held-arrow rebase cannot replace the first fresh tick", () => {
            Ready();
            FocusPause(2, "FOCUS_WAIT");
            FocusPause(2, "DRAWING_REFOCUS");
            Input.Current = HeldArrow(2);
            Assert((int)Poll("REBASE")[4] == 2);
            Expect(Bridge.Check(Args(token, 2)), "STOP", "INPUT_CHANGED");
            Input.Current = new Sample { Inside = true, Mask = 2, Click = true };
            Assert((string)Poll("PAUSE")[3] == "RELEASE_INPUT");
            RequireNeutralRebase(2);
            Assert(Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("mismatched and opposing arrow masks cannot resume a focus hold", () => {
            foreach (var masks in new[] { (1, 2, 2), (1, 1, 2), (3, 3, 3), (1, 1, 3), (5, 1, 1), (2, 2, 10) })
            {
                Ready();
                FocusPause(masks.Item1, "FOCUS_WAIT");
                FocusPause(masks.Item2, "DRAWING_REFOCUS");
                RequireNeutralRebase(masks.Item3);
                Click(0); End();
            }
            Assert(Preview.ShowCount == 0);
        });
        Test("a prior outside or key pause cannot turn into held-arrow rebase", () => {
            foreach (var prior in new[] { new Sample(), HeldArrow(1, "KEY_PAUSE") })
            {
                Ready();
                Input.Current = prior;
                Poll("PAUSE");
                FocusPause(1, "FOCUS_WAIT");
                FocusPause(1, "DRAWING_REFOCUS");
                RequireNeutralRebase(1);
                Click(0); End();
            }
            Assert(Preview.ShowCount == 0);
        });
        Test("focus wait during display rolls back and retries the same sequence after fresh input", () => {
            Ready();
            Input.Current = HeldArrow(2);
            Assert((int)Poll("TICK")[4] == 2);
            Input.Queue.Enqueue(Input.Current);
            Input.Queue.Enqueue(HeldArrow(2, "FOCUS_WAIT"));
            Expect(Bridge.Show(Args(token, 1, 2, Rows(7))), "STOP", "INPUT_CHANGED");
            Assert(Preview.ShowCount == 2 && Preview.Last.Single().Matrix.ToArray()[3] == 0);
            FocusPause(2, "DRAWING_REFOCUS");
            Input.Current = Input.Idle;
            Assert((int)Poll("REBASE")[4] == 0);
            Input.Current = HeldArrow(2);
            Assert((int)Poll("TICK")[4] == 2);
            Expect(Bridge.Show(Args(token, 1, 2, Rows(3))), "PREVIEW_SHOWN", token, 1);
            Assert(Preview.Last.Single().Matrix.ToArray()[3] == 3);
            Input.Current = Input.Idle;
            Poll("TICK");
            Click(1); End();
        });
        Test("real focus loss during a held arrow still cancels before display", () => {
            Ready();
            Input.Current = HeldArrow(1);
            Poll("TICK");
            Pointer.Focus = false;
            Expect(Bridge.Show(Args(token, 1, 1, Rows(-1))), "CANCEL", "FOCUS_LOST");
            Assert(Preview.ShowCount == 0);
            End();
        });
        Test("valid drawing focus changes pause both within and between samples", () => {
            Ready();
            var sample = Input.Idle;
            sample.ObserveFocus(new IntPtr(1));
            sample.ObserveFocus(new IntPtr(2));
            Input.Current = sample;
            Assert((string)Poll("PAUSE")[3] == "DRAWING_FOCUS_CHANGED");
            sample = Input.Idle;
            sample.ObserveFocus(new IntPtr(2));
            Input.Current = sample;
            Poll("REBASE"); Poll("TICK");
            Input.Queue.Enqueue(sample);
            sample = Input.Idle;
            sample.ObserveFocus(new IntPtr(1));
            Input.Current = sample;
            Expect(Bridge.Show(Args(token, 1, 0, Rows(3))), "STOP", "INPUT_CHANGED");
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 0);
            Assert((string)Poll("PAUSE")[3] == "DRAWING_FOCUS_CHANGED");
            Poll("REBASE"); Poll("TICK");
            sample.MouseMessage(0x201);
            Input.Queue.Enqueue(sample);
            Poll("CLICK");
            Expect(Bridge.Confirm(Args(token, 0)), "PREVIEW_CONFIRMED", token, 0);
            End();
        });
        Test("key interruption cannot confirm a pending click", () => {
            Ready();
            var sample = Input.Idle;
            sample.MouseMessage(0x201);
            Input.Queue.Enqueue(sample);
            Expect(Bridge.Check(Args(token, 0)), "STOP");
            sample = Input.Idle;
            sample.KeyDown(0x41, 0x1E);
            Input.Queue.Enqueue(sample);
            Poll("PAUSE"); Poll("REBASE"); Poll("TICK");
            Input.Queue.Enqueue(new Sample { Inside = true, Click = true });
            Poll("CLICK");
            Input.Queue.Enqueue(sample);
            Expect(Bridge.Confirm(Args(token, 0)), "CANCEL", "CLICK_CONTEXT_CHANGED");
            End();
        });
        Test("physical middle and queued wheel messages never cancel a drag", () => {
            foreach (var message in new uint[]{0x207, 0x208, 0x209, 0x20A, 0x20E})
            {
                var sample = Input.Idle;
                sample.MouseMessage(message);
                Assert(sample.Navigation && !sample.Click);
                sample.Buttons(false, false, false, false, true);
                Assert(sample.Middle);
            }
            var click = Input.Idle;
            click.MouseMessage(0x201);
            Assert(click.Click && !click.Navigation);
            bool cancelled = false;
            try { click.Buttons(true, false, false, false, true); }
            catch (InvalidOperationException e) { cancelled = e.Message == "USER_CANCELLED"; }
            Assert(cancelled);
        });
        Test("orbit preserves the displayed pose and click sequence", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(6))), "PREVIEW_SHOWN", token, 1);
            Input.Current = new Sample { Inside=true, Middle=true, Mask=4 };
            Assert((string)Poll("PAUSE")[3] == "NAVIGATION");
            Assert((string)Poll("PAUSE")[3] == "ORBIT");
            Assert((string)Poll("PAUSE")[3] == "ORBIT");
            Assert(Pointer.Turns == 2 && Preview.ShowCount == 1);
            Assert(Preview.Last[0].Matrix.ToArray()[3] == 6);
            Input.Current = new Sample { Inside=true, Mask=4 };
            Poll("PAUSE");
            Input.Current = Input.Idle;
            Poll("REBASE");
            Expect(Bridge.ViewReceipt(Args(token, 1)), "ORBIT_VIEW", token, 1);
            Poll("TICK");
            Click(1); End();
        });
        Test("orbit during solver stops candidate and cancels overlapping click intent", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Middle=true, Mask=4, Click=true };
            Expect(Bridge.Show(Args(token, 1, 0, Rows(7))), "STOP");
            Assert(Preview.ShowCount == 0);
            Poll("PAUSE");
            Input.Current = Input.Idle;
            Poll("REBASE"); Poll("TICK");
            Assert(Pointer.Turns == 0);
            End();
        });
        Test("wheel or middle alone does not orbit or cancel", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Navigation=true };
            Poll("PAUSE");
            Input.Current = new Sample { Inside=true, Middle=true };
            Poll("PAUSE");
            Input.Current = Input.Idle;
            Poll("REBASE"); Poll("TICK");
            Assert(Pointer.Turns == 0);
            Click(0); End();
        });
        Test("stale orbit receipt and unsolicited view request fail", () => {
            Ready();
            Expect(Bridge.ViewReceipt(Args(token, 0)), "CANCEL");
            End(); Ready();
            Input.Current = new Sample { Inside=true, Middle=true, Mask=4 };
            Poll("PAUSE"); Poll("PAUSE");
            Input.Current = Input.Idle;
            Poll("REBASE");
            Expect(Bridge.ViewReceipt(Args(token, 2)), "CANCEL");
            End();
        });
        Test("view rebase required before resuming", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Middle=true, Mask=4 };
            Poll("PAUSE"); Poll("PAUSE");
            Input.Current = Input.Idle;
            Poll("REBASE");
            Expect(Bridge.Poll(Args(token)), "CANCEL", "ORBIT_RECEIPT_REQUIRED");
            End();
        });
        Test("outside gesture does not advance and reentry reanchors", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Middle=true, Mask=4 };
            Poll("PAUSE");
            Pointer.InView = false;
            Poll("PAUSE");
            Pointer.InView = true;
            Poll("PAUSE");
            Assert(Pointer.Turns == 0);
            Poll("PAUSE");
            Assert(Pointer.Turns == 1);
            Preview.Dirty = true;
            Expect(Bridge.Poll(Args(token)), "CANCEL");
            End();
        });
        Test("no confirm without click", () => {
            Ready();
            Expect(Bridge.Confirm(Args(token, 0)), "CANCEL");
            End();
        });
        Test("token and document binding", () => {
            Ready();
            Expect(Bridge.Start(null), "CANCEL");
            Expect(Bridge.End(Args("other")), "CANCEL");
            var doc = Application.DocumentManager.MdiActiveDocument;
            Application.DocumentManager.MdiActiveDocument = new Autodesk.AutoCAD.ApplicationServices.Document();
            Expect(Bridge.End(Args(token)), "CANCEL");
            Application.DocumentManager.MdiActiveDocument = doc;
            End();
        });
        Test("wrong sequence never shown", () => {
            Ready();
            Expect(Bridge.Show(Args(token, 2, 0, Rows())), "CANCEL");
            Assert(Preview.ShowCount == 0);
            End();
        });
        Test("malformed poses and duplicate handles", () => {
            var reflected = Row(); reflected[4] = -1.0;
            foreach (var rows in new[] {new object[]{Row(), Row()}, new object[]{reflected},
                    Rows(double.NaN), new object[]{Row("00A")}, new object[0]})
            {
                Ready();
                Expect(Bridge.Show(Args(token, 1, 0, rows)), "CANCEL");
                Assert(Preview.ShowCount == 0);
                End();
            }
        });
        Test("release before display", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Mask=2 };
            Poll("TICK");
            Expect(Bridge.Check(Args(token, 2)), "VALID");
            Input.Current = new Sample { Inside=true };
            Expect(Bridge.Show(Args(token, 1, 2, Rows(7))), "STOP");
            Assert(Preview.ShowCount == 0);
            Click(0); End();
        });
        Test("release during display restores last pose", () => {
            Ready();
            Input.Current = new Sample { Inside=true, Mask=2 };
            Poll("TICK");
            Input.Queue.Enqueue(Input.Current);
            Input.Current = new Sample { Inside=true };
            Expect(Bridge.Show(Args(token, 1, 2, Rows(7))), "STOP");
            Assert(Preview.ShowCount == 2 && Preview.Last[0].Matrix.ToArray()[3] == 0);
            Click(0); End();
        });
        Test("pending click belongs to previous frame", () => {
            Ready();
            Input.Queue.Enqueue(new Sample { Inside=true, Click=true });
            Expect(Bridge.Show(Args(token, 1, 0, Rows(3))), "STOP");
            Poll("CLICK");
            Expect(Bridge.Confirm(Args(token, 0)), "PREVIEW_CONFIRMED", token, 0);
            End();
        });
        Test("ambiguous click cancels", () => {
            Ready();
            Input.Queue.Enqueue(Input.Current);
            Input.Queue.Enqueue(new Sample { Inside=true, Click=true });
            Expect(Bridge.Show(Args(token, 1, 0, Rows(3))), "CANCEL", "CLICK_DURING_DISPLAY");
            Expect(Bridge.Confirm(Args(token, 1)), "CANCEL");
            End();
        });
        Test("source changed before confirmation", () => {
            Ready();
            Input.Queue.Enqueue(new Sample { Inside=true, Click=true });
            Poll("CLICK");
            Preview.Dirty = true;
            Expect(Bridge.Confirm(Args(token, 0)), "CANCEL");
            End();
        });
        Test("redraw does not consume a queued click", () => {
            Ready();
            Input.Queue.Enqueue(new Sample { Inside=true, Click=true });
            Expect(Bridge.Present(Args(token)), "PRESENTED", token);
            Poll("CLICK");
            Expect(Bridge.Confirm(Args(token, 0)), "PREVIEW_CONFIRMED", token, 0);
            End();
        });
        Test("focus lost between click and close blocks completion", () => {
            Ready();
            Click(0);
            Pointer.Focus = false;
            Expect(Bridge.End(Args(token)), "CANCEL");
            End();
        });
        Test("cleanup retry retains ownership", () => {
            Ready();
            Preview.CloseFailed = true;
            Expect(Bridge.End(Args(token)), "CANCEL");
            Expect(Bridge.Start(null), "CANCEL");
            Preview.CloseFailed = false;
            End();
        });
        Test("lost focus cancels", () => {
            Ready();
            Pointer.Focus = false;
            Expect(Bridge.Poll(Args(token)), "CANCEL");
            End();
        });
        Console.WriteLine("Bridge test groups: " + cases);
    }
}
