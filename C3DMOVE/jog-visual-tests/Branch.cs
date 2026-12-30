#if JOG_R12
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Tests
    {
        // C3DEX11_BRANCH. The cyan box moves right while the green slope
        // rises and the purple slope descends by the same amount.
        static List<Pose> Branch(double drive, double travel) => new List<Pose> {
            new Pose { Handle = "34", Matrix = Translate(drive,0,0) },
            new Pose { Handle = "3B", Matrix = Translate(16,6+travel,0) },
            new Pose { Handle = "42", Matrix = Translate(16,-9-travel,0) }
        };

        static void SetupBranch(Tests t) => SetupSliders(t,Branch(0,0),
            new[] { new Point2d(0,0),new Point2d(12,0),new Point2d(12,10),new Point2d(0,10) },
            new[] { new Point2d(0,7),new Point2d(14,0),new Point2d(14,13),new Point2d(0,13) },
            new[] { new Point2d(0,0),new Point2d(14,0),new Point2d(14,13),new Point2d(0,6) },
            new[] { new Point2d(16,22),new Point2d(30,22),new Point2d(30,26),new Point2d(16,26) });

        void BranchBoundary()
        {
            var previous = Branch(14,2);
            var accepted = Branch(16,3);
            var upper = (Solid3d)doc.Database.Objects[0x3A];
            var stop = (Solid3d)doc.Database.Objects[0x45];
            preview.Show(previous);
            CheckSliderFrame(previous);
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                CheckSliderFrame(accepted);
                // The mock clone shares its original's edge list. Check
                // source identity as well as the positions of both copies.
                var red = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                var b = red.Single(s => s.Edges == upper.Edges);
                var wall = red.Single(s => s.Edges == stop.Edges);
                Check(red.Length == 2 &&
                      Near(new Point3d(7,6.5,5).TransformBy(b.Transform),23,15.5,5) &&
                      Near(new Point3d(23,24,5).TransformBy(wall.Transform),23,24,5),
                      "The upper green branch and fixed stop must be the only highlights");
                var lines = graphics.Active.OfType<Line>().Where(l => l.ColorIndex == 1).ToArray();
                Check(lines.Length == 24 && lines.Any(l => l.StartPoint.X < 16 &&
                      l.StartPoint.Y > 16 && l.EndPoint.X > 30 && l.EndPoint.Y < 9) &&
                      lines.All(l => l.StartPoint.Y > 8.99 && l.EndPoint.Y > 8.99),
                      "Missing upper incline or highlighted lower branch");
                var marker = graphics.Active.OfType<Line>().Where(l => l.ColorIndex == 30)
                    .SelectMany(l => new[] { l.StartPoint,l.EndPoint }).ToArray();
                Check(marker.Length == 2*MarkerLines && graphics.RegisteredColors.Values
                    .Count(c => c == 30) == MarkerCount(30), "Incomplete branch warning");
                var center = new Point3d((marker.Min(p => p.X)+marker.Max(p => p.X))/2,
                    (marker.Min(p => p.Y)+marker.Max(p => p.Y))/2,
                    (marker.Min(p => p.Z)+marker.Max(p => p.Z))/2);
                Check(Near(center,23,22,5), "Warning moved away from upper stop");
            };
            Check(preview.ShowBoundary(accepted,"3B/3A","45",new double[] {16,22,0,30,22,10}),
                  "Upper stop warning unavailable");
            doc.Editor.OnRefresh = null;
            Check(doc.Editor.Refreshes == before+1, "Branch boundary needs one redraw");
            preview.Show(previous);
            CheckSliderFrame(previous);
            Check(graphics.Active.Count == 3 + 2*36, "Branch rollback retained highlights");
            Check(stop.EdgeReads == 1 && stop.Transform.IsEqualTo(Matrix3d.Identity,default),
                  "Stop moved or regenerated");
        }
    }
}
#endif
