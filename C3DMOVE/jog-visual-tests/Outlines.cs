#if JOG_R10A
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Tests
    {
        Solid3d Wedge => (Solid3d)doc.Database.Objects[0xF];

        static List<Point3d[]> Prism(params Point2d[] xy)
        {
            Point3d Point(int index,int z) => new Point3d(xy[index%xy.Length].X,xy[index%xy.Length].Y,z);
            var edges = new List<Point3d[]>();
            for (int i = 0; i < xy.Length; ++i)
            {
                foreach (int z in new[] {0,10}) edges.Add(new[] { Point(i,z),Point(i+1,z) });
                edges.Add(new[] { Point(i,0),Point(i,10) });
            }
            return edges;
        }

        static void SetupWedge(Tests t)
        {
            t.doc.Editor.ViewHeight = 52;
            ((BlockReference)t.doc.Database.Objects[0xB]).Visible = false;
            t.Wedge.GeometricExtents = new Extents3d(new Point3d(0,0,0),new Point3d(32,20,10));
            t.Wedge.Edges = Prism(new Point2d(0,0),new Point2d(32,0),new Point2d(32,4),new Point2d(0,20));
        }

        IEnumerable<Polyline> Strokes(int color) => graphics.Active.OfType<Polyline>().Where(e => e.ColorIndex == color);

        static bool CloseTo(Point3d actual, Point3d expected) =>
            Math.Abs(actual.X - expected.X) < 0.0004 && Math.Abs(actual.Y - expected.Y) < 0.0004 &&
            Math.Abs(actual.Z - expected.Z) < 0.0004;

        void CheckPose(Matrix3d pose)
        {
            var core = Strokes(255).ToArray();
            var rim = Strokes(250).ToArray();
            Check(core.Length == 12 && rim.Length == 12 && graphics.MainOnly, "Lost wedge outline or scene depth");
            foreach (int i in Enumerable.Range(0,12))
            {
                var expected = Wedge.Edges[i].Select(p => p.TransformBy(pose)).ToArray();
                foreach (var stroke in new[] {core[i],rim[i]})
                {
                    var ends = WorldPoints(stroke);
                    Check(ends.Length == 2 && !stroke.Closed && CloseTo(ends[0],expected[0])
                        && CloseTo(ends[1],expected[1]), "Edge does not follow the solid");
                }
                Check(core[i].ConstantWidth > 0 && rim[i].ConstantWidth > core[i].ConstantWidth,
                      "Missing high contrast strip");
            }
        }

        void TravelAndOrbit()
        {
            Check(graphics.Active.Count == 0, "Outlined the initial drawing");
            int redraws = doc.Editor.Refreshes;
            preview.Show(Rows(Translate(16,0,0)));
            CheckPose(Translate(16,0,0));
            int allocation = graphics.Allocated.Count;
            var core = Strokes(255).First();
            double width = core.ConstantWidth;
            preview.Show(Rows(Displayed));
            CheckPose(Displayed);
            preview.ViewChange(() => {
                doc.Editor.ViewDirection = new Vector3d(2,-3,4);
                doc.Editor.ViewHeight = 26;
                doc.Database.Modify(doc.Database.Objects[7]);
            });
            CheckPose(Displayed);
            Check(Math.Abs(core.ConstantWidth - width/2) < 1e-9, "Orbit left stale line width");
            preview.Show(Rows(Initial));
            CheckPose(Initial);
            Check(Wedge.EdgeReads == 1 && graphics.Allocated.Count == allocation, "Rebuilt geometry on motion");
            Check(doc.Editor.Refreshes == redraws+4, "Extra redraw or missing orbit");
        }

        void SlopedWarning()
        {
            int before = doc.Editor.Refreshes;
            Check(preview.ShowBoundary(Rows(Translate(10,0,0)), "A/F","F0",
                    new double[] {22,12,0,30,16,10}), "Boundary not shown");
            CheckPose(Translate(10,0,0));
            var segments = graphics.Active.OfType<Line>().Where(x => x.ColorIndex == 1).ToArray();
            Check(segments.Length == 12 && segments.Any(s => s.StartPoint.X > 42 &&
                Math.Abs(s.StartPoint.Y - 4) < .01 && s.EndPoint.X < 10 &&
                Math.Abs(s.EndPoint.Y - 20) < .01), "Wedge replaced by a red box");
            Check(!segments.Any(s => s.StartPoint.X > 42 && s.StartPoint.Y > 20), "Fictitious wedge corner");
            Check(Wedge.EdgeReads == 1 && doc.Editor.Refreshes == before+1, "Recomputed boundary edges");
            preview.Show(Rows(Translate(8,0,0)));
            CheckPose(Translate(8,0,0));
            Check(graphics.Active.Count == 25 && segments.All(s => s.IsDisposed), "Old warning edges survived");
        }

        void EdgeFailure()
        {
            graphics.ThrowAfterAdd = 4;
            preview.Show(Rows(Displayed));
            Check(graphics.Active.Single() == Ghost && Ghost.BlockTransform.IsEqualTo(Displayed,default),
                "Uncertain registration left a stale edge");
            preview.Show(Rows(Initial));
            Check(graphics.Active.Single() == Ghost, "Repeated failed registration");
        }

        void EdgeOrbitFailure()
        {
            preview.Show(Rows(Displayed));
            graphics.RejectUpdate = Strokes(250).Last();
            preview.ViewChange(() => doc.Database.Modify(doc.Database.Objects[7]));
            Check(graphics.Active.Single() == Ghost, "Orbit left a partial outline");
        }

        void RetryEdgeErase()
        {
            preview.Show(Rows(Displayed));
            var blocked = graphics.RejectErase = Strokes(255).First();
            Expect(preview.Close,"PV_CLEANUP_PENDING");
            Check(graphics.Active.Single() == blocked && !blocked.IsDisposed, "Disposed an active stroke");
            graphics.RejectErase = null;
        }

        static int RunOutlines()
        {
            int count = 0;
            void Run(Action<Tests> arrange, Action<Tests> exercise, bool pair = false)
            {
                var t = new Tests(pair, false, arrange);
                exercise(t);
                t.Finish();
                count++;
            }
            Run(SetupWedge,t => t.TravelAndOrbit());
            Run(SetupWedge,t => t.SlopedWarning());
            Run(SetupWedge,t => t.EdgeFailure());
            Run(SetupWedge,t => t.EdgeOrbitFailure());
            Run(SetupWedge,t => t.RetryEdgeErase());
            Run(t => {
                t.doc.Editor.ViewHeight = 52;
                t.Wedge.Visible = false;
                t.leaf.Edges = Prism(new Point2d(1,2),new Point2d(3,2),new Point2d(1,6));
            },t => {
                t.preview.Show(Rows(Displayed));
                var pts = WorldPoints(t.Strokes(255).First());
                Check(t.Strokes(255).Count()==9 && CloseTo(pts[0],new Point3d(11,23,34))
                      && CloseTo(pts[1],new Point3d(11,25,34)), "Nested transform applied incorrectly");
            });
            Run(SetupWedge,t => {
                t.preview.Show(Pair(Translate(12,0,0),Translate(22,11,0)));
                var core = t.Strokes(255).ToArray();
                Check(t.Wedge.EdgeReads==1 && core.Length==24 && CloseTo(WorldPoints(core[0])[0],new Point3d(12,0,0))
                      && CloseTo(WorldPoints(core[12])[0],new Point3d(22,11,0)), "Shared definition confused instances");
                t.graphics.Updated.Clear();
                t.preview.Show(Pair(Translate(8,0,0),Translate(22,11,0)));
                Check(t.graphics.Updated.OfType<Polyline>().Count()==24, "Redrew stationary edges");
            },true);
            Run(t => {
                SetupWedge(t);
                t.doc.Database.Add(0x70,1,new LayerTableRecord { IsOff = true });
                t.Wedge.LayerId = new ObjectId(0x70);
            },t => {
                t.preview.Show(Rows(Displayed));
                Check(t.Wedge.EdgeReads==0 && t.graphics.Active.Single()==t.Ghost,"Revealed a hidden solid");
            });
            Run(t => {
                SetupWedge(t);
                t.Wedge.Edges = Enumerable.Repeat(t.Wedge.Edges[0],257).ToList();
            },t => {
                t.preview.Show(Rows(Displayed));
                Check(t.graphics.Active.Single()==t.Ghost,"Drew a partial over-budget outline");
            });
            return count;
        }
    }
}
#endif
