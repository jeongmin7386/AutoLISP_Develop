// A read-only drawing and an instrumented graphics manager. Host exceptions
// and registration failures are injected by tests, never by the real DLL.
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.GraphicsInterface;

namespace C3DMove.Jog
{
    internal sealed class Pose { public string Handle; public Matrix3d Matrix; }
#if JOG_R10A
    internal static class OutlineGeometry
    {
        internal static bool Read(Solid3d solid, int budget, List<Point3d[]> segments, bool straightOnly = false)
        {
            if (segments == null) return false;
            if (segments.Count != 0) { segments.Clear(); return false; }
            if (solid == null || solid.IsNull || budget <= 0) return false;
            solid.EdgeReads++;
            var edges = solid.Edges;
            if (edges == null || edges.Count == 0 || edges.Count > budget ||
                edges.Exists(edge => edge == null || edge.Length != 2)) return false;
            foreach (var edge in edges) segments.Add((Point3d[])edge.Clone());
            return true;
        }
    }
#endif
}

namespace Autodesk.AutoCAD.ApplicationServices.Core
{
    public static class Application
    {
        public static readonly DocumentCollection DocumentManager = new DocumentCollection();
#if JOG_R10A
        public static object GetSystemVariable(string key)
        {
            if (key == "SCREENSIZE") return new Point2d(1200, 650);
            throw new ArgumentException(key);
        }
#endif
    }
}

namespace Autodesk.AutoCAD.ApplicationServices
{
    public sealed class Document
    {
        public readonly Database Database = new Database();
        public readonly Editor Editor = new Editor();
    }
    public sealed class Editor
    {
        public double ViewHeight = 650.0;
        public Vector3d ViewDirection = new Vector3d(0, 0, 1);
        public ViewTableRecord GetCurrentView() => new ViewTableRecord {
            Height = ViewHeight, ViewDirection = this.ViewDirection
        };
        public int Refreshes;
        public Action OnRefresh;
        public void UpdateScreen() { Refreshes++; OnRefresh?.Invoke(); }
    }
    public sealed class DocumentCollectionEventArgs { public Document Document; }
    public sealed class DocumentCollection
    {
        public Document MdiActiveDocument;
        public event EventHandler<DocumentCollectionEventArgs> DocumentToBeDeactivated;
        public bool Watching => DocumentToBeDeactivated != null;
    }
}

namespace Autodesk.AutoCAD.GraphicsInterface
{
    public enum TransientDrawingMode { Main, DirectShortTerm }
    public sealed class TransientManager
    {
        public static TransientManager CurrentTransientManager;
        public readonly List<Entity> Allocated = new List<Entity>();
        public readonly List<Entity> Active = new List<Entity>();
        public readonly List<Entity> Updated = new List<Entity>();
        // Model a graphics host that caches the color from registration.
        // UpdateTransient alone does not replace this snapshot.
        public readonly Dictionary<Entity, short> RegisteredColors = new Dictionary<Entity, short>();
        public int Attempts, InvalidDisposals, RejectAdd, ThrowAfterAdd;
        public Entity RejectErase, RejectUpdate;
        public bool MainOnly = true;
        public bool AddTransient(Entity entity, TransientDrawingMode mode, int submode, IntegerCollection views)
        {
            MainOnly &= mode == TransientDrawingMode.Main;
            if (!entity.ObjectId.IsNull || entity.IsDisposed || Active.Contains(entity))
                throw new InvalidOperationException("Invalid registration");
            if (++Attempts == RejectAdd) return false;
            Active.Add(entity);
            RegisteredColors.Add(entity, entity.ColorIndex);
            if (Attempts == ThrowAfterAdd) throw new ArgumentException("Registered before failure");
            return true;
        }
        public bool EraseTransient(Entity entity, IntegerCollection views)
        {
            if (entity == RejectErase || !Active.Remove(entity)) return false;
            return RegisteredColors.Remove(entity);
        }
        public void UpdateTransient(Entity entity, IntegerCollection views)
        {
            if (!Active.Contains(entity) || entity.IsDisposed) throw new ArgumentException("Not active");
            if (entity == RejectUpdate) throw new ArgumentException("Refresh failure");
            Updated.Add(entity);
        }
    }
}

namespace Autodesk.AutoCAD.DatabaseServices
{
    public readonly struct Handle
    {
        public readonly long Value;
        public Handle(long value) { Value = value; }
    }
    public readonly struct ObjectId
    {
        public readonly Handle Handle;
        public ObjectId(long value) { Handle = new Handle(value); }
        public bool IsNull => Handle.Value == 0;
        public bool IsValid => !IsNull;
        public bool IsErased => false;
        public bool IsEffectivelyErased => false;
        public static bool operator ==(ObjectId a, ObjectId b) => a.Handle.Value == b.Handle.Value;
        public static bool operator !=(ObjectId a, ObjectId b) => !(a == b);
        public override bool Equals(object obj) => obj is ObjectId id && this == id;
        public override int GetHashCode() => Handle.Value.GetHashCode();
    }
    public class DBObject
    {
        public Database Database;
        public ObjectId ObjectId, OwnerId, ExtensionDictionary;
    }
    public sealed class ViewportTableRecord : DBObject { }
    public sealed class ViewTableRecord : DBObject, IDisposable
    {
        public double Height;
        public Vector3d ViewDirection;
        public void Dispose() { }
    }
    public sealed class LayerTableRecord : DBObject { public bool IsOff, IsFrozen; }
    public sealed class RXClass { public string Name; }
    public enum LineWeight { LineWeight050, LineWeight070, LineWeight100 }
    public abstract class Entity : DBObject
    {
        public bool Visible = true, IsDisposed;
        public ObjectId LayerId;
        public short ColorIndex = 256;
        public LineWeight LineWeight;
        public RXClass GetRXClass() => new RXClass {
            Name = this is Solid3d ? "AcDb3dSolid" : "AcDb" + GetType().Name
        };
        public object Clone()
        {
            var clone = (Entity)MemberwiseClone();
            clone.ObjectId = clone.OwnerId = default;
            clone.Database = null;
            TransientManager.CurrentTransientManager.Allocated.Add(clone);
            return clone;
        }
        public void Dispose()
        {
            var tm = TransientManager.CurrentTransientManager;
            if (!ObjectId.IsNull || IsDisposed || tm.Active.Contains(this)) tm.InvalidDisposals++;
            IsDisposed = true;
        }
    }
    public sealed class BlockReference : Entity
    {
        public bool IsDynamicBlock;
        public readonly List<ObjectId> AttributeCollection = new List<ObjectId>();
        public ObjectId BlockTableRecord;
        public Matrix3d BlockTransform = Matrix3d.Identity;
        public Point3d ScaleFactors = new Point3d(1, 1, 1);
    }
    public sealed class Extents3d
    {
        public Point3d MinPoint, MaxPoint;
        public Extents3d() { }
        public Extents3d(Point3d min, Point3d max) { MinPoint = min; MaxPoint = max; }
        public void AddPoint(Point3d p)
        {
            MinPoint = new Point3d(Math.Min(MinPoint.X, p.X), Math.Min(MinPoint.Y, p.Y), Math.Min(MinPoint.Z, p.Z));
            MaxPoint = new Point3d(Math.Max(MaxPoint.X, p.X), Math.Max(MaxPoint.Y, p.Y), Math.Max(MaxPoint.Z, p.Z));
        }
    }
    public sealed class Solid3d : Entity
    {
        public bool IsNull;
#if JOG_R10A
        public List<Point3d[]> Edges;
        public int EdgeReads;
#endif
        public Extents3d GeometricExtents;
        public Matrix3d Transform = Matrix3d.Identity;
        public void TransformBy(Matrix3d matrix) { Transform = matrix * Transform; }
    }
    public sealed class Line : Entity
    {
        public Point3d StartPoint, EndPoint;
        public Line(Point3d start, Point3d end)
        {
            StartPoint = start;
            EndPoint = end;
            TransientManager.CurrentTransientManager.Allocated.Add(this);
        }
    }
    public sealed class Polyline : Entity
    {
        public readonly List<Point2d> Vertices;
        public Vector3d Normal;
        public double Elevation, ConstantWidth;
        public bool Closed;
        public Polyline(int capacity)
        {
            Vertices = new List<Point2d>(capacity);
            TransientManager.CurrentTransientManager.Allocated.Add(this);
        }
        public void AddVertexAt(int i, Point2d point, double bulge, double startWidth, double endWidth)
        {
            if (bulge != 0 || startWidth != 0 || endWidth != 0) throw new NotSupportedException();
            Vertices.Insert(i, point);
        }
        public void SetPointAt(int i, Point2d point) { Vertices[i] = point; }
#if JOG_R19
        public void TransformBy(Matrix3d matrix)
        {
            double z = Elevation;
            for (int i = 0; i < Vertices.Count; ++i)
            {
                var p = new Point3d(Vertices[i].X,Vertices[i].Y,z).TransformBy(matrix);
                Vertices[i] = new Point2d(p.X,p.Y);
                Elevation = p.Z;
            }
        }
#endif
    }
    public sealed class BlockTableRecord : DBObject, IEnumerable<ObjectId>
    {
        public const string ModelSpace = "*Model_Space";
        public bool IsLayout, IsDynamicBlock, IsFromExternalReference, IsFromOverlayReference, IsDependent;
        public IEnumerator<ObjectId> GetEnumerator()
        {
            foreach (var obj in Database.Objects.Values)
                if (obj is Entity && obj.OwnerId == ObjectId) yield return obj.ObjectId;
        }
        System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
    }
    public sealed class BlockTable : DBObject { public ObjectId this[string key] => new ObjectId(2); }
    public enum OpenMode { ForRead }
    public sealed class Transaction : IDisposable
    {
        readonly Database db;
        public Transaction(Database database) { db = database; }
        public DBObject GetObject(ObjectId id, OpenMode mode) => db.Objects[id.Handle.Value];
        public void Commit() { }
        public void Dispose() { }
    }
    public sealed class ObjectEventArgs : EventArgs { public DBObject DBObject; }
    public sealed class ObjectErasedEventArgs : EventArgs { }
    public static class HostApplicationServices { public static Database WorkingDatabase; }
    public sealed class Database
    {
        public bool TileMode = true, IsDisposed;
        public readonly ObjectId CurrentSpaceId = new ObjectId(2);
        public readonly ObjectId CurrentViewportTableRecordId = new ObjectId(7);
        public event EventHandler<ObjectEventArgs> ObjectModified, ObjectAppended, ObjectReappended, ObjectUnappended;
        public event EventHandler<ObjectErasedEventArgs> ObjectErased;
        public bool Watching => ObjectModified != null || ObjectAppended != null || ObjectReappended != null
                                || ObjectUnappended != null || ObjectErased != null;
        public void Modify(DBObject obj) => ObjectModified?.Invoke(this, new ObjectEventArgs { DBObject = obj });
        public readonly Dictionary<long, DBObject> Objects = new Dictionary<long, DBObject>();
        public ObjectId BlockTableId => new ObjectId(1);
        public ObjectId GetObjectId(bool create, Handle handle, int xref)
        {
            if (create || xref != 0) throw new NotSupportedException();
            return Objects.ContainsKey(handle.Value) ? new ObjectId(handle.Value) : default;
        }
        public Database TransactionManager => this;
        public Transaction StartOpenCloseTransaction() => new Transaction(this);
        public void Add(long id, long owner, DBObject obj)
        {
            obj.ObjectId = new ObjectId(id);
            obj.OwnerId = new ObjectId(owner);
            obj.Database = this;
            Objects.Add(id, obj);
        }
    }
}
