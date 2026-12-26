#if COLLISION_R14
using System;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static void InitLever(double a)
    {
        Slider(880);
        var box = (Solid3d)db.Objects[0x35];
        box.GeometricExtents = new Extents3d(new Point3d(-2,-2,0), new Point3d(20,2,10));
        double c = Math.Cos(a), s = Math.Sin(a);
        ((BlockReference)db.Objects[0x36]).BlockTransform = new Matrix3d(new double[] {
            c,-s,0,0, s,c,0,0, 0,0,1,0, 0,0,0,1 });
        Solid3d.FailClone = Solid3d.FailTransform = Solid3d.ForceKernelFailure = true;
    }

    static string ProbeLever(double a, string path="36/35") =>
        (string)Collision2022.Lever(new ResultBuffer(new TypedValue((int)LispDataType.Text, path),
            new TypedValue((int)LispDataType.Double, a)));

    static void CasesR14()
    {
        foreach (double a in new[] { 0, 1e-8, 0.3, 0.821, Math.PI/3 })
            Run("LEVER current Z rotation " + a, () => {
                InitLever(a);
                Check(ProbeLever(a) == "LEVER", "local validation");
                Check(ProbeLever(a + (a < .5 ? .01 : -.01)) == "UNPROVEN", "stale angle");
                Check(db.Closed == 2 && db.Commits == 2 && Solid3d.Clones == 0 && Solid3d.Kernel == 0,"reads");
            });
        Run("LEVER moved pivot and different dimensions", () => {
            InitLever(.4);
            var box = (Solid3d)db.Objects[0x35];
            box.GeometricExtents = new Extents3d(new Point3d(-3,-3,0),new Point3d(30,3,10));
            box.MassProperties.Volume = 1980;
            var insert = (BlockReference)db.Objects[0x36];
            insert.BlockTransform = Move(10,5) * insert.BlockTransform;
            var args = new ResultBuffer(new TypedValue((int)LispDataType.Text, "36/35"),
                new TypedValue((int)LispDataType.Double, .4),
                new TypedValue((int)LispDataType.Point3d, new Point3d(10,5,0)));
            var row = (ResultBuffer)Collision2022.Lever(args);
            Check(row.Count == 5 && (string)row[1].Value == "PROFILE"
                && ((Point3d)row[2].Value).Y == -3 && ((Point3d)row[3].Value).X == 30, "extents");
            args[2] = new TypedValue((int)LispDataType.Point3d, new Point3d(11,5,0));
            Check((string)Collision2022.Lever(args) == "UNPROVEN", "bad pivot");
            args[2] = new TypedValue((int)LispDataType.ListBegin);
            foreach(double d in new[] {10.0,5.0,0.0}) args.Add(new TypedValue((int)LispDataType.Double,d));
            args.Add(new TypedValue((int)LispDataType.ListEnd));
            Check(Collision2022.Lever(args) is ResultBuffer, "Lisp list");
            box.MassProperties.Volume = 42;
            Check((string)Collision2022.Lever(args) == "UNPROVEN", "changed shape");
            Check(db.Closed == 4 && db.Commits == 4 && Solid3d.Clones == 0 && Solid3d.Kernel == 0, "reads");
        });
        Run("LEVER translated or deformed", () => {
            InitLever(0);
            var box = (Solid3d)db.Objects[0x35];
            box.MassProperties.Volume -= 0.001;
            Check(ProbeLever(0) == "UNPROVEN", "void");
            box.MassProperties.Volume = 880;
            var insert = (BlockReference)db.Objects[0x36];
            insert.BlockTransform = Move(.001);
            Check(ProbeLever(0) == "UNPROVEN", "moved origin");
            insert.BlockTransform = Move(0);
            box.GeometricExtents = new Extents3d(new Point3d(-1,-2,0), new Point3d(21,2,10));
            Check(ProbeLever(0) == "UNPROVEN", "offset definition");
            Check(db.Closed == 3 && db.Commits == 3 && Solid3d.Clones == 0 && Solid3d.Kernel == 0,"reads");
        });
        Run("LEVER malformed calls have no side effects", () => {
            InitLever(0);
            FailClosed(Collision2022.Lever(null));
            FailClosed(ProbeLever(0, "38"));
            FailClosed(ProbeLever(0, leaf));
            FailClosed(ProbeLever(double.NaN));
            FailClosed(ProbeLever(-.01));
            FailClosed(ProbeLever(1.1));
            Check(db.Read.Count == 0 && db.Closed == 0, "read malformed input");
        });
        Run("LEVER wrong owner", () => {
            InitLever(.53);
            FailClosed(ProbeLever(.53, "36/38"));
            R5Clean(0,0,0);
        });
        Run("LEVER release failure invalidates proof", () => {
            InitLever(.53);
            db.FailClose = true;
            FailClosed(ProbeLever(.53));
            R5Clean();
        });
    }
}
#endif
