// Test host for the bridge and spring drawing logic. The DLL project excludes this
// directory. These doubles do not exercise Windows input or AutoCAD graphics.
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Geometry;
using Application = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace C3DMove.Jog
{
    internal static class Host
    {
        // The real Bridge owns its session. End it before resetting the host.
        internal static void Reset()
        {
            Application.Version = "24.1";
            Application.AttachFailure = Application.DetachFailure = false;
            Application.DocumentManager.MdiActiveDocument = new Document();
            Pointer.Focus = Pointer.InView = true;
            Pointer.OwnershipFailure = false;
            Pointer.Turns = Pointer.Constructions = Input.Reads = 0;
            Preview.Dirty = Preview.CloseFailed = false;
            Preview.ShowCount = Preview.CloseCount = 0;
            Preview.Initial = Preview.Last = null;
            Preview.AlertFailed = Preview.AlertUnavailable = false;
            Preview.AlertCount = Preview.AlertRefreshes = 0;
            Preview.AlertKind = Preview.PathA = Preview.PathB = null;
            Preview.Bounds = null;
#if JOG_R18
            Preview.BlockErase = null;
#endif
            Input.Current = Input.Idle;
            Input.Cancel = false;
            Input.Queue.Clear();
        }
    }

    internal sealed class Pointer
    {
        internal static bool Focus = true, InView = true;
        internal static bool OwnershipFailure;
        internal bool OwnsDrawingKey(IntPtr hwnd)
        {
            if (OwnershipFailure) throw new InvalidOperationException("OWNERSHIP_QUERY");
            return hwnd == new IntPtr(1) && Focus && InView;
        }
        internal static int Turns, Constructions;
        bool anchored;
        internal void StopOrbit() { anchored = false; }
        internal bool OrbitStep()
        {
            if (!anchored) { anchored = true; return false; }
            ++Turns;
            return true;
        }
        readonly Document doc;
        internal Pointer(Document doc) { ++Constructions; this.doc = doc; }
        internal bool Focused() => Focus;
        internal bool Inside() => InView;
        internal Point3d UcsPoint() => new Point3d(1, 2, 3);
        internal void CheckView()
        {
            if (doc != Application.DocumentManager.MdiActiveDocument)
                throw new InvalidOperationException("VIEW_CHANGED");
        }
    }

    internal static class Input
    {
        internal static readonly Sample Idle = new Sample {
            Inside = true, Mask = 0, Down = false, Click = false, Busy = false
        };
        internal static Sample Current = Idle;
        internal static bool Cancel;
        internal static int Reads;
        internal static readonly Queue<Sample> Queue = new Queue<Sample>();
        internal static Sample Read(Pointer pointer, bool wait)
        {
            ++Reads;
            pointer.CheckView();
            if (!pointer.Focused()) throw new InvalidOperationException("FOCUS_LOST");
            if (Cancel) throw new InvalidOperationException("USER_CANCELLED");
            var sample = Queue.Count == 0 ? Current : Queue.Dequeue();
            if (sample.Focus == IntPtr.Zero && sample.PauseReason == null)
                sample.Focus = new IntPtr(1);
            sample.Inside &= pointer.Inside();
            return sample;
        }
    }

    internal sealed partial class Preview
    {
        internal static bool Dirty, CloseFailed;
        internal static int ShowCount, CloseCount;
        internal static List<Pose> Initial, Last;
        internal static bool AlertFailed, AlertUnavailable;
        internal static int AlertCount, AlertRefreshes;
        internal static string AlertKind, PathA, PathB;
        internal static double[] Bounds;
        readonly Document doc;
        internal Preview(Document doc) { this.doc = doc; Check(); }
        internal void Check()
        {
            if (Dirty) throw new InvalidOperationException("PV_SOURCE_CHANGED");
            if (doc != Application.DocumentManager.MdiActiveDocument)
                throw new InvalidOperationException("PV_DOCUMENT_CHANGED");
        }
        internal void Begin(List<Pose> poses) { Check(); Initial = Last = poses; }
        internal void ViewChange(Action action)
        {
            Check(); action(); Check();
            if (AlertKind != null) ++AlertRefreshes;
#if JOG_R18
            RefreshSpring();
#endif
        }
        internal void Show(List<Pose> poses)
        {
            Check(); Last = poses; ShowCount++; ClearAlert();
#if JOG_R18
            DrawSpring(poses as SpringFrame);
#endif
        }
        internal bool ShowBoundary(List<Pose> poses, string pathA, string pathB, double[] bounds)
        {
            Show(poses);
            return Alert("BOUND_HOLD", pathA, pathB, bounds);
        }
        static void ClearAlert() { AlertKind = PathA = PathB = null; Bounds = null; }
        internal bool Alert(string kind, string pathA, string pathB, double[] bounds)
        {
            Check();
            ++AlertCount;
            if (AlertFailed) throw new InvalidOperationException("PV_ALERT_FAILED");
            ClearAlert();
            if (AlertUnavailable) return false;
            if (kind != "CLEAR")
            {
                AlertKind = kind;
                PathA = pathA;
                PathB = pathB;
                Bounds = bounds;
            }
            return true;
        }
        internal void Close()
        {
            CloseCount++;
            if (CloseFailed) throw new InvalidOperationException("PV_CLOSE_FAILED");
#if JOG_R18
            Require(ClearSpring(), "PV_CLEANUP_PENDING");
#endif
            ClearAlert();
        }
    }
}

namespace Autodesk.AutoCAD.Runtime
{
    public sealed class CommandClassAttribute : Attribute
    {
        public CommandClassAttribute(Type type) { }
    }
    public sealed class LispFunctionAttribute : Attribute
    {
        public string Name { get; }
        public LispFunctionAttribute(string name) { Name = name; }
    }
    public enum ErrorStatus { InvalidInput, UserBreak }
    public sealed class Exception : System.Exception
    {
        public ErrorStatus ErrorStatus { get; }
        public Exception(ErrorStatus status) { ErrorStatus = status; }
    }
    public enum LispDataType
    {
        Double = 5001, Int16 = 5003, Text = 5005, ObjectId = 5006,
        Point3d = 5009, Int32 = 5010, ListBegin = 5016, ListEnd = 5017
    }
}

namespace Autodesk.AutoCAD.ApplicationServices.Core
{
    public static class Application
    {
        public static string Version = "24.1";
        public static readonly DocumentCollection DocumentManager = new DocumentCollection();
        static EventHandler<PreTranslateMessageEventArgs> translate;
        public static bool AttachFailure, DetachFailure;
        public static int Listeners => translate?.GetInvocationList().Length ?? 0;
        public static event EventHandler<PreTranslateMessageEventArgs> PreTranslateMessage
        {
            add
            {
                translate += value;
                if (AttachFailure) throw new InvalidOperationException("AFTER_PARTIAL_ATTACH");
            }
            remove
            {
                if (DetachFailure) throw new InvalidOperationException("CANNOT_DETACH");
                translate -= value;
            }
        }
        public static bool Send(int message, int key, int window = 1, int flags = 0, bool handled = false)
        {
            var e = new PreTranslateMessageEventArgs {
                Message = new NativeMessage {
                    hwnd = new IntPtr(window), message = message,
                    wParam = new IntPtr(key), lParam = new IntPtr(flags)
                },
                Handled = handled
            };
            translate?.Invoke(null, e);
            return e.Handled;
        }
        public static object GetSystemVariable(string name) =>
            name == "ACADVER" ? Version : throw new NotSupportedException(name);
    }
}

namespace Autodesk.AutoCAD.ApplicationServices
{
    public struct NativeMessage
    {
        public IntPtr hwnd, wParam, lParam;
        public int message;
    }
    public sealed class PreTranslateMessageEventArgs : EventArgs
    {
        public NativeMessage Message;
        public bool Handled;
    }
    public sealed class DocumentCollection
    {
        public Document MdiActiveDocument = new Document();
        public event EventHandler DocumentToBeDeactivated;
        public bool Watching => DocumentToBeDeactivated != null;
        public void Deactivate() => DocumentToBeDeactivated?.Invoke(this, EventArgs.Empty);
    }
    public sealed class Document
    {
        public event EventHandler LispEnded, LispCancelled, CommandCancelled, CommandFailed, CommandEnded;
        public bool Watching => LispEnded != null || LispCancelled != null || CommandCancelled != null ||
            CommandFailed != null || CommandEnded != null;
        public void Finish(string reason)
        {
            switch (reason)
            {
                case "LispEnded": LispEnded?.Invoke(this, EventArgs.Empty); break;
                case "LispCancelled": LispCancelled?.Invoke(this, EventArgs.Empty); break;
                case "CommandEnded": CommandEnded?.Invoke(this, EventArgs.Empty); break;
                case "CommandCancelled": CommandCancelled?.Invoke(this, EventArgs.Empty); break;
                case "CommandFailed": CommandFailed?.Invoke(this, EventArgs.Empty); break;
                default: throw new InvalidOperationException(reason);
            }
        }
        public readonly Database Database = new Database();
        public readonly Editor Editor = new Editor();
        public bool IsActive = true;
    }
    public sealed class Editor
    {
        public int Updates, Prompts;
        public Func<PromptStringOptions, PromptResult> OnPrompt;
        public void UpdateScreen() { Updates++; }
        public PromptResult GetString(PromptStringOptions options)
        {
            ++Prompts;
            return OnPrompt == null ? new PromptResult(PromptStatus.None) : OnPrompt(options);
        }
    }
}

namespace Autodesk.AutoCAD.EditorInput
{
    public enum PromptStatus { None, OK, Cancel, Error }
    public sealed class PromptStringOptions
    {
        public readonly string Message;
        public bool AllowSpaces;
        public PromptStringOptions(string message) { Message = message; }
    }
    public sealed class PromptResult
    {
        public readonly PromptStatus Status;
        public readonly string StringResult;
        public PromptResult(PromptStatus status, string text = null) { Status = status; StringResult = text; }
    }
}

namespace Autodesk.AutoCAD.DatabaseServices
{
    public readonly struct TypedValue
    {
        public readonly int TypeCode;
        public readonly object Value;
        public TypedValue(int code, object value = null) { TypeCode = code; Value = value; }
    }
    public sealed class ResultBuffer : List<TypedValue>
    {
        public ResultBuffer(params TypedValue[] fields) : base(fields) { }
        public TypedValue[] AsArray() => ToArray();
    }
    public readonly struct Handle
    {
        public readonly long Value;
        public Handle(long value) { Value = value; }
    }
    public readonly struct ObjectId
    {
        readonly Database db;
        public readonly Handle Handle;
        public ObjectId(long value, Database database = null) { Handle = new Handle(value); db = database; }
        public bool IsNull => Handle.Value == 0;
        public bool IsValid => db != null && db.Objects.ContainsKey(this);
        public bool IsErased => false;
        public bool IsEffectivelyErased => false;
        public static bool operator ==(ObjectId a, ObjectId b) =>
            a.db == b.db && a.Handle.Value == b.Handle.Value;
        public static bool operator !=(ObjectId a, ObjectId b) => !(a == b);
        public override bool Equals(object obj) => obj is ObjectId id && this == id;
        public override int GetHashCode() => Handle.Value.GetHashCode();
    }

    public sealed class Database
    {
        internal readonly Dictionary<ObjectId, object> Objects = new Dictionary<ObjectId, object>();
        public readonly ObjectId BlockTableId, ModelId, BeginId;
        public readonly TransactionManager TransactionManager;
        public Database()
        {
            TransactionManager = new TransactionManager(this);
            BlockTableId = new ObjectId(1, this);
            ModelId = new ObjectId(2, this);
            BeginId = new ObjectId(3, this);
            Objects.Add(BlockTableId, new BlockTable(ModelId));
            Objects.Add(ModelId, new BlockTableRecord { BlockBeginId = BeginId });
            Objects.Add(BeginId, new object());
            Objects.Add(new ObjectId(0xA, this), new BlockReference { OwnerId = ModelId });
            Objects.Add(new ObjectId(0xB, this), new BlockReference { OwnerId = ModelId, IsDynamicBlock = true });
            Objects.Add(new ObjectId(0xC, this), new BlockReference { OwnerId = new ObjectId(4, this) });
        }
        public ObjectId GetObjectId(bool create, Handle handle, int xref)
        {
            if (create || xref != 0) throw new NotSupportedException();
            var id = new ObjectId(handle.Value, this);
            return id.IsValid ? id : default;
        }
    }
    public enum OpenMode { ForRead }
    public sealed class TransactionManager
    {
        readonly Database db;
        internal TransactionManager(Database db) { this.db = db; }
        public Transaction StartOpenCloseTransaction() => new Transaction(db);
    }
    public sealed class Transaction : IDisposable
    {
        readonly Database db;
        internal Transaction(Database db) { this.db = db; }
        public object GetObject(ObjectId id, OpenMode mode) =>
            mode == OpenMode.ForRead ? db.Objects[id] : throw new NotSupportedException();
        public void Commit() { }
        public void Dispose() { }
    }
    public sealed class BlockTable
    {
        readonly ObjectId model;
        internal BlockTable(ObjectId model) { this.model = model; }
        public ObjectId this[string key] =>
            key == BlockTableRecord.ModelSpace ? model : throw new KeyNotFoundException(key);
    }
    public sealed class BlockTableRecord
    {
        public const string ModelSpace = "*Model_Space";
        public ObjectId BlockBeginId;
    }
    public sealed class BlockReference
    {
        public ObjectId OwnerId;
        public bool IsDynamicBlock;
        public RXClass GetRXClass() => new RXClass();
    }
    public sealed class RXClass { public string Name => "AcDbBlockReference"; }
}

namespace Autodesk.AutoCAD.Geometry
{
    public readonly struct Point3d
    {
        public readonly double X, Y, Z;
        public Point3d(double x, double y, double z) { X = x; Y = y; Z = z; }
    }
    public readonly struct Tolerance
    {
        public readonly double EqualVector, EqualPoint;
        public Tolerance(double vector, double point) { EqualVector = vector; EqualPoint = point; }
    }
    public readonly struct Matrix3d
    {
        readonly double[] data;
        public Matrix3d(double[] m)
        {
            if (m.Length != 16 || m[12] != 0 || m[13] != 0 || m[14] != 0 || m[15] != 1)
                throw new NotSupportedException("Only affine 4x4 matrices are supported");
            data = (double[])m.Clone();
        }
        public double[] ToArray() => (double[])data.Clone();
        public double GetDeterminant()
        {
            var a = data;
            return a[0] * (a[5]*a[10] - a[6]*a[9])
                 - a[1] * (a[4]*a[10] - a[6]*a[8])
                 + a[2] * (a[4]*a[9] - a[5]*a[8]);
        }
        double Dot(int i, int j) =>
            data[i]*data[j] + data[4+i]*data[4+j] + data[8+i]*data[8+j];
        public bool IsUniscaledOrtho(Tolerance tol)
        {
            // The columns must be orthogonal, with one common nonzero scale.
            // Reflection and uniform scaling are then caught by Wire's det test.
            double scale2 = Dot(0, 0);
            if (!(scale2 > 0) || double.IsInfinity(scale2)) return false;
            for (int i = 0; i < 3; i++)
                for (int j = 0; j <= i; j++)
                    if (!(Math.Abs(Dot(i, j) / scale2 - (i == j ? 1 : 0)) <= tol.EqualVector))
                        return false;
            return true;
        }
    }
}
