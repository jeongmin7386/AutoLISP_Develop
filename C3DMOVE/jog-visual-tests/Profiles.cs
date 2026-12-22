#if JOG_R19
using System;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.GraphicsInterface;

namespace Autodesk.AutoCAD.Geometry
{
    public sealed class Point3dCollection : IDisposable
    {
        public Point3dCollection(Point3d[] vertices) { }
        public void Dispose() { }
    }

    public sealed class Int32Collection
    {
        public Int32Collection(int[] faces) { }
    }
}

namespace Autodesk.AutoCAD.DatabaseServices
{
    public sealed class SubDMesh : Entity
    {
        public SubDMesh() { TransientManager.CurrentTransientManager.Allocated.Add(this); }
        public void SetSubDMesh(Point3dCollection points, Int32Collection faces, int level) { }
    }
}

namespace C3DMove.Jog
{
    internal sealed partial class Tests
    {
        static Tests Cam(int n, bool missing = false)
        {
            return new Tests(pair:true, arrange:t => {
                t.doc.Editor.ViewHeight = 54;
                var db = t.doc.Database;
                db.Objects.Remove(0xB);
                ((BlockReference)db.Objects[0xE]).BlockTableRecord = new ObjectId(4);
                t.Wedge.Edges = Prism(Enumerable.Range(0,n).Select(i => {
                    double angle = i*2*Math.PI/n;
                    return new Point2d(14*Math.Cos(angle),9*Math.Sin(angle));
                }).ToArray());
                if (missing) t.Wedge.Edges[0] = t.Wedge.Edges[1];
            });
        }

        static SpringFrame Profile(Matrix3d matrix) => new SpringFrame(
            Pair(matrix,Translate(0,9,0)),0,13,25,5,2,0,0,10);

        void ShowProfile(int n)
        {
            preview.Show(Profile(Initial));
            var loops = Strokes(255).Where(p => p.Closed).OrderBy(p => p.Elevation).ToArray();
            var mark = Strokes(40).Single();
            Check(graphics.Active.Count == 6 && graphics.MainOnly && loops.Length == 2,
                  "Expected two ghosts, spring and three profile strokes");
            Check(loops.All(p => p.Vertices.Count == n && p.ConstantWidth > 0)
                  && loops[0].Elevation < 3 && loops[1].Elevation > 13 && !mark.Closed,
                  "Invalid cam rings or face marker");
            int reads = Wedge.EdgeReads, allocated = graphics.Allocated.Count;
            for (int i = 0; i < 3; ++i)
            {
                preview.Show(Profile(i % 2 == 0 ? Displayed : Initial));
                if (i % 2 == 0)
                {
                    Check(loops.All(p => p.Vertices.Any(v => Math.Abs(v.X-10)<1e-8 && Math.Abs(v.Y-34)<1e-8))
                          && loops[0].Elevation < 30 && loops[1].Elevation > 40,
                          "Rims stayed at the old pose");
                    Check(Math.Abs(mark.Vertices[0].X-10)<1e-8 && Math.Abs(mark.Vertices[0].Y-20)<1e-8
                          && Math.Abs(mark.Vertices[1].X-10)<1e-8 && mark.Vertices[1].Y > 26,
                          "Radial mark failed to rotate with local +X");
                }
            }
            graphics.Updated.Clear();
            preview.ViewChange(() => doc.Editor.ViewDirection = new Vector3d(2,-3,4));
            Check(loops.All(p => graphics.Updated.Contains(p)) && graphics.Updated.Contains(mark)
                  && allocated == graphics.Allocated.Count && Wedge.EdgeReads == reads,
                  "Orbit failed to reuse the profile");
            preview.Show(Pair(Initial,Translate(0,9,0)));
            Check(loops.All(p => p.IsDisposed) && mark.IsDisposed && !graphics.Active.OfType<SubDMesh>().Any(),
                  "Profile remained after plain frame");
            Check(graphics.Active.Count == (n <= 85 ? 2+n*6 : 2), "Lost original outline budget");
        }

        static int RunProfiles()
        {
            foreach (int n in new[] {12,360,720})
            {
                var t = Cam(n);
                t.ShowProfile(n);
                t.Finish();
            }
            foreach (int n in new[] {11,360,721})
            {
                var t = Cam(n,n == 360);
                t.preview.Show(Profile(Initial));
                Check(!t.Strokes(255).Any(p => p.Closed) && !t.Strokes(40).Any(),
                      "Incomplete or unsupported profile was marked as a cam");
                t.Finish();
            }
            var failed = Cam(360);
            failed.preview.Show(Profile(Initial));
            failed.graphics.RejectUpdate = failed.Strokes(255).First();
            failed.preview.Show(Profile(Displayed));
            Check(failed.graphics.Active.Count == 3 && !failed.graphics.Active.OfType<Polyline>().Any(),
                  "Stale or partial cap after update failure");
            failed.Finish();
            var retry = Cam(360);
            retry.preview.Show(Profile(Initial));
            var retained = retry.graphics.RejectErase = retry.Strokes(255).First();
            Expect(retry.preview.Close,"PV_CLEANUP_PENDING");
            Check(retry.graphics.Active.Single() == retained && !retained.IsDisposed, "Unowned rim");
            retry.graphics.RejectErase = null;
            retry.Finish();
            return 8;
        }
    }
}
#endif
