#if COLLISION_R19
using System;
using System.Linq;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static ResultBuffer BuilderArgs(string kind = "CUSTOM", double roller = 0, double b = 10,
                                    double lift = 4, double rise = 140, double dwell = 40, double fall = 140)
    {
        var args = new ResultBuffer(new TypedValue((int)LispDataType.Text,kind));
        foreach (double field in new[] { b,lift,rise,dwell,fall,roller })
            args.Add(new TypedValue((int)LispDataType.Double,field));
        return args;
    }

    static Solid3d BuilderBlock(int index, string name, string layer, int rgb, double home)
    {
        var reference = (BlockReference)db.Objects[root.Ids[index].Value];
        CheckLayer(reference,layer,rgb);
        Check(SamePoint(new Point3d(0,0,0).TransformBy(reference.BlockTransform),new Point3d(0,home,0)),
              "incorrect insertion point");
        var def = (BlockTableRecord)db.Objects[reference.BlockTableRecord.Value];
        Check(def.Name == "C3DEX18_"+name && def.Units == UnitsValue.Millimeters &&
              def.Ids.Count == 1 && SamePoint(def.Origin,new Point3d(0,0,0)), "wrong definition");
        var solid = (Solid3d)db.Objects[def.Ids[0].Value];
        CheckLayer(solid,layer,rgb);
        return solid;
    }

    static Point3d[] BuiltRing()
    {
        var body = BuilderBlock(0,"CAM","C3D_MOVE",0x1AB8E2,0);
        var mesh = Brep.Attach(body);
        Check(mesh.Reads == 1 && mesh.Closes == 1, "new cam was not checked and released");
        Check(mesh.Vertices.Count == 720 && mesh.Faces.Count == 362 && mesh.Edges.Count == 1080,
              "wrong prism topology");
        var vertices = mesh.Vertices.Select(v => v.Point).ToArray();
        for (int i=0; i<360; i++)
            Check(vertices[i].Z == 0 && SamePoint(vertices[i+360],new Point3d(vertices[i].X,vertices[i].Y,10)),
                  "wrong +Z extrusion");
        return vertices.Take(360).ToArray();
    }

    static void BuilderHeight(Point3d[] ring, double radius, double degrees, double expected)
    {
        var packet = new ResultBuffer(new TypedValue((int)LispDataType.ListBegin));
        foreach (var p in ring) packet.Add(new TypedValue((int)LispDataType.Point3d,p));
        packet.Add(new TypedValue((int)LispDataType.ListEnd));
        packet.Add(new TypedValue((int)LispDataType.Double,radius));
        packet.Add(new TypedValue((int)LispDataType.Double,degrees*Math.PI/180));
        var result = Collision2022.Track(packet);
        Check(result is ResultBuffer row && (string)row[1].Value == "TRACK" &&
              Math.Abs((double)row[2].Value-expected) < 1e-8, "contact at "+degrees+" degrees: "+result);
    }

    static void CasesBuilder()
    {
        foreach (string kind in new[] { "ELLIPSE","TRILOBE","CUSTOM" })
        foreach (double radius in new[] { 0.0,3.0 })
            Run("BUILDER "+kind+" r="+radius+" full scene", () => {
                BlankModel();
                var args = kind == "CUSTOM" ? BuilderArgs(kind,radius) : BuilderArgs(kind,radius,0,0,0,0,0);
                args[6] = new TypedValue((int)LispDataType.Int16,(short)radius);
                var result = Collision2022.Builder(args);
                Check(result == "BUILT",result);
                Check(db.Commits == 1 && db.Closed == 1 && root.Ids.Count == 3, "not a single transaction");
                var ring = BuiltRing();
                double home = (kind == "ELLIPSE" ? 9 : kind == "TRILOBE" ? 10.9 : 10) + radius;
                BuilderHeight(ring,radius,0,home);
                BuilderHeight(ring,radius,kind == "ELLIPSE" ? 90 : kind == "TRILOBE" ? 60 : 140,
                              (kind == "TRILOBE" ? 13.1 : 14) + radius);
                if (radius == 0)
                {
                    var plate = BuilderBlock(1,"FLAT","C3D_FOLLOW",0x41C067,home);
                    Check(SamePoint(plate.GeometricExtents.MinPoint,new Point3d(-16,0,0)) &&
                          SamePoint(plate.GeometricExtents.MaxPoint,new Point3d(16,4,10)), "flat follower");
                }
                else CheckPart(1,"C3DEX18_ROLLER","C3D_FOLLOW",0x41C067,home,3);
                var stop = (Solid3d)db.Objects[root.Ids[2].Value];
                CheckLayer(stop,"C3D_STOP",0xF87735);
                Check(SamePoint(stop.GeometricExtents.MinPoint,new Point3d(-10,25,0)) &&
                      SamePoint(stop.GeometricExtents.MaxPoint,new Point3d(10,27,10)), "seat");
                Rows(Collision2022.Scan(null),0,3);
                FailClosed(Collision2022.Builder(args));
                Check(root.Ids.Count == 3 && Solid3d.Created == 3 && Solid3d.Kernel == 0, "repeat write");
            });

        Run("BUILDER custom asymmetric profile follows every integer-degree support", () => {
            BlankModel();
            var args = BuilderArgs("CUSTOM",0,11.5,5.5,160,30,130);
            args[3] = new TypedValue((int)LispDataType.Int32,160);
            var result = Collision2022.Builder(args);
            Check(result == "BUILT",result);
            var points = BuiltRing();
            var wide = BuilderBlock(1,"FLAT","C3D_FOLLOW",0x41C067,11.5).GeometricExtents;
            double outer = points.Max(p => Math.Sqrt(p.X*p.X+p.Y*p.Y));
            Check(wide.MinPoint.X < -outer && wide.MaxPoint.X > outer, "full sweep must fit plate");
            // Project the complete polygon for each angle rather than
            // assuming the nearest sample is the actual contact vertex.
            for (int i=0; i<360; i++)
            {
                double u = i < 160 ? i/160.0 : i < 190 ? 1 : i < 320 ? (320-i)/130.0 : 0;
                double h = 11.5 + 5.5*Math.Pow(Math.Sin(.5*Math.PI*u),2);
                double a = i*Math.PI/180;
                double support = points.Max(p => p.X*Math.Sin(a) + p.Y*Math.Cos(a));
                Check(Math.Abs(h-support) < 1e-9, "follower height at "+i);
            }
        });
        Run("BUILDER rejects unsupported profiles before database access", () => {
            BlankModel();
            foreach (var args in new[] { null, new ResultBuffer(), BuilderArgs("ellipse"), BuilderArgs("OTHER"),
                BuilderArgs(roller:1), BuilderArgs("TRILOBE",double.NaN), BuilderArgs(b:2.99),
                BuilderArgs(lift:.009), BuilderArgs(b:13.1), BuilderArgs(rise:0), BuilderArgs(fall:0),
                BuilderArgs(rise:140.1), BuilderArgs(dwell:.5), BuilderArgs(fall:140.01),
                BuilderArgs(dwell:-1), BuilderArgs(dwell:81), BuilderArgs(rise:60), BuilderArgs(fall:60),
                BuilderArgs(b:double.PositiveInfinity) })
                FailClosed(Collision2022.Builder(args));
            var invalid = BuilderArgs();
            invalid.Add(new TypedValue((int)LispDataType.Int32,1));
            FailClosed(Collision2022.Builder(invalid));
            invalid = BuilderArgs();
            invalid[2] = new TypedValue((int)LispDataType.Text,"4");
            FailClosed(Collision2022.Builder(invalid));
            Check(db.Read.Count == 0 && db.Commits == 0 && root.Ids.Count == 0, "invalid input accessed drawing");
        });
        Run("BUILDER rejects occupied model, non-mm and non-model space", () => {
            var args = BuilderArgs();
            FailClosed(Collision2022.Builder(args));
            Check(root.Ids.Count == 3, "occupied model changed");
            BlankModel();
            db.Insunits = UnitsValue.Undefined;
            FailClosed(Collision2022.Builder(args));
            db.Insunits = UnitsValue.Millimeters;
            db.TileMode = false;
            FailClosed(Collision2022.Builder(args));
            Check(db.Commits == 0 && root.Ids.Count == 0, "unsuitable context edited");
        });
        foreach (string name in new[] { "CAM","ROLLER","FLAT" })
            Run("BUILDER preserves pre-existing "+name+" definition", () => {
                BlankModel();
                var prior = Def(0x77,"C3DEX18_"+name);
                FailClosed(Collision2022.Builder(BuilderArgs()));
                Check(db.Commits == 0 && root.Ids.Count == 0 && prior.Ids.Count == 0, "definition edited");
            });
        foreach (string stage in new[] { "LAYERS","CAM","FOLLOWER","COMMIT" })
            Run("BUILDER rollback "+stage, () => {
                BlankModel();
                if (stage == "LAYERS") Add(0x71,new LayerTableRecord { Name="C3D_STOP",IsLocked=true });
                db.FailCommit = stage == "COMMIT";
                Solid3d.FailTransform = stage == "FOLLOWER";
                int before = db.Objects.Count;
                Solid3d.FailExtrude = stage == "CAM";
                string result;
                try { result = Collision2022.Builder(BuilderArgs()); }
                finally { Solid3d.FailExtrude = false; }
                FailClosed(result);
                Check(result.Contains("STAGE=BUILDER_"+stage) && db.Closed == 1 &&
                      db.Objects.Count == before && root.Ids.Count == 0, "partial drawing or wrong failure stage");
            });
    }
}
#endif
