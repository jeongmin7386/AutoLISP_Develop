#if COLLISION_R10
using System;
using System.Linq;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    // CCW profiles, extruded along +Z. Supply mass independently so the
    // production check cannot validate the topology by construction.
    static readonly double[] RampA = { 0,0, 32,0, 32,4, 0,20 };
    static readonly double[] RampB = { 0,4, 8,0, 8,10, 0,10 };
    const string RampPath = "A2/A3";

    static Brep.Topology Prism(double[] xy, double volume, Matrix3d? placement = null)
    {
        var def = Def(0xA1, "UNLABELLED");
        Insert(0xA2, root, def, placement ?? Matrix3d.Identity);
        var solid = Add(0xA3, new Solid3d(), def);
        solid.MassProperties.Volume = volume;
        var mesh = Brep.Attach(solid);
        int n = xy.Length / 2;
        for (int k = 0; k <= 1; k++)
        for (int i = 0; i < n; i++)
        {
            var p = new Point3d(xy[2*i], xy[2*i+1], 10*k);
            if (mesh.Vertices.Count == 0) solid.GeometricExtents = new Extents3d(p,p);
            else solid.GeometricExtents.AddPoint(p);
            mesh.Vertices.Add(new Vertex { Point = p });
        }
        mesh.AddFace(Enumerable.Range(0,n).Reverse().ToArray());
        mesh.AddFace(Enumerable.Range(n,n).ToArray());
        for (int i = 0; i < n; i++)
        {
            int j = (i+1) % n;
            mesh.AddFace(i,j,n+j,n+i);
        }
        Solid3d.Reset();
        return mesh;
    }

    static object ReadRamp(Brep.Topology mesh, string path = RampPath)
    {
        Solid3d.FailClone = Solid3d.FailTransform = Solid3d.ForceKernelFailure = true;
        var answer = Collision2022.Ramp(new ResultBuffer(new TypedValue((int)LispDataType.Text, path)));
        Check(Solid3d.Kernel == 0 && Solid3d.Transforms == 0 && Solid3d.Clones == 0 &&
              Solid3d.Created == 0 && Solid3d.Disposed == 0, "unexpected solid operation");
        Check(mesh.Reads == mesh.Closes, "BRep not released exactly once");
        return answer;
    }

    static void NoRamp(Brep.Topology mesh)
    {
        var answer = ReadRamp(mesh);
        Check(answer is string text && (text == "UNPROVEN" || text.StartsWith("CI22_ERROR")),
              "unsupported shape accepted");
        Check(db.Closed == 1, "transaction not released");
    }

    static bool SamePoint(Point3d a, Point3d b) =>
        Math.Abs(a.X-b.X) < 1e-9 && Math.Abs(a.Y-b.Y) < 1e-9 && Math.Abs(a.Z-b.Z) < 1e-9;

    static void ExpectRamp(Brep.Topology mesh, int first, int second, double nx, double ny, double nz)
    {
        object reply = ReadRamp(mesh);
        var rb = reply as ResultBuffer;
        Check(rb != null && rb.Count == 5 && rb[0].TypeCode == (int)LispDataType.ListBegin &&
              rb[1].TypeCode == (int)LispDataType.Text && (string)rb[1].Value == "RAMP" &&
              rb[2].TypeCode == (int)LispDataType.Point3d && rb[3].TypeCode == (int)LispDataType.Point3d &&
              rb[4].TypeCode == (int)LispDataType.ListEnd, "invalid RAMP response " + reply);
        var normal = (Point3d)rb[2].Value;
        var vertex = (Point3d)rb[3].Value;
        double length = Math.Sqrt(nx*nx + ny*ny + nz*nz);
        Check(SamePoint(normal, new Point3d(nx/length,ny/length,nz/length)) &&
              new[] { normal.X, normal.Y, normal.Z }.Count(x => x == 0) == 1, "outward unit normal");
        var world = ((BlockReference)db.Objects[0xA2]).BlockTransform;
        int n = mesh.Vertices.Count / 2;
        Check(new[] { first, second, n+first, n+second }.Any(i =>
              SamePoint(vertex, mesh.Vertices[i].Point.TransformBy(world))), "not an inclined WCS vertex");
        Check(mesh.Reads == 1 && db.Closed == 1 && db.Commits == 1, "incomplete BRep transaction");
    }

    static void CasesR10()
    {
        // C3DEX11_BRANCH uses the same CI7 endpoints. The two bevels are
        // mirror profiles in the drawing, each under a proper translation.
        foreach (int travel in new[] { 0, 3 })
        {
            Run("BRANCH driver box at travel " + travel, () => {
                var mesh = Prism(new double[] { 0,0, 12,0, 12,10, 0,10 },1200,Move(travel == 0 ? 0 : 16));
                Check(Classify(RampPath) == "BOX", "driver");
                Check((string)ReadRamp(mesh) == "UNPROVEN", "driver accepted as inclined");
            });
            Run("BRANCH upper ramp outward (-1,-2,0) at travel " + travel, () => {
                var mesh = Prism(new double[] { 0,7, 14,0, 14,13, 0,13 },1330,Move(16,6 + travel));
                ExpectRamp(mesh,0,1,-1,-2,0);
                Check(Classify(RampPath) == "UNPROVEN", "upper slope accepted as full box");
            });
            Run("BRANCH lower ramp outward (-1,2,0) at travel " + travel, () => {
                var mesh = Prism(new double[] { 0,0, 14,0, 14,13, 0,6 },1330,Move(16,-9 - travel));
                ExpectRamp(mesh,2,3,-1,2,0);
                Check(Classify(RampPath) == "UNPROVEN", "lower slope accepted as full box");
            });
        }
        Run("BRANCH fixed stop as a direct solid", () => {
            var stop = new Solid3d();
            stop.CreateBox(14,4,10);
            stop.TransformBy(Matrix3d.Displacement(new Vector3d(23,24,5)));
            Add(0x45,stop,root);
            Solid3d.Reset();
            Check(Classify("45") == "BOX", "fixed stop");
            R5Clean();
        });
        Run("RAMP A outward XY plane", () => ExpectRamp(Prism(RampA,3840),2,3,1,2,0));
        Run("RAMP B opposite XY plane at (22,10,0)", () => {
            var mesh = Prism(RampB,640,Move(22,10));
            mesh.Faces[0].Surface = new ExternalSurface { IsPlane = true };
            mesh.Faces[2].Surface = new ExternalBoundedSurface { IsPlane = true };
            mesh.Edges[0].Curve = new ExternalCurve3d { IsLineSegment = true };
            mesh.Edges[1].Curve = new ExternalCurve3d { IsLine = true };
            mesh.Edges[2].Curve = new Line3d();
            ExpectRamp(mesh,0,1,-1,-2,0);
        });
        Run("RAMP right triangular prism", () =>
            ExpectRamp(Prism(new double[] { 0,0, 8,0, 0,4 },160),1,2,1,2,0));
        Run("RAMP translated quarter-turn about Z with trig noise", () => {
            double c = Math.Cos(Math.PI / 2), s = Math.Sin(Math.PI / 2);
            var world = new Matrix3d(new double[] { c,-s,0,7, s,c,0,-4, 0,0,1,3, 0,0,0,1 });
            ExpectRamp(Prism(RampA,3840,world),2,3,-2,1,0);
        });
        Run("RAMP quarter-turn about X maps normal into XZ", () => {
            var world = new Matrix3d(new double[] { 1,0,0,3, 0,0,-1,7, 0,1,0,4, 0,0,0,1 });
            ExpectRamp(Prism(RampA,3840,world),2,3,1,0,2);
        });
        Run("RAMP non-axis-aligned placement", () => {
            double c = Math.Cos(Math.PI / 4), s = Math.Sin(Math.PI / 4);
            NoRamp(Prism(RampA,3840,new Matrix3d(new double[] {
                c,-s,0,7, s,c,0,-4, 0,0,1,3, 0,0,0,1 })));
        });
        Run("RAMP rectangular box", () => NoRamp(Prism(new double[] { 0,0, 32,0, 32,20, 0,20 },6400)));
        Run("RAMP two inclines", () => NoRamp(Prism(new double[] { 0,0, 32,0, 24,20, 8,20 },4800)));
        Run("RAMP extra bevel", () =>
            NoRamp(Prism(new double[] { 0,0, 32,0, 32,4, 4,20, 0,20 },4160)));
        Run("RAMP wrong mass", () => NoRamp(Prism(RampA,3839)));
        Run("RAMP nonfinite mass", () => NoRamp(Prism(RampA,double.NaN)));
        Run("RAMP curved face at same vertices", () => {
            var mesh = Prism(RampA,3840);
            mesh.Faces[4].Surface = new ExternalBoundedSurface { IsPlane = false };
            NoRamp(mesh);
        });
        Run("RAMP curved edge at same endpoints", () => {
            var mesh = Prism(RampA,3840);
            mesh.Edges[1].Curve = new ExternalCurve3d();
            NoRamp(mesh);
        });
        Run("RAMP inner loop", () => {
            var mesh = Prism(RampA,3840);
            mesh.Faces[2].Loops.Add(new BoundaryLoop { LoopType = LoopType.LoopInterior });
            NoRamp(mesh);
        });
        Run("RAMP extra shell", () => {
            var mesh = Prism(RampA,3840);
            mesh.Shells.Add(new Shell { ShellType = ShellType.ShellInterior });
            NoRamp(mesh);
        });
        Run("RAMP missing face", () => {
            var mesh = Prism(RampA,3840);
            mesh.Faces.RemoveAt(3);
            NoRamp(mesh);
        });
        Run("RAMP repeated edge in loop", () => {
            var mesh = Prism(RampA,3840);
            var edges = mesh.Faces[0].Loops[0].Edges;
            edges[0] = edges[1];
            NoRamp(mesh);
        });
        Run("RAMP vertex off inclined plane", () => {
            var mesh = Prism(RampA,3840);
            mesh.Vertices[6].Point = new Point3d(32,5,10);
            NoRamp(mesh);
        });
        Run("RAMP rejects stale source extents", () => {
            var mesh = Prism(RampA,3840);
            ((Solid3d)db.Objects[0xA3]).GeometricExtents.AddPoint(new Point3d(33,20,10));
            NoRamp(mesh);
        });
        foreach (string path in new[] { "A3", "A2/2A", "A2/0A3", "A2", "A2/FF" })
            Run("RAMP invalid handle or owner " + path, () => {
                var mesh = Prism(RampA,3840);
                FailClosed(ReadRamp(mesh,path));
                Check(mesh.Reads == 0 && db.Closed == 1, "invalid path reached BRep or leaked transaction");
            });
        Run("RAMP invalid argument count and type", () => {
            var path = new TypedValue((int)LispDataType.Text, RampPath);
            FailClosed(Collision2022.Ramp(null));
            FailClosed(Collision2022.Ramp(new ResultBuffer(path,path)));
            FailClosed(Collision2022.Ramp(new ResultBuffer(new TypedValue((int)LispDataType.Int32,42))));
            Check(db.Read.Count == 0 && db.Closed == 0, "malformed request read source");
        });
        foreach (string stage in new[] { "BRep", "commit", "dispose" })
            Run("RAMP cleanup failure at " + stage, () => {
                var mesh = Prism(RampA,3840);
                db.FailCommit = stage == "commit";
                db.FailClose = stage == "dispose";
                mesh.FailClose = stage == "BRep";
                FailClosed(ReadRamp(mesh));
                Check(mesh.Reads == 1 && db.Closed == 1, "incomplete cleanup");
            });
    }
}
#endif
