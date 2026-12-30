#if JOG_R11 || JOG_R12
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Tests
    {
        // Dimensions, handles, and accepted poses from C3DEX10_RELAY.
        static List<Pose> Relay(double ax, double by, double cx) => new List<Pose> {
            new Pose { Handle = "34", Matrix = Translate(ax,0,0) },
            new Pose { Handle = "3B", Matrix = Translate(26,by,0) },
            new Pose { Handle = "42", Matrix = Translate(cx,24,0) }
        };

        static void SetupRelay(Tests t) => SetupSliders(t,Relay(0,12,24),
            new[] { new Point2d(0,0),new Point2d(32,0),new Point2d(32,4),new Point2d(0,20) },
            new[] { new Point2d(0,0),new Point2d(8,0),new Point2d(8,20),new Point2d(0,20) },
            new[] { new Point2d(0,21),new Point2d(21,0),new Point2d(21,24),new Point2d(0,24) },
            new[] { new Point2d(48,26),new Point2d(53,26),new Point2d(53,48),new Point2d(48,48) });

        // Both three-slider samples keep the same handle order and colors.
        static void SetupSliders(Tests t, List<Pose> initial, params Point2d[][] profiles)
        {
            t.doc.Editor.ViewHeight = 60;
            var db = t.doc.Database;
            var colors = new short[] { 4,3,200 };
            var ids = new long[] { 0x33,0x3A,0x41,0x45 };
            for (int index = 0; index < ids.Length; ++index)
            {
                var corners = profiles[index];
                long owner = 2;
                if (index < initial.Count)
                {
                    owner = 0x200 + index;
                    db.Add(owner, 1, new BlockTableRecord());
                    var pose = initial[index];
                    db.Add(Convert.ToInt64(pose.Handle,16), 2, new BlockReference {
                        BlockTableRecord = new ObjectId(owner), BlockTransform = pose.Matrix,
                        ColorIndex = colors[index]
                    });
                }
                var lo = new Point3d(corners.Min(p => p.X), corners.Min(p => p.Y), 0);
                var hi = new Point3d(corners.Max(p => p.X), corners.Max(p => p.Y), 10);
                db.Add(ids[index], owner, new Solid3d {
                    Edges = Prism(corners), GeometricExtents = new Extents3d(lo,hi)
                });
            }
        }

        void CheckSliderFrame(List<Pose> poses)
        {
            var ghosts = graphics.Active.OfType<BlockReference>().ToArray();
            var rim = Strokes(250).ToArray();
            var core = Strokes(255).ToArray();
            Check(ghosts.Length == 3 && rim.Length == 36 && core.Length == 36,
                  "Missing slider or outline");
            Check(ghosts.Select(g => g.ColorIndex).SequenceEqual(new short[] {4,3,200}),
                  "Ghosts lost cyan, green or purple colors");
            int edge = 0;
            var ids = new[] { 0x33, 0x3A, 0x41 };
            for (int i = 0; i < poses.Count; ++i)
            {
                var matrix = poses[i].Matrix;
                Check(ghosts[i].BlockTransform.IsEqualTo(matrix,default), "Stale slider ghost");
                var solid = (Solid3d)doc.Database.Objects[ids[i]];
                Check(solid.EdgeReads == 1, "Repeated slider edge extraction");
                foreach (var pair in solid.Edges)
                {
                    foreach (var stroke in new[] { rim[edge],core[edge] })
                    {
                        var ends = WorldPoints(stroke);
                        Check(CloseTo(ends[0],pair[0].TransformBy(matrix)) &&
                              CloseTo(ends[1],pair[1].TransformBy(matrix)), "Stale slider edge");
                    }
                    ++edge;
                }
            }
        }

        void RelayBoundary()
        {
            var previous = Relay(18,16,25);
            var accepted = Relay(22,18,27);
            preview.Show(previous);
            CheckSliderFrame(previous);
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                CheckSliderFrame(accepted);
                var red = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                var wedgeCenter = new Point3d(10.5,12,5);
                var wallCenter = new Point3d(50.5,37,5);
                Check(red.Length == 2 &&
                    red.Any(s => Near(wedgeCenter.TransformBy(s.Transform),37.5,36,5)) &&
                    red.Any(s => Near(wallCenter.TransformBy(s.Transform),50.5,37,5)),
                    "Wrong relay highlight or wall moved");
                var lines = graphics.Active.OfType<Line>().Where(l => l.ColorIndex == 1).ToArray();
                Check(lines.Length == 24 && lines.Any(l => l.StartPoint.X < 27 &&
                    Math.Abs(l.StartPoint.Y - 45) < 0.01 && l.EndPoint.X > 48 && l.EndPoint.Y < 24),
                    "Missing highlighted incline on trailing wedge");
                Check(graphics.RegisteredColors.Values.Count(c => c == 30) == MarkerCount(30),
                    "Partial warning in relay redraw");
            };
            Check(preview.ShowBoundary(accepted,"42/41","45",new double[] {48,26,0,48,48,10}),
                  "Relay wall warning unavailable");
            doc.Editor.OnRefresh = null;
            Check(doc.Editor.Refreshes == before+1, "Relay boundary needs one redraw");
            preview.Show(previous);
            CheckSliderFrame(previous);
            Check(graphics.Active.Count == 3 + 2*36, "Relay rollback retained warning graphics");
            var wall = (Solid3d)doc.Database.Objects[0x45];
            Check(wall.EdgeReads == 1 && wall.Transform.IsEqualTo(Matrix3d.Identity,default),
                  "Stationary source was modified");
        }
    }
}
#endif
