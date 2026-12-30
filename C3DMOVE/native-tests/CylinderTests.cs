#if COLLISION_R17
using System;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    const string DrumPath = "C2/C3";

    // Cap order, surface origin and axis direction are independent of the
    // actual bottom/top coordinates of the finite, trimmed drum.
    static Brep.Topology Drum(double r = 10, double x = 4, double y = 0)
    {
        var def = Def(0xC1, "UNLABELLED");
        Insert(0xC2, root, def, Matrix3d.Identity);
        var solid = Add(0xC3, new Solid3d(), def);
        solid.GeometricExtents = new Extents3d(new Point3d(x-r,y-r,-2), new Point3d(x+r,y+r,8));
        solid.MassProperties.Centroid = new Point3d(x,y,3);
        solid.MassProperties.Volume = 10*Math.PI*r*r;
        solid.Area = 2*Math.PI*r*(10+r);
        var mesh = Brep.Attach(solid);
        mesh.Faces.Add(new Face { Surface = new Plane { PointOnPlane = new Point3d(0,0,8) } });
        mesh.Faces.Add(new Face { Surface = new Cylinder {
            Radius = r, Origin = new Point3d(x,y,50), AxisOfSymmetry = new Vector3d(0,0,-1) } });
        mesh.Faces.Add(new Face { Surface = new Plane {
            PointOnPlane = new Point3d(0,0,-2), Normal = new Vector3d(0,0,-1) } });
        Solid3d.Reset();
        return mesh;
    }

    static object ReadDrum(Brep.Topology mesh, string path = DrumPath)
    {
        Solid3d.FailClone = Solid3d.FailTransform = Solid3d.ForceKernelFailure = true;
        var result = Collision2022.Cylinder(new ResultBuffer(new TypedValue((int)LispDataType.Text,path)));
        Check(Solid3d.Kernel == 0 && Solid3d.Clones == 0 && Solid3d.Created == 0 &&
              Solid3d.Transforms == 0 && Solid3d.Disposed == 0, "unexpected solid operation");
        Check(mesh.Reads == mesh.Closes && db.Closed == 1, "unreleased cylinder transaction");
        return result;
    }

    static void ExpectDrum(Brep.Topology mesh, double x, double y, double z0, double z1, double r)
    {
        object result = ReadDrum(mesh);
        var rb = result as ResultBuffer;
        Check(rb != null && rb.Count == 6 && rb[0].TypeCode == (int)LispDataType.ListBegin &&
              rb[1].TypeCode == (int)LispDataType.Text && (string)rb[1].Value == "CYLINDER" &&
              rb[2].TypeCode == (int)LispDataType.Point3d && rb[3].TypeCode == (int)LispDataType.Point3d &&
              rb[4].TypeCode == (int)LispDataType.Double && rb[5].TypeCode == (int)LispDataType.ListEnd,
              "incorrect cylinder receipt " + result);
        Check(SamePoint((Point3d)rb[2].Value,new Point3d(x,y,z0)) &&
              SamePoint((Point3d)rb[3].Value,new Point3d(x,y,z1)) &&
              Math.Abs((double)rb[4].Value-r) < 1e-9, "incorrect WCS cylinder");
        Check(mesh.Reads == 1 && db.Commits == 1, "incomplete successful read");
    }

    static void CasesCylinder()
    {
        Run("CYLINDER eccentric cam with reversed cap order", () => ExpectDrum(Drum(),4,0,-2,8,10));
        Run("CYLINDER roller translated from offset origin", () => {
            var mesh = Drum(3,-2,5);
            ((BlockReference)db.Objects[0xC2]).BlockTransform = Move(2,9);
            ExpectDrum(mesh,0,14,-2,8,3);
        });
        Run("CYLINDER rotated scaled INSERT has enlarged scan box", () => {
            var mesh = Drum();
            var block = (BlockReference)db.Objects[0xC2];
            block.ScaleFactors = new Vector3d(2,2,2);
            block.BlockTransform = new Matrix3d(new double[] {
                1.2,-1.6,0,30, 1.6,1.2,0,-7, 0,0,2,5, 0,0,0,1 });
            ExpectDrum(mesh,34.8,-0.6,1,21,20);
        });
        Run("CYLINDER nested support wrappers and split seam", () => {
            var mesh = Drum();
            mesh.Faces[0].Surface = new ExternalBoundedSurface {
                IsPlane = true, BaseSurface = mesh.Faces[0].Surface };
            mesh.Faces[1].Surface = new ExternalBoundedSurface { IsCylinder = true,
                BaseSurface = new ExternalSurface { IsNativeSurface = true, IsCylinder = true,
                    nativeSurface = mesh.Faces[1].Surface } };
            mesh.Faces.Add(new Face { Surface = new Cylinder { Radius = 10, Origin = new Point3d(4,0,0) } });
            ExpectDrum(mesh,4,0,-2,8,10);
        });
        foreach (string defect in new[] { "area", "volume", "centroid", "extent", "cap", "axis",
                                         "second radius", "second axis", "third cap", "missing side",
                                         "non-native", "shell", "complex", "tilted block" })
            Run("CYLINDER reject " + defect, () => {
                var mesh = Drum();
                var source = (Solid3d)db.Objects[0xC3];
                switch (defect)
                {
                    case "area": source.Area *= .999; break;
                    case "volume": source.MassProperties.Volume *= .999; break;
                    case "centroid": source.MassProperties.Centroid = new Point3d(4,0,3.1); break;
                    case "extent": source.GeometricExtents.MaxPoint = new Point3d(13,10,8); break;
                    case "cap": ((Plane)mesh.Faces[0].Surface).Normal = new Vector3d(1,0,0); break;
                    case "axis": ((Cylinder)mesh.Faces[1].Surface).AxisOfSymmetry = new Vector3d(0,1,0); break;
                    case "second radius": case "second axis":
                        mesh.Faces.Add(new Face { Surface = new Cylinder {
                            Radius = defect == "second radius" ? 9 : 10,
                            Origin = new Point3d(4,defect == "second axis" ? 1 : 0,0) } });
                        break;
                    case "third cap": mesh.Faces.Add(new Face()); break;
                    case "missing side": mesh.Faces.RemoveAt(1); break;
                    case "non-native": mesh.Faces[1].Surface = new ExternalSurface { IsCylinder = true }; break;
                    case "shell": mesh.Shells.Add(new Shell { ShellType = ShellType.ShellInterior }); break;
                    case "complex": mesh.Complexes.Add(new Complex()); break;
                    case "tilted block":
                        ((BlockReference)db.Objects[0xC2]).BlockTransform = new Matrix3d(new double[] {
                            1,0,0,0, 0,0,-1,0, 0,1,0,0, 0,0,0,1 });
                        break;
                }
                Check(ReadDrum(mesh) == null && db.Commits == 1, "unverified geometry must return nil");
            });
        foreach (string path in new[] { "C3", "C2/2A", "C2", "C2/0C3", "C2/FF" })
            Run("CYLINDER invalid owner or leaf " + path, () => {
                var mesh = Drum();
                FailClosed(ReadDrum(mesh,path));
                Check(mesh.Reads == 0 && db.Commits == 0, "invalid path reached geometry");
            });
        Run("CYLINDER requires one path string", () => {
            var arg = new TypedValue((int)LispDataType.Text,DrumPath);
            FailClosed(Collision2022.Cylinder(null));
            FailClosed(Collision2022.Cylinder(new ResultBuffer(arg,arg)));
            FailClosed(Collision2022.Cylinder(new ResultBuffer(new TypedValue((int)LispDataType.Int32,42))));
            Check(db.Read.Count == 0 && db.Closed == 0, "malformed input accessed drawing");
        });
        foreach (string failure in new[] { "BRep", "commit", "dispose" })
            Run("CYLINDER release failure " + failure, () => {
                var mesh = Drum();
                mesh.FailClose = failure == "BRep";
                db.FailCommit = failure == "commit";
                db.FailClose = failure == "dispose";
                var error = ReadDrum(mesh);
                FailClosed(error);
                string stage = mesh.FailClose ? "CYLINDER_TOPOLOGY" : "READ_COMMIT";
                Check(mesh.Reads == 1 && ((string)error).Contains("STAGE=" + stage + " " + DrumPath),
                      "missing cylinder failure context");
            });
    }
}
#endif
