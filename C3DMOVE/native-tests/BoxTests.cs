#if COLLISION_R8 || COLLISION_R10
using System;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static string Classify(string path)
    {
        Solid3d.FailClone = Solid3d.FailTransform = Solid3d.ForceKernelFailure = true;
        string answer = Collision2022.Box(new ResultBuffer(new TypedValue((int)LispDataType.Text, path)));
        Check(Solid3d.Clones == 0 && Solid3d.Transforms == 0 && Solid3d.Kernel == 0 &&
              Solid3d.Created == 0 && Solid3d.Disposed == 0, "unexpected solid operation");
        return answer;
    }

    static void CasesR8()
    {
        Run("BOX direct solid, inserted leaf and nested quarter-turn", () => {
            Slider();
            foreach (string path in new[] { "38", "36/35", leaf })
                Check(Classify(path) == "BOX", path);
            Check(db.Commits == 3 && db.Closed == 3, "incomplete transactions");
        });
        Run("BOX rectangular dimensions with nontrivial placement", () => {
            var source = new Solid3d();
            source.CreateBox(3, 4, 50);
            Add(0xFD, source, child);
            Solid3d.Reset();
            Check(Classify("18A34/1B/FD") == "BOX", "non-cubic");
            R5Clean();
        });
        Run("BOX rereads mass and placement without caching", () => {
            Slider();
            var source = (Solid3d)db.Objects[0x35];
            foreach (double relative in new[] { 0, -5e-10, 5e-10, -2e-9, 2e-9, -0.0001, -0.8 })
            {
                source.MassProperties.Volume = 1000 * (1 + relative);
                string expected = Math.Abs(relative) <= 1e-9 ? "BOX" : "UNPROVEN";
                Check(Classify("36/35") == expected, "relative mass error " + relative);
            }
            source.MassProperties.Volume = 1000;
            ((BlockReference)db.Objects[0x36]).BlockTransform = Move(1e8);
            Check(Classify("36/35") == "UNPROVEN", "WCS cancellation");
            Check(db.Commits == 8 && db.Closed == 8, "incomplete read transactions");
        });
        Run("BOX local coordinates far away despite nearby WCS", () => {
            Slider();
            ((Solid3d)db.Objects[0x35]).GeometricExtents = new Extents3d(
                new Point3d(1e8,-5,-5), new Point3d(1e8 + 10,5,5));
            ((BlockReference)db.Objects[0x36]).BlockTransform = Move(-1e8);
            Check(Classify("36/35") == "UNPROVEN", "local cancellation");
            R5Clean();
        });
        foreach (double scale in new[] { 1e-4, 0.001, 0.25, 2, 1000, 1001 })
        {
            Run("BOX uniform net scale " + scale, () => {
                Slider();
                var insert = (BlockReference)db.Objects[0x36];
                insert.BlockTransform = new Matrix3d(new double[] {
                    scale,0,0,0, 0,scale,0,0, 0,0,scale,0, 0,0,0,1 });
                insert.ScaleFactors = new Vector3d(scale,scale,scale);
                string expected = scale >= 0.001 && scale <= 1000 ? "BOX" : "UNPROVEN";
                Check(Classify("36/35") == expected, "wrong scale or volume");
                R5Clean();
            });
        }
        foreach (double radians in new[] { Math.PI / 2, Math.PI / 4, 1e-11 })
        {
            Run("BOX net rotation " + radians, () => {
                Slider();
                double c = Math.Cos(radians), s = Math.Sin(radians);
                ((BlockReference)db.Objects[0x36]).BlockTransform = new Matrix3d(new double[] {
                    c,-s,0,50, s,c,0,0, 0,0,1,0, 0,0,0,1 });
                string expected = radians == Math.PI / 2 ? "BOX" : "UNPROVEN";
                Check(Classify("36/35") == expected, "axis alignment");
                R5Clean();
            });
        }
        foreach (double side in new[] { 1e-4, 1e-3, 1e6, 1e7 })
        {
            Run("BOX dimensional limits " + side, () => {
                Cube(0x3A,root,0,side);
                Solid3d.Reset();
                string expected = side >= 0.001 && side <= 1e6 ? "BOX" : "UNPROVEN";
                Check(Classify("3A") == expected, "span");
                R5Clean();
            });
        }
        foreach (double volume in new[] { 0, -10, double.NaN, double.PositiveInfinity })
        {
            Run("BOX invalid mass " + volume, () => {
                Slider(volume);
                FailClosed(Classify("36/35"));
                R5Clean(0, 0, 0);
            });
        }
        Run("BOX invalid extents", () => {
            ((Solid3d)db.Objects[0x2A]).GeometricExtents = new Extents3d(
                new Point3d(0,0,0), new Point3d(10,10,double.NaN));
            FailClosed(Classify("2A"));
            R5Clean(0, 0, 0);
        });
        Run("BOX wrong arity or type", () => {
            var path = new TypedValue((int)LispDataType.Text, "2A");
            FailClosed(Collision2022.Box(null));
            FailClosed(Collision2022.Box(new ResultBuffer()));
            FailClosed(Collision2022.Box(new ResultBuffer(path,path)));
            FailClosed(Collision2022.Box(new ResultBuffer(new TypedValue((int)LispDataType.Int32,42))));
            Check(db.Read.Count == 0 && db.Closed == 0, "malformed input reached database");
        });
        foreach (string path in new[] { "36", "2B", "36/38", "35", "36/035", "36/FF" })
        {
            Run("BOX invalid path or non-solid " + path, () => {
                Slider();
                FailClosed(Classify(path));
                R5Clean(0, 0, 0);
            });
        }
        Run("BOX rejects stale dynamic insert", () => {
            pin.IsDynamicBlock = true;
            FailClosed(Classify(leaf));
            R5Clean(0, 0, 0);
        });
        foreach (bool close in new[] { true, false })
        foreach (int mass in new[] { 1000, 700 })
        {
            Run("BOX release failure supersedes result " + close + "/" + mass, () => {
                Slider(mass);
                db.FailCommit = !close;
                db.FailClose = close;
                string answer = Classify("36/35");
                FailClosed(answer);
                Check(answer.Contains("STAGE=READ_COMMIT 36/35"), answer);
                R5Clean();
            });
        }
    }
}
#endif
