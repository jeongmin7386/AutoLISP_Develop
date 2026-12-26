#if COLLISION_R19
using System;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;

namespace C3DMove
{
    public static partial class Collision2022
    {
        const string BuilderPrefix = "C3DEX18_";

        static double BuilderNumber(TypedValue arg)
        {
            if (arg.TypeCode == (int)LispDataType.Double && arg.Value is double x && Math.Abs(x) <= Limit)
                return x;
            if (arg.TypeCode == (int)LispDataType.Int16 && arg.Value is short s) return s;
            if (arg.TypeCode == (int)LispDataType.Int32 && arg.Value is int i) return i;
            throw new InvalidOperationException("BUILDER_NUMBER");
        }

        // h is the vertical support of the unoffset cam for a flat follower.
        // The contact's X coordinate is dh/d(angle), measured per radian.
        // Undo the cam rotation to obtain the contact in definition space.
        static Point3d BuilderContact(double[] p, int degrees)
        {
            double h = p[0], dh = 0, fallStart = p[2] + p[3];
            if (degrees < p[2] || (degrees >= fallStart && degrees < fallStart + p[4]))
            {
                bool rising = degrees < p[2];
                double span = rising ? p[2] : p[4];
                double phase = Math.PI * (rising ? degrees : degrees - fallStart) / span;
                double sign = rising ? 1 : -1;
                h += .5 * p[1] * (1 - sign * Math.Cos(phase));
                dh = sign * .5 * p[1] * (180 / span) * Math.Sin(phase);
            }
            else if (degrees < fallStart) h += p[1];
            double a = degrees * Math.PI / 180;
            double c = Math.Cos(a), s = Math.Sin(a);
            return new Point3d(c*dh + s*h, c*h - s*dh, 0);
        }

        static Point3d[] BuilderRing(string kind, double[] p, out double home)
        {
            Require(kind == "ELLIPSE" || kind == "TRILOBE" || kind == "CUSTOM", "BUILDER_KIND");
            Require(p[5] == 0 || p[5] == 3, "BUILDER_ROLLER");
            if (kind == "CUSTOM")
            {
                Require(p[0] >= 3 && p[1] >= .01 && p[0]+p[1] <= 17, "BUILDER_DIMENSIONS");
                Require(p[2] > 0 && p[3] >= 0 && p[4] > 0 && p[2]+p[3]+p[4] <= 360 &&
                        p[2] == Math.Truncate(p[2]) && p[3] == Math.Truncate(p[3]) &&
                        p[4] == Math.Truncate(p[4]), "BUILDER_TIMING");
                // For a transition spanning d degrees h+h'' has minimum
                // base + lift/2 - lift/2 * |(180/d)^2 - 1|. The two dwells
                // have curvature radii base and base+lift, both positive.
                foreach (double d in new[] { p[2], p[4] })
                {
                    double k = 180 / d;
                    Require(p[0]+.5*p[1]*(1-Math.Abs(k*k-1)) > .001, "BUILDER_CURVATURE");
                }
            }
            home = (kind == "ELLIPSE" ? 9 : kind == "TRILOBE" ? 10.9 : p[0]) + p[5];
            var ring = new Point3d[360];
            for (int i = 0; i < ring.Length; i++)
            {
                // The support function traces a clockwise path. Reverse it
                // so the closed polyline is CCW for all three constructions.
                if (kind == "CUSTOM") ring[i] = BuilderContact(p, 359-i);
                else
                {
                    double t = i*Math.PI/180;
                    double r = 12 - 1.1*Math.Cos(3*(t-Math.PI/2));
                    ring[i] = new Point3d((kind == "ELLIPSE" ? 14 : r)*Math.Cos(t),
                                          (kind == "ELLIPSE" ? 9 : r)*Math.Sin(t),0);
                }
            }
            for (int i = 0; i < ring.Length; i++)
            {
                var a = ring[i];
                var b = ring[(i+1)%ring.Length];
                var c = ring[(i+2)%ring.Length];
                Require((b.X-a.X)*(c.Y-b.Y) > (b.Y-a.Y)*(c.X-b.X) &&
                        a.Y <= home-p[5]+1e-9, "BUILDER_PROFILE");
            }
            return ring;
        }

        static void BuilderCam(Transaction tx, Database db, BlockTableRecord owner, ObjectId layer,
                               Color color, Point3d[] ring)
        {
            using (var body = new Solid3d())
            using (var line = new Polyline(ring.Length))
            using (var curves = new DBObjectCollection())
            {
                for (int i = 0; i < ring.Length; i++)
                    line.AddVertexAt(i,new Point2d(ring[i].X,ring[i].Y),0,0,0);
                line.Closed = true;
                curves.Add(line);
                using (var regions = Region.CreateFromCurves(curves))
                {
                    try
                    {
                        Require(regions.Count == 1 && regions[0] is Region, "BUILDER_REGION");
                        body.Extrude((Region)regions[0],10,0);
                    }
                    finally
                    {
                        foreach (DBObject item in regions) (item as IDisposable)?.Dispose();
                    }
                }
                // A region with reversed normal extrudes downwards.
                if (Math.Abs(body.GeometricExtents.MinPoint.Z + 10) <= 1e-8)
                    body.TransformBy(Matrix3d.Displacement(new Vector3d(0,0,10)));
                SampleAppend(tx,db,owner,body,layer,color);
                Require(VerifyPrism(body,Matrix3d.Identity,out Point3d[] actual,out double low,out double high) &&
                        actual.Length == ring.Length && Math.Abs(low) <= 1e-8 && Math.Abs(high-10) <= 1e-8,
                        "BUILDER_PRISM_UNPROVEN");
                int first = Array.FindIndex(actual,p => SamplePoint(p,ring[0]));
                Require(first >= 0, "BUILDER_PRISM_MISMATCH");
                for (int i = 0; i < ring.Length; i++)
                    Require(SamplePoint(actual[(first+i)%ring.Length],ring[i]), "BUILDER_PRISM_MISMATCH");
            }
        }

        static void BuilderPart(Transaction tx, Database db, BlockTable table, BlockTableRecord model,
                                ObjectId layer, Color color, double y, double radius, Point3d[] ring,
                                double halfWidth = 16)
        {
            string name = ring != null ? "CAM" : radius == 0 ? "FLAT" : "ROLLER";
            using (var definition = new BlockTableRecord {
                Name = BuilderPrefix + name, Origin = new Point3d(0,0,0), Units = UnitsValue.Millimeters })
            {
                var id = table.Add(definition);
                tx.AddNewlyCreatedDBObject(definition,true);
                if (ring != null) BuilderCam(tx,db,definition,layer,color,ring);
                else if (radius == 0) SampleSolid(tx,db,definition,layer,color,-halfWidth,0,2*halfWidth,0);
                else SampleSolid(tx,db,definition,layer,color,-radius,-radius,2*radius,radius);
                using (var insert = new BlockReference(new Point3d(0,y,0),id))
                {
                    SampleAppend(tx,db,model,insert,layer,color);
                    var m = insert.BlockTransform;
                    Require(SamplePoint(new Point3d(0,0,0).TransformBy(m),new Point3d(0,y,0)) &&
                            SamplePoint(new Point3d(1,0,0).TransformBy(m),new Point3d(1,y,0)) &&
                            SamplePoint(new Point3d(0,1,0).TransformBy(m),new Point3d(0,y+1,0)) &&
                            SamplePoint(new Point3d(0,0,1).TransformBy(m),new Point3d(0,y,1)),
                            "BUILDER_INSERT_TRANSFORM");
                }
            }
        }

        static Database BuilderDatabase()
        {
            Database db = ActiveDatabase();
            Require(db == HostApplicationServices.WorkingDatabase && db.TileMode && !db.IsPartiallyOpened &&
                    Convert.ToInt32(Application.GetSystemVariable("CVPORT")) > 1 &&
                    Convert.ToInt32(Application.GetSystemVariable("BLOCKEDITOR")) == 0 &&
                    string.IsNullOrEmpty((string)Application.GetSystemVariable("REFEDITNAME")),
                    "BUILDER_MODEL_TAB_REQUIRED");
            Require(db.Insunits == UnitsValue.Millimeters, "BUILDER_INSUNITS_4_REQUIRED");
            return db;
        }

#if COLLISION_R19A
        // PREFLIGHT and BUILDER inspect the same drawing state independently.
        // Only the same non-solid entities already ignored by SCAN can stay.
        // Reserve three of its 256 top-level slots for the new mechanism.
        static string BuilderGuard(Transaction tx, Database db, ref string stage)
        {
            var blocks = (BlockTable)tx.GetObject(db.BlockTableId,OpenMode.ForRead);
            Require(blocks[BlockTableRecord.ModelSpace] == db.CurrentSpaceId,"BUILDER_MODEL_TAB_REQUIRED");
            var model = (BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForRead);
            int count = 0;
            foreach (ObjectId id in model)
            {
                if (ErasedInInventory(id)) continue;
                var entity = ReadEntity(tx,id,model.ObjectId);
                if (!ReferenceOnly(entity))
                {
                    var type = entity.GetRXClass();
                    string name = string.IsNullOrEmpty(type.DxfName) ? type.Name : type.DxfName;
                    throw new InvalidOperationException("BUILDER_MODEL_NOT_EMPTY TYPE=" + name +
                        " HANDLE=" + entity.Handle + " LAYER=" + entity.Layer);
                }
                Require(++count <= 253, "BUILDER_REFERENCE_BUDGET LIMIT=253");
            }
            foreach (string suffix in new[] { "CAM","FLAT","ROLLER" })
                Require(!blocks.Has(BuilderPrefix + suffix),"BUILDER_BLOCK_EXISTS " + suffix);
            stage = "BUILDER_LAYERS";
            var layers = (LayerTable)tx.GetObject(db.LayerTableId,OpenMode.ForRead);
            foreach (string name in new[] { "C3D_MOVE","C3D_FOLLOW","C3D_STOP" })
            {
                if (!layers.Has(name)) continue;
                var layer = (LayerTableRecord)tx.GetObject(layers[name],OpenMode.ForRead);
                // PROFILEPREP checks the actual layer spelling on each role.
                Require(layer.Name == name && !layer.IsOff && !layer.IsLocked && !layer.IsFrozen &&
                        !layer.IsDependent, "SAMPLE_LAYER_UNAVAILABLE " + name);
            }
            stage = "BUILDER_CONTEXT";
            return count == 0 ? "EMPTY" : "REFS " + count.ToString(System.Globalization.CultureInfo.InvariantCulture);
        }

        [LispFunction("C3D_CI22_PREFLIGHT" + Abi)]
        public static string Preflight(ResultBuffer args)
        {
            string stage = "INPUT";
            try
            {
                NoArgs(args);
                stage = "BUILDER_CONTEXT";
                Database db = BuilderDatabase();
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    string token = BuilderGuard(tx,db,ref stage);
                    stage = "READ_COMMIT";
                    tx.Commit();
                    return token;
                }
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage; }
        }
#endif

        [LispFunction("C3D_CI22_BUILDER" + Abi)]
        public static string Builder(ResultBuffer args)
        {
            string stage = "INPUT";
            try
            {
                string kind = null;
#if COLLISION_R19A
                string consent = null;
#endif
                int count = 0;
                var p = new double[6]; // base, lift, rise, high dwell, fall, roller radius
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        if (count == 0)
                        {
                            Require(arg.TypeCode == (int)LispDataType.Text, "BUILDER_ARGUMENTS");
                            kind = arg.Value as string;
                        }
#if COLLISION_R19A
                        else if (count == p.Length+1)
                        {
                            Require(arg.TypeCode == (int)LispDataType.Text && arg.Value is string,
                                    "BUILDER_ARGUMENTS");
                            consent = (string)arg.Value;
                        }
#endif
                        else
                        {
                            Require(count <= p.Length, "BUILDER_ARGUMENTS");
                            p[count-1] = BuilderNumber(arg);
                        }
                        ++count;
                    }
#if COLLISION_R19A
                Require(count == p.Length+1 || count == p.Length+2, "BUILDER_ARGUMENTS");
#else
                Require(count == p.Length+1, "BUILDER_ARGUMENTS");
#endif
                var ring = BuilderRing(kind,p,out double home);
                stage = "BUILDER_CONTEXT";
                Database db = BuilderDatabase();
                using (var tx = db.TransactionManager.StartTransaction())
                {
#if COLLISION_R19A
                    string token = BuilderGuard(tx,db,ref stage);
                    Require(token == "EMPTY" ? consent == null : consent == token,
                            "BUILDER_REFERENCE_CONSENT EXPECTED=" + token);
#endif
                    var blocks = (BlockTable)tx.GetObject(db.BlockTableId,OpenMode.ForWrite);
                    Require(blocks[BlockTableRecord.ModelSpace] == db.CurrentSpaceId, "BUILDER_MODEL_TAB_REQUIRED");
                    var model = (BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForWrite);
#if !COLLISION_R19A
                    foreach (ObjectId entity in model)
                        throw new InvalidOperationException("BUILDER_MODEL_NOT_EMPTY");
                    foreach (string suffix in new[] { "CAM","FLAT","ROLLER" })
                        Require(!blocks.Has(BuilderPrefix + suffix), "BUILDER_BLOCK_EXISTS " + suffix);
#endif
                    stage = "BUILDER_LAYERS";
                    var layers = (LayerTable)tx.GetObject(db.LayerTableId,OpenMode.ForWrite);
                    var cyan = Color.FromRgb(26,184,226);
                    var green = Color.FromRgb(65,192,103);
                    var orange = Color.FromRgb(248,119,53);
                    var cam = SampleLayer(tx,layers,"C3D_MOVE",cyan);
                    var follower = SampleLayer(tx,layers,"C3D_FOLLOW",green);
                    var seat = SampleLayer(tx,layers,"C3D_STOP",orange);
                    stage = "BUILDER_CAM";
                    BuilderPart(tx,db,blocks,model,cam,cyan,0,0,ring);
                    stage = "BUILDER_FOLLOWER";
                    // PROFILEPREP checks both sides of the full sweep, including
                    // user profiles whose peak radius exceeds the example plate.
                    double halfWidth = kind == "CUSTOM" ? Math.Max(16,p[0]+p[1]+1) : 16;
                    BuilderPart(tx,db,blocks,model,follower,green,home,p[5],null,halfWidth);
                    stage = "BUILDER_SEAT";
                    SampleSolid(tx,db,model,seat,orange,-10,25,20,0,2);
                    stage = "BUILDER_COMMIT";
                    tx.Commit();
                }
                return "BUILT";
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage; }
        }
    }
}
#endif
