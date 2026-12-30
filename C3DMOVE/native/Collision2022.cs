// AutoCAD 2022 / .NET Framework 4.8. Versioned Lisp entry points avoid older loaded DLLs.
// The drawing is opened for read only. Only detached solids enter the modeler.
using System;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
#if COLLISION_R10
using Br = Autodesk.AutoCAD.BoundaryRepresentation;
#endif

[assembly: CommandClass(typeof(C3DMove.Collision2022))]

namespace C3DMove
{
    public static partial class Collision2022
    {
        const int MaxDepth = 24;
        const double Limit = 1e12;
#if COLLISION_R19B
        const string Abi = "_13";
#elif COLLISION_R19A
        const string Abi = "_12";
#elif COLLISION_R19
        const string Abi = "_11";
#elif COLLISION_R18
        const string Abi = "_10";
#elif COLLISION_R17
        const string Abi = "_9";
#elif COLLISION_R14
        const string Abi = "_8";
#elif COLLISION_R10
        const string Abi = "_7";
#elif COLLISION_R8
        const string Abi = "_6";
#elif COLLISION_R6
        const string Abi = "_5";
#elif COLLISION_R5
        const string Abi = "_4";
#else
        const string Abi = "_3";
#endif

        static void Require(bool ok, string reason)
        {
            if (!ok) throw new InvalidOperationException(reason);
        }

        static string Error(System.Exception ex)
        {
            string reason = ex is Autodesk.AutoCAD.Runtime.Exception ac
                ? ac.ErrorStatus.ToString() : ex.Message;
            return "CI22_ERROR " + (reason.Length > 200 ? reason.Substring(0, 200) : reason);
        }

        static Database ActiveDatabase()
        {
            var doc = Application.DocumentManager.MdiActiveDocument;
            Require(doc != null && ((string)Application.GetSystemVariable("ACADVER"))
                .StartsWith("24.1", StringComparison.Ordinal), "AUTOCAD_2022_REQUIRED");
            return doc.Database;
        }

        static void NoArgs(ResultBuffer args)
        {
            if (args != null)
                foreach (TypedValue unused in args) throw new InvalidOperationException("NO_ARGUMENTS_EXPECTED");
        }

        static BlockTableRecord ModelSpace(Transaction tx, Database db)
        {
            var table = (BlockTable)tx.GetObject(db.BlockTableId, OpenMode.ForRead);
            return (BlockTableRecord)tx.GetObject(table[BlockTableRecord.ModelSpace], OpenMode.ForRead);
        }

        static Entity ReadEntity(Transaction tx, ObjectId id, ObjectId owner)
        {
            Require(!id.IsNull && id.IsValid && !id.IsErased && !id.IsEffectivelyErased,
                    "INVALID_ENTITY");
            var entity = (Entity)tx.GetObject(id, OpenMode.ForRead);
            Require(entity.OwnerId == owner, "SOLID_PATH_OWNER_CHANGED");
            return entity;
        }

        // BlockTransform maps a definition to its parent, including base point,
        // extrusion, scale and rotation. Inner transforms multiply on the right.
        static BlockTableRecord Descend(Transaction tx, BlockReference insert, string path, ref Matrix3d world)
        {
            Require(insert.GetRXClass().Name == "AcDbBlockReference", "INSERT_TYPE " + path);
            var record = (BlockTableRecord)tx.GetObject(insert.BlockTableRecord, OpenMode.ForRead);
            string detail = " " + path + " NAME=" + record.Name;
            Require(!record.IsLayout, "LAYOUT_BLOCK" + detail);
            Require(!record.IsFromOverlayReference, "XREF_OVERLAY" + detail);
            // IsUnloaded describes an xref, not the validity of a local definition.
            if (record.IsFromExternalReference)
                throw new InvalidOperationException((record.IsUnloaded ? "XREF_UNLOADED" : "XREF") + detail);
            Require(!record.IsDependent, "XREF_DEPENDENT" + detail);
            // A static anonymous import can be inspected like any other local
            // instance. Never substitute a dynamic block's authoring definition.
            Require(!insert.IsDynamicBlock && !record.IsDynamicBlock, "DYNAMIC_BLOCK" + detail);
            Require(insert.AttributeCollection.Count == 0, "INSERT_ATTRIBUTES" + detail);
            Require(insert.ExtensionDictionary.IsNull, "INSERT_EXTENSION" + detail);
            var scale = insert.ScaleFactors;
            Require(scale.X > 0 && scale.X == scale.Y && scale.X == scale.Z,
                    "MIRRORED_OR_NONUNIFORM_INSERT" + detail);
            world = world * insert.BlockTransform;
            double determinant = world.GetDeterminant();
            Require(determinant > 1e-24 && determinant < 1e24 && world.IsUniscaledOrtho(),
                    "INVALID_INSERT_TRANSFORM" + detail);
            return record;
        }

        static bool ReferenceOnly(Entity entity)
        {
            if (!entity.ExtensionDictionary.IsNull) return false;
            switch (entity.GetRXClass().Name)
            {
                case "AcDbLine": return ((Line)entity).Thickness == 0;
                case "AcDbArc": return ((Arc)entity).Thickness == 0;
                case "AcDbCircle": return ((Circle)entity).Thickness == 0;
                case "AcDbPolyline": return ((Polyline)entity).Thickness == 0;
                case "AcDbPoint": return ((DBPoint)entity).Thickness == 0;
                case "AcDbText": return ((DBText)entity).Thickness == 0;
                // Constant definitions may exist without any attached ATTRIBs.
                case "AcDbAttributeDefinition":
                    var attribute = (AttributeDefinition)entity;
                    return attribute.Constant && attribute.Thickness == 0;
                case "AcDbMText": return true;
                default: return false;
            }
        }

        static double ValidateSolid(Solid3d solid)
        {
            Require(solid.GetRXClass().Name == "AcDb3dSolid" && !solid.IsNull, "INVALID_SOLID");
            double volume = solid.MassProperties.Volume;
            Require(volume > 0 && !double.IsInfinity(volume), "INVALID_SOLID_VOLUME");
            return volume;
        }

        static Extents3d Bounds(Solid3d solid, Matrix3d world)
        {
            var ext = solid.GeometricExtents;
            var lo = ext.MinPoint;
            var hi = ext.MaxPoint;
            Require(lo.X <= hi.X && lo.Y <= hi.Y && lo.Z <= hi.Z, "INVALID_EXTENTS");
            var result = new Extents3d();
            for (int i = 0; i < 8; i++)
            {
                var p = new Point3d((i & 1) == 0 ? lo.X : hi.X, (i & 2) == 0 ? lo.Y : hi.Y,
                                    (i & 4) == 0 ? lo.Z : hi.Z).TransformBy(world);
                Require(Math.Abs(p.X) <= Limit && Math.Abs(p.Y) <= Limit && Math.Abs(p.Z) <= Limit,
                        "COORDINATE_OUT_OF_RANGE");
                if (i == 0) result = new Extents3d(p, p);
                else result.AddPoint(p);
            }
            return result;
        }

#if COLLISION_R19A
        // Only a live database ID can establish that an enumerated object is
        // erased. Never silently drop invalid IDs or explicit selections.
        static bool ErasedInInventory(ObjectId id) =>
            !id.IsNull && id.IsValid && (id.IsErased || id.IsEffectivelyErased);
#endif

        sealed class Inventory
        {
            readonly HashSet<ObjectId> stack = new HashSet<ObjectId>();
            readonly List<TypedValue> rows = new List<TypedValue>();
            int nodes, roots, bodies, references;

            public void Visit(Transaction tx, BlockTableRecord record, string prefix, Matrix3d world,
                              int depth, List<ObjectId> selected = null)
            {
                Require(depth <= MaxDepth && stack.Add(record.ObjectId), "BLOCK_DEPTH_OR_CYCLE " + prefix);
                // Only the explicit LOCAL command can supply a root list. Every
                // child in each selected definition still has to be inspected.
                var entities = (System.Collections.IEnumerable)selected ?? record;
                foreach (ObjectId id in entities)
                {
#if COLLISION_R19A
                    if (selected == null && ErasedInInventory(id)) continue;
#endif
                    Require(++nodes <= 4096 && (depth != 0 || ++roots <= 256), "INVENTORY_BUDGET");
                    Entity entity = ReadEntity(tx, id, record.ObjectId);
                    string path = prefix + id.Handle.Value.ToString("X", CultureInfo.InvariantCulture);
                    if (entity is Solid3d solid)
                    {
                        Require(++bodies <= 256, "SOLID_BODY_BUDGET");
                        ValidateSolid(solid);
                        Extents3d bounds = Bounds(solid, world);
                        rows.Add(new TypedValue((int)LispDataType.ListBegin));
                        rows.Add(new TypedValue((int)LispDataType.Text, path));
                        rows.Add(new TypedValue((int)LispDataType.Point3d, bounds.MinPoint));
                        rows.Add(new TypedValue((int)LispDataType.Point3d, bounds.MaxPoint));
                        rows.Add(new TypedValue((int)LispDataType.ListEnd));
                    }
                    else if (entity is BlockReference insert)
                    {
                        Matrix3d child = world;
                        var definition = Descend(tx, insert, path, ref child);
                        Visit(tx, definition, path + "/", child, depth + 1);
                    }
                    else
                    {
                        Require(ReferenceOnly(entity), "UNSUPPORTED_ENTITY " + path + " " + entity.GetRXClass().Name);
                        Require(++references <= 256, "REFERENCE_BUDGET");
                    }
                }
                // A fully validated, reference-only branch is harmless. Lisp
                // verifies that every selected or moving root has a solid.
                stack.Remove(record.ObjectId);
            }

            public ResultBuffer Result()
            {
                rows.InsertRange(0, new[] {
                    new TypedValue((int)LispDataType.ListBegin),
                    new TypedValue((int)LispDataType.Text, "OK"),
                    new TypedValue((int)LispDataType.Int32, references)
                });
                rows.Add(new TypedValue((int)LispDataType.ListEnd));
                return new ResultBuffer(rows.ToArray());
            }
        }

        [LispFunction("C3D_CI22_SCAN" + Abi)]
        public static object Scan(ResultBuffer args)
        {
            try
            {
                NoArgs(args);
                return ReadScene(ActiveDatabase(), null);
            }
            catch (System.Exception ex) { return Error(ex); }
        }

        static ResultBuffer ReadScene(Database db, List<ObjectId> selected)
        {
            var inventory = new Inventory();
            using (var tx = db.TransactionManager.StartOpenCloseTransaction())
            {
                inventory.Visit(tx, ModelSpace(tx, db), "", Matrix3d.Identity, 0, selected);
                tx.Commit();
            }
            return inventory.Result();
        }

        static ObjectId ResolveHandle(Database db, string text)
        {
            long handle;
            Require(long.TryParse(text, NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out handle)
                    && handle > 0 && handle.ToString("X", CultureInfo.InvariantCulture) == text, "BAD_HANDLE");
            var id = db.GetObjectId(false, new Handle(handle), 0);
            Require(!id.IsNull && id.Handle.Value == handle, "SOLID_HANDLE_CHANGED");
            return id;
        }

        [LispFunction("C3D_CI22_SELECTED" + Abi)]
        public static object ScanSelected(ResultBuffer args)
        {
            try
            {
                Database db = ActiveDatabase();
                var roots = new List<ObjectId>();
                // Lisp passes one flat list of text handles. Some bridges
                // expose only the contents, others retain both list markers.
                bool wrapped = false, ended = false;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(!ended, "TRAILING_SELECTION_DATA");
                        if (arg.TypeCode == (int)LispDataType.ListBegin)
                        {
                            Require(!wrapped && roots.Count == 0, "INVALID_SELECTION_LIST");
                            wrapped = true;
                            continue;
                        }
                        if (arg.TypeCode == (int)LispDataType.ListEnd)
                        {
                            Require(wrapped, "UNEXPECTED_LIST_END");
                            ended = true;
                            continue;
                        }
                        Require(arg.TypeCode == (int)LispDataType.Text && roots.Count < 256,
                                "INVALID_SELECTION");
                        var id = ResolveHandle(db, arg.Value as string);
                        Require(!roots.Contains(id), "DUPLICATE_ROOT");
                        roots.Add(id);
                    }
                Require(wrapped == ended && roots.Count > 0, "EMPTY_OR_INCOMPLETE_SELECTION");
                return ReadScene(db, roots);
            }
            catch (System.Exception ex) { return Error(ex); }
        }

        // A pair request is two (path, delta) arguments. A delta is a flat
        // row-major list of 16 reals/integers representing a proper rigid move.
        static Matrix3d Delta(List<TypedValue> args, int start, bool requireIdentity)
        {
            Require(args[start].TypeCode == (int)LispDataType.ListBegin
                && args[start + 17].TypeCode == (int)LispDataType.ListEnd, "MATRIX_LIST_EXPECTED");
            var data = new double[16];
            for (int i = 0; i < 16; i++)
            {
                var value = args[start + 1 + i];
                Require(value.TypeCode == (int)LispDataType.Double || value.TypeCode == (int)LispDataType.Int16
                    || value.TypeCode == (int)LispDataType.Int32, "MATRIX_NUMBER_EXPECTED");
                data[i] = Convert.ToDouble(value.Value, CultureInfo.InvariantCulture);
                Require(Math.Abs(data[i]) <= Limit, "MATRIX_VALUE_OUT_OF_RANGE");
                if (requireIdentity)
                    Require(data[i] == (i % 5 == 0 ? 1 : 0), "INTERNAL_PAIR_MUST_BE_STATIC");
            }
            Require(data[12] == 0 && data[13] == 0 && data[14] == 0 && data[15] == 1,
                    "AFFINE_MATRIX_EXPECTED");
            var delta = new Matrix3d(data);
            Require(delta.IsUniscaledOrtho(new Tolerance(1e-8, 1e-8))
                && Math.Abs(delta.GetDeterminant() - 1) < 1e-8, "RIGID_MATRIX_EXPECTED");
            return delta;
        }

        static string[] Path(TypedValue arg)
        {
            string text = arg.Value as string;
            Require(arg.TypeCode == (int)LispDataType.Text && !string.IsNullOrEmpty(text)
                    && text.Length <= 17 * (MaxDepth + 1), "HANDLE_PATH_EXPECTED");
            var path = text.Split('/');
            Require(path.Length <= MaxDepth + 1, "HANDLE_PATH_TOO_DEEP");
            return path;
        }

        static Solid3d Resolve(Transaction tx, Database db, BlockTableRecord owner, string[] path,
                               Matrix3d delta, out Matrix3d transform, out Extents3d bounds, out double volume)
        {
            Matrix3d world = Matrix3d.Identity;
            for (int i = 0; i < path.Length; i++)
            {
                var id = ResolveHandle(db, path[i]);
                var entity = ReadEntity(tx, id, owner.ObjectId);
                Require(entity.Handle.Value == id.Handle.Value, "SOLID_HANDLE_CHANGED");
                if (i + 1 == path.Length)
                {
                    Require(entity is Solid3d, "SOLID_EXPECTED");
                    var solid = (Solid3d)entity;
                    transform = delta * world;
                    volume = ValidateSolid(solid) * transform.GetDeterminant();
                    Require(volume > 0 && !double.IsInfinity(volume), "INVALID_PLACED_VOLUME");
                    bounds = Bounds(solid, transform);
                    return solid;
                }
                Require(entity is BlockReference, "INSERT_EXPECTED");
                owner = Descend(tx, (BlockReference)entity, string.Join("/", path, 0, i + 1), ref world);
            }
            throw new InvalidOperationException("EMPTY_PATH");
        }

        static bool Identity(Matrix3d matrix)
        {
            double[] m = matrix.ToArray();
            for (int i = 0; i < 16; ++i)
                if (m[i] != (i % 5 == 0 ? 1 : 0)) return false;
            return true;
        }

        static double BoundsPadding(Point3d a, Point3d b, Point3d c, Point3d d)
        {
            double size = 1;
            foreach (double coord in new[] { a.X,a.Y,a.Z,b.X,b.Y,b.Z,c.X,c.Y,c.Z,d.X,d.Y,d.Z })
                size = Math.Max(size, Math.Abs(coord));
            return 2 * (1e-7 + 1e-12 * size);
        }

        // Only a positive proof can establish a hit without CheckInterference.
        // For solids A,B enclosed by boxes X,Y, their common volume is at least
        // |X intersect Y| - (|X|-|A|) - (|Y|-|B|). The deductions account for
        // every empty part of the boxes, including holes and concavities.
        // Overlapping extents alone never establish interference or separation.
        static bool VolumeProvesOverlap(Extents3d x, double va, Extents3d y, double vb)
        {
            var a = x.MinPoint;
            var b = x.MaxPoint;
            var c = y.MinPoint;
            var d = y.MaxPoint;
            // Expand subtracted volumes and shrink the intersection. Reserve
            // additional headroom for computed mass properties.
            double pad = BoundsPadding(a, b, c, d);
            double dx = Math.Min(b.X, d.X) - Math.Max(a.X, c.X) - pad;
            double dy = Math.Min(b.Y, d.Y) - Math.Max(a.Y, c.Y) - pad;
            double dz = Math.Min(b.Z, d.Z) - Math.Max(a.Z, c.Z) - pad;
            if (!(dx > 0 && dy > 0 && dz > 0)) return false;
            double vx = (b.X-a.X+pad) * (b.Y-a.Y+pad) * (b.Z-a.Z+pad);
            double vy = (d.X-c.X+pad) * (d.Y-c.Y+pad) * (d.Z-c.Z+pad);
            if (!(va > 0 && va <= vx && vb > 0 && vb <= vy)) return false;
            return dx * dy * dz > (vx - va) + (vy - vb) + 0.001 * (vx + vy);
        }

        enum PairMode { Strict, Preview, Proof }

        [LispFunction("C3D_CI22_PAIR" + Abi)]
        public static string Pair(ResultBuffer args) => CheckPair(args, PairMode.Strict);

#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
        // Only a live preview may decline to test a marginal candidate.
        // A hold leaves the previous safe pose in place. It establishes
        // neither penetration nor clearance for a static or final check.
        static bool NearlyFull(Point3d lo, Point3d hi, double volume)
        {
            double box = (hi.X - lo.X) * (hi.Y - lo.Y) * (hi.Z - lo.Z);
            return box > 0 && Math.Abs(box - volume) <= 0.001 * box;
        }

        static bool PreviewBoundary(Extents3d x, double va, Extents3d y, double vb)
        {
            var a = x.MinPoint;
            var b = x.MaxPoint;
            var c = y.MinPoint;
            var d = y.MaxPoint;
            double pad = BoundsPadding(a, b, c, d);
            double dx = Math.Min(b.X, d.X) - Math.Max(a.X, c.X);
            double dy = Math.Min(b.Y, d.Y) - Math.Max(a.Y, c.Y);
            double dz = Math.Min(b.Z, d.Z) - Math.Max(a.Z, c.Z);
            if (dx < -pad || dy < -pad || dz < -pad) return false;
            // Tangency within the positional error band, or a residual
            // overlap inside the mass-property allowance for two box fills.
            return dx <= pad || dy <= pad || dz <= pad ||
                   (NearlyFull(a, b, va) && NearlyFull(c, d, vb));
        }

        [LispFunction("C3D_CI22_PREVIEW" + Abi)]
        public static string Preview(ResultBuffer args) => CheckPair(args, PairMode.Preview);
#endif

#if COLLISION_R6 || COLLISION_R8 || COLLISION_R10
        // Diagnostic marker only. An inconclusive volume bound can never
        // establish clearance or grant permission to advance the mechanism.
        [LispFunction("C3D_CI22_PROOF" + Abi)]
        public static string Proof(ResultBuffer args) => CheckPair(args, PairMode.Proof);
#endif

#if COLLISION_R8 || COLLISION_R10
        // Limit cancellation in each computed span to well below the relative
        // volume tolerance. A far-away small shape can otherwise look full.
        static bool ResolvedSpan(double lo, double hi)
        {
            double span = hi - lo;
            return span > 0 && !double.IsInfinity(span) &&
                   Math.Max(Math.Abs(lo), Math.Abs(hi)) <= 1e5 * span;
        }

        static bool BoxFill(Extents3d bounds, double volume, bool placed)
        {
            var a = bounds.MinPoint;
            var b = bounds.MaxPoint;
            if (!ResolvedSpan(a.X, b.X) || !ResolvedSpan(a.Y, b.Y) || !ResolvedSpan(a.Z, b.Z))
                return false;
            double x = b.X - a.X, y = b.Y - a.Y, z = b.Z - a.Z;
            if (placed && (Math.Min(x, Math.Min(y, z)) < 1e-3 ||
                           Math.Max(x, Math.Max(y, z)) > 1e6))
                return false;
            double box = x * y * z;
            return box > 0 && !double.IsInfinity(box) && Math.Abs(box - volume) <= 1e-9 * box;
        }

        static bool BoxPlacement(Matrix3d world)
        {
            // Descend already requires a proper uniform transform. Restrict its
            // net scale to [0.001, 1000] and allow quarter-turn axis permutations.
            double det = world.GetDeterminant();
            if (!(det >= 1e-9 && det <= 1e9)) return false;
            double scale = Math.Pow(det, 1.0 / 3.0);
            double[] m = world.ToArray();
            for (int row = 0; row < 3; ++row)
            {
                int axes = 0;
                for (int col = 0; col < 3; ++col)
                {
                    double weight = Math.Abs(m[4 * row + col]) / scale;
                    if (weight <= 1e-12) continue;
                    if (!(Math.Abs(weight - 1) <= 1e-12)) return false;
                    ++axes;
                }
                if (axes != 1) return false;
            }
            return true;
        }

        // This is a dimensional-tolerance classification of ONE current leaf,
        // not a topological proof. Mass properties have numerical error and a
        // small void can fall below the fill tolerance. A BOX reply alone never
        // establishes collision or clearance. The caller independently checks
        // the count of solids per root and separation over the complete motion.
        [LispFunction("C3D_CI22_BOX" + Abi)]
        public static string Box(ResultBuffer args)
        {
            string stage = "INPUT", detail = "";
            try
            {
                string[] path = null;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(path == null, "BOX_ARGUMENTS");
                        path = Path(arg);
                        detail = " " + arg.Value;
                    }
                Require(path != null, "BOX_ARGUMENTS");
                Database db = ActiveDatabase();
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    stage = "RESOLVE_BOX";
                    var solid = Resolve(tx, db, ModelSpace(tx, db), path, Matrix3d.Identity,
                                        out Matrix3d world, out Extents3d bounds, out double volume);
                    bool box = BoxPlacement(world) && BoxFill(bounds, volume, true) &&
                        BoxFill(solid.GeometricExtents, volume / world.GetDeterminant(), false);
                    stage = "READ_COMMIT";
                    tx.Commit();
                    return box ? "BOX" : "UNPROVEN";
                }
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + detail; }
        }
#endif

#if COLLISION_R10
#if COLLISION_R14
        // A previously committed lever has an oblique WCS bounding box.
        // Read the definition in its own axes and verify the entire placement
        // independently of the Lisp model. Never rotate the resident solid.
        [LispFunction("C3D_CI22_LEVER" + Abi)]
        public static object Lever(ResultBuffer args)
        {
            string stage = "INPUT", detail = "";
            try
            {
                var values = new List<TypedValue>();
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(values.Count < 7, "LEVER_ARGUMENTS");
                        values.Add(arg);
                    }
                Require(values.Count >= 2 && values[1].TypeCode == (int)LispDataType.Double
                        && values[1].Value is double, "LEVER_ARGUMENTS");
                var path = Path(values[0]);
                double angle = (double)values[1].Value;
                // Two arguments are the strict home-fixture check. The optional
                // third argument is the desired pivot of a measured mechanism.
                bool profile = values.Count != 2;
                Point3d pivot = new Point3d(0, 0, 0);
                if (profile)
                {
                    if (values.Count == 3 && values[2].TypeCode == (int)LispDataType.Point3d)
                        pivot = (Point3d)values[2].Value;
                    else
                    {
                        Require(values.Count == 7 && values[2].TypeCode == (int)LispDataType.ListBegin
                            && values[6].TypeCode == (int)LispDataType.ListEnd, "LEVER_PIVOT");
                        for (int i = 3; i <= 5; i++)
                            Require(values[i].TypeCode == (int)LispDataType.Double, "LEVER_PIVOT_NUMBER");
                        pivot = new Point3d((double)values[3].Value, (double)values[4].Value,
                                            (double)values[5].Value);
                    }
                    Require(Math.Abs(pivot.X) <= 1e6 && Math.Abs(pivot.Y) <= 1e6 &&
                            Math.Abs(pivot.Z) <= 1e6, "LEVER_PIVOT_RANGE");
                }
                Require(path.Length == 2 && angle >= -1e-10 && angle <= Math.PI / 3,
                        "LEVER_PATH_OR_ANGLE");
                detail = " " + values[0].Value;
                Database db = ActiveDatabase();
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    stage = "RESOLVE_LEVER";
                    var solid = Resolve(tx, db, ModelSpace(tx, db), path, Matrix3d.Identity,
                                        out Matrix3d world, out _, out double volume);
                    var box = solid.GeometricExtents;
                    var lo = box.MinPoint;
                    var hi = box.MaxPoint;
                    bool match = BoxFill(box, volume / world.GetDeterminant(), true);
                    if (!profile) match &= Math.Abs(lo.X + 2) <= 1e-8 && Math.Abs(lo.Y + 2) <= 1e-8 &&
                        Math.Abs(lo.Z) <= 1e-8 && Math.Abs(hi.X - 20) <= 1e-8 &&
                        Math.Abs(hi.Y - 2) <= 1e-8 && Math.Abs(hi.Z - 10) <= 1e-8;
                    double c = Math.Cos(angle), s = Math.Sin(angle);
                    double[] expected = { c,-s,0,pivot.X, s,c,0,pivot.Y, 0,0,1,pivot.Z, 0,0,0,1 };
                    double[] actual = world.ToArray();
                    for (int i = 0; i < 16; i++)
                        match &= Math.Abs(actual[i] - expected[i]) <= 1e-10;
                    stage = "READ_COMMIT";
                    tx.Commit();
                    if (!match) return "UNPROVEN";
                    if (!profile) return "LEVER";
                    return new ResultBuffer(
                        new TypedValue((int)LispDataType.ListBegin),
                        new TypedValue((int)LispDataType.Text,"PROFILE"),
                        new TypedValue((int)LispDataType.Point3d,lo),
                        new TypedValue((int)LispDataType.Point3d,hi),
                        new TypedValue((int)LispDataType.ListEnd));
                }
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + detail; }
        }
#endif

        // A ramp is precisely a right triangular or trapezoidal prism formed
        // by removing a triangular wedge from the WCS bounds. Reconstruct
        // that prism independently and compare its complete boundary to the
        // native solid. No name, block metadata or mass-only approximation.
        sealed class RampShape
        {
            readonly Matrix3d world;
            readonly double[] lo, hi;
            readonly List<double[]> points = new List<double[]>(8);
            readonly HashSet<ulong> faces = new HashSet<ulong>();
            ulong edges;
            const double Epsilon = 1e-9;

            static double[] Coordinates(Point3d p) => new[] { p.X, p.Y, p.Z };

            internal RampShape(Matrix3d placement, Extents3d bounds)
            {
                world = placement;
                lo = Coordinates(bounds.MinPoint);
                hi = Coordinates(bounds.MaxPoint);
            }

            int Find(double[] p)
            {
                for (int i = 0; i < points.Count; i++)
                {
                    var q = points[i];
                    if (Math.Abs(p[0]-q[0]) <= Epsilon && Math.Abs(p[1]-q[1]) <= Epsilon &&
                        Math.Abs(p[2]-q[2]) <= Epsilon) return i;
                }
                return -1;
            }

            // With <=8 distinct vertices, each undirected edge occupies
            // one unique bit. A face is identified by its complete edge set.
            static ulong Bit(int a, int b) => 1UL << (8 * Math.Min(a,b) + Math.Max(a,b));

            ulong EdgeBit(Br.Edge edge)
            {
                using (var a = edge.Vertex1)
                using (var b = edge.Vertex2)
                {
                    int i = Find(Coordinates(a.Point.TransformBy(world)));
                    int j = Find(Coordinates(b.Point.TransformBy(world)));
                    return i < 0 || j < 0 || i == j ? 0 : Bit(i,j);
                }
            }

            bool ReadFace(Br.Face face)
            {
                using (var surface = face.Surface)
                    if (!(surface is Plane ||
                          (surface is ExternalBoundedSurface bounded && bounded.IsPlane) ||
                          (surface is ExternalSurface external && external.IsPlane))) return false;
                ulong ring = 0;
                int count = 0;
                foreach (Br.BoundaryLoop loop in face.Loops)
                using (loop)
                {
                    if (count != 0 || loop.LoopType != Br.LoopType.LoopExterior) return false;
                    foreach (Br.Edge edge in loop.Edges)
                    using (edge)
                    {
                        ulong bit = EdgeBit(edge);
                        if (++count > 4 || (edges & bit) == 0 || (ring & bit) != 0) return false;
                        ring |= bit;
                    }
                    if (count < 3) return false;
                }
                return count >= 3 && faces.Add(ring);
            }

            bool ReadTopology(Br.Brep brep)
            {
                int complexes = 0, shells = 0;
                foreach (Br.Complex part in brep.Complexes)
                using (part)
                    if (++complexes > 1) return false;
                foreach (Br.Shell shell in brep.Shells)
                using (shell)
                    if (++shells > 1 || shell.ShellType != Br.ShellType.ShellExterior) return false;
                if (complexes != 1 || shells != 1) return false;
                foreach (Br.Vertex vertex in brep.Vertices)
                using (vertex)
                {
                    double[] p = Coordinates(vertex.Point.TransformBy(world));
                    if (points.Count >= 8 || Find(p) >= 0) return false;
                    for (int i = 0; i < 3; i++)
                        if (!(p[i] >= lo[i]-Epsilon && p[i] <= hi[i]+Epsilon)) return false;
                    points.Add(p);
                }
                if (points.Count != 6 && points.Count != 8) return false;
                int sides = points.Count / 2, count = 0;
                foreach (Br.Edge edge in brep.Edges)
                using (edge)
                {
                    if (++count > 3*sides) return false;
                    using (var curve = edge.Curve)
                        if (!(curve is LineSegment3d || curve is Line3d ||
                              (curve is ExternalCurve3d ext && (ext.IsLineSegment || ext.IsLine)))) return false;
                    ulong bit = EdgeBit(edge);
                    if (bit == 0 || (edges & bit) != 0) return false;
                    edges |= bit;
                }
                if (count != 3*sides) return false;
                foreach (Br.Face face in brep.Faces)
                using (face)
                    if (faces.Count >= sides+2 || !ReadFace(face)) return false;
                return faces.Count == sides+2;
            }

            bool MatchPrism(int u, int v, int w, double[] n, double du, double dv, double volume)
            {
                double width = hi[u]-lo[u], height = hi[v]-lo[v];
                if (du > width+Epsilon || dv > height+Epsilon || Math.Min(du,dv) < 1e-6) return false;
                double expected = (width*height - 0.5*du*dv) * (hi[w]-lo[w]);
                if (!(expected > 0 && Math.Abs(expected-volume) <= 1e-9*expected)) return false;

                // The clipped corner is extreme in the outward direction.
                // Walk the retained profile, omitting the zero-length sides
                // where one or both wedge legs span the corresponding axis.
                int su = Math.Sign(n[u]), sv = Math.Sign(n[v]);
                double cu = su > 0 ? hi[u] : lo[u], cv = sv > 0 ? hi[v] : lo[v];
                var bottom = new List<int>();
                var top = new List<int>();
                void Add(double x, double y)
                {
                    var p = new double[3];
                    p[u] = cu-su*x;
                    p[v] = cv-sv*y;
                    p[w] = lo[w];
                    bottom.Add(Find(p));
                    p[w] = hi[w];
                    top.Add(Find(p));
                }
                Add(du,0);
                if (width-du > Epsilon) Add(width,0);
                Add(width,height);
                if (height-dv > Epsilon) Add(0,height);
                Add(0,dv);
                int count = bottom.Count;
                var matched = new HashSet<int>(bottom);
                matched.UnionWith(top);
                if (2*count != points.Count || matched.Contains(-1) || matched.Count != points.Count) return false;
                ulong capA = 0, capB = 0, all = 0;
                for (int i = 0; i < count; i++)
                {
                    int j = (i+1)%count;
                    ulong a = Bit(bottom[i],bottom[j]), b = Bit(top[i],top[j]);
                    ulong wall = a | b | Bit(bottom[i],top[i]) | Bit(bottom[j],top[j]);
                    if (!faces.Contains(wall)) return false;
                    capA |= a;
                    capB |= b;
                    all |= wall;
                }
                return all == edges && faces.Contains(capA) && faces.Contains(capB);
            }

            internal bool Verify(Solid3d solid, double volume, out Point3d normal, out Point3d origin)
            {
                normal = origin = default(Point3d);
                if (!BoxPlacement(world)) return false;
                for (int i = 0; i < 3; i++)
                    if (!ResolvedSpan(lo[i], hi[i]) || hi[i]-lo[i] < 1e-3 || hi[i]-lo[i] > 1e6)
                        return false;
                using (var brep = new Br.Brep(solid))
                    if (!ReadTopology(brep)) return false;

                // Either inclined cap edge identifies the same cut. Orient
                // its perpendicular so all vertices lie on its inner side.
                for (int i = 0; i < points.Count; ++i)
                for (int j = i+1; j < points.Count; ++j)
                {
                    if ((edges & Bit(i,j)) == 0) continue;
                    var p = points[i];
                    var q = points[j];
                    int u = -1, v = -1;
                    for (int k = 0; k < 3; ++k)
                    {
                        if (Math.Abs(p[k]-q[k]) <= Epsilon) continue;
                        if (u < 0) u = k;
                        else if (v < 0) v = k;
                        else return false;
                    }
                    if (v < 0) continue;
                    double du = q[u]-p[u], dv = q[v]-p[v];
                    double length = Math.Sqrt(du*du+dv*dv);
                    var n = new double[3];
                    n[u] = dv/length;
                    n[v] = -du/length;
                    if (Math.Min(Math.Abs(n[u]),Math.Abs(n[v])) < 1e-6) return false;
                    bool positive = false, negative = false;
                    foreach (var r in points)
                    {
                        double d = (r[u]-p[u])*n[u] + (r[v]-p[v])*n[v];
                        positive |= d > Epsilon;
                        negative |= d < -Epsilon;
                    }
                    if (positive == negative) return false;
                    if (positive) { n[u] = -n[u]; n[v] = -n[v]; }
                    if (!MatchPrism(u, v, 3-u-v, n, Math.Abs(du), Math.Abs(dv), volume)) return false;
                    normal = new Point3d(n[0],n[1],n[2]);
                    origin = new Point3d(p[0],p[1],p[2]);
                    return true;
                }
                return false;
            }
        }

        [LispFunction("C3D_CI22_RAMP" + Abi)]
        public static object Ramp(ResultBuffer args)
        {
            string stage = "INPUT", detail = "";
            try
            {
                string[] path = null;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(path == null, "RAMP_ARGUMENTS");
                        path = Path(arg);
                        detail = " " + arg.Value;
                    }
                Require(path != null, "RAMP_ARGUMENTS");
                Database db = ActiveDatabase();
                Point3d normal, point;
                bool verified;
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    stage = "RESOLVE_RAMP";
                    var solid = Resolve(tx, db, ModelSpace(tx,db), path, Matrix3d.Identity,
                                        out Matrix3d world, out Extents3d bounds, out double volume);
                    stage = "RAMP_TOPOLOGY";
                    verified = new RampShape(world,bounds).Verify(solid,volume,out normal,out point);
                    stage = "READ_COMMIT";
                    tx.Commit();
                }
                if (!verified) return "UNPROVEN";
                return new ResultBuffer(
                    new TypedValue((int)LispDataType.ListBegin),
                    new TypedValue((int)LispDataType.Text,"RAMP"),
                    new TypedValue((int)LispDataType.Point3d,normal),
                    new TypedValue((int)LispDataType.Point3d,point),
                    new TypedValue((int)LispDataType.ListEnd));
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + detail; }
        }
#endif

        static string CheckPair(ResultBuffer args, PairMode mode)
        {
            string stage = "INPUT", pair = "";
            try
            {
                var values = new List<TypedValue>(38);
                if (args != null)
                    foreach (TypedValue value in args)
                    {
                        Require(values.Count < 38, "PAIR_ARGUMENTS");
                        values.Add(value);
                    }
                Require(values.Count == 38, "PAIR_ARGUMENTS");
                var a = Path(values[0]);
                var b = Path(values[19]);
                pair = " " + values[0].Value + " + " + values[19].Value;
                Require((string)values[0].Value != (string)values[19].Value, "SAME_INSTANCE");
                bool sameRoot = a[0] == b[0];
                var deltaA = Delta(values, 1, sameRoot);
                var deltaB = Delta(values, 20, sameRoot);
                Database db = ActiveDatabase();
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    var model = ModelSpace(tx, db);
                    Matrix3d ma, mb;
                    Extents3d ba, bb;
                    double va, vb;
                    stage = "RESOLVE_A";
                    var sourceA = Resolve(tx, db, model, a, deltaA, out ma, out ba, out va);
                    stage = "RESOLVE_B";
                    var sourceB = Resolve(tx, db, model, b, deltaB, out mb, out bb, out vb);
                    // Freshly resolved WCS bounds and scaled mass are all the
                    // diagnostic needs. Always finish it before cloning solids.
                    bool proven = VolumeProvesOverlap(ba, va, bb, vb);
                    if (proven || mode == PairMode.Proof)
                    {
                        stage = "READ_COMMIT";
                        tx.Commit();
                        return proven ? "YES_VOLUME" : "UNPROVEN";
                    }
#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
                    if (mode == PairMode.Preview && PreviewBoundary(ba, va, bb, vb))
                    {
                        stage = "READ_COMMIT";
                        tx.Commit();
                        return "BOUND_TOUCH";
                    }
#endif
                    string result;
                    stage = "CLONE";
                    using (var left = (Solid3d)sourceA.Clone())
                    using (var right = (Solid3d)sourceB.Clone())
                    {
                        Require(left.ObjectId.IsNull && right.ObjectId.IsNull, "CLONE_MUST_BE_TRANSIENT");
                        stage = "TRANSFORM_A";
                        if (!Identity(ma)) left.TransformBy(ma);
                        stage = "TRANSFORM_B";
                        if (!Identity(mb)) right.TransformBy(mb);
                        stage = "CHECK_INTERFERENCE";
#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
                        try
                        {
                            result = left.CheckInterference(right) ? "YES" : "NO";
                        }
                        catch (Autodesk.AutoCAD.Runtime.Exception ex) when
                            (mode == PairMode.Preview && ex.ErrorStatus == ErrorStatus.GeneralModelingFailure)
                        {
                            // Do not swallow errors from resolving, transforming,
                            // releasing either clone, or closing the transaction.
                            result = "BOUND_MODEL";
                        }
#else
                        result = left.CheckInterference(right) ? "YES" : "NO";
#endif
                        stage = "DISPOSE";
                    }
                    stage = "READ_COMMIT";
                    tx.Commit();
                    return result;
                }
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + pair; }
        }

        [LispFunction("C3D_CI22_TEST" + Abi)]
        public static string Test(ResultBuffer args)
        {
            try
            {
                NoArgs(args);
                ActiveDatabase();
                using (var left = new Solid3d())
                using (var right = new Solid3d())
                {
                    left.CreateBox(2, 2, 2);
                    right.CreateBox(2, 2, 2);
                    right.TransformBy(Matrix3d.Displacement(new Vector3d(5, 0, 0)));
                    Require(!left.CheckInterference(right), "TEST_DISJOINT");
                    right.TransformBy(Matrix3d.Displacement(new Vector3d(-4, 0.25, 0.5)));
                    Require(left.CheckInterference(right), "TEST_OVERLAP");
                }
                using (var cube = new Solid3d())
                {
                    cube.CreateBox(10, 10, 10);
                    var origin = Bounds(cube, Matrix3d.Identity);
                    var overlap = Bounds(cube, Matrix3d.Displacement(new Vector3d(8, 0, 0)));
                    var contact = Bounds(cube, Matrix3d.Displacement(new Vector3d(10, 0, 0)));
                    double volume = ValidateSolid(cube);
                    Require(VolumeProvesOverlap(origin, volume, overlap, volume), "TEST_VOLUME_OVERLAP");
                    Require(!VolumeProvesOverlap(origin, volume, contact, volume), "TEST_VOLUME_CONTACT");
                    Require(!VolumeProvesOverlap(origin, volume / 2, overlap, volume / 2), "TEST_VOLUME_VOID");
#if COLLISION_R8 || COLLISION_R10
                    Require(BoxPlacement(Matrix3d.Identity) && BoxFill(origin, volume, true), "TEST_BOX");
                    Require(!BoxFill(origin, volume * 0.999999, true), "TEST_BOX_VOID");
#endif
#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
                    var thin = Bounds(cube, Matrix3d.Displacement(new Vector3d(9.99, 0, 0)));
                    Require(PreviewBoundary(origin, volume, contact, volume), "TEST_PREVIEW_CONTACT");
                    Require(!VolumeProvesOverlap(origin, volume, thin, volume)
                        && PreviewBoundary(origin, volume, thin, volume), "TEST_PREVIEW_THIN");
                    Require(!PreviewBoundary(origin, volume / 2, overlap, volume / 2), "TEST_PREVIEW_VOID");
#endif
                }
                return "PASS";
            }
            catch (System.Exception ex) { return Error(ex); }
        }
    }
}
