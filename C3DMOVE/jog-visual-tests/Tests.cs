// dotnet run --project jog-visual-tests
// Executes the production preview and alert code against an in-memory host.
// It checks geometry, drawing mode and ownership, not actual GPU depth rendering.
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.GraphicsInterface;

namespace C3DMove.Jog
{
    internal sealed partial class Tests
    {
        const int MarkerLines = 12 + 3; // Region box and XYZ cross
        static int MarkerCount(short color) => MarkerLines + 4 * (color == 2 ? 3 : 2);
#if JOG_R10A
        // The legacy fixtures give extents only. A failed edge read must
        // never fabricate a red rectangular outline for an unknown solid.
        const int DefaultRedLines = 0;
#else
        const int DefaultRedLines = 24;
#endif
        static int SceneSize(short color) => 3 + DefaultRedLines + MarkerCount(color);

        static void Check(bool result, string message)
        {
            if (!result) throw new Exception(message);
        }

        static void Expect(Action action, string reason)
        {
            try { action(); }
            catch (InvalidOperationException ex) when (ex.Message == reason) { return; }
            throw new Exception("Expected " + reason);
        }

        static Matrix3d Translate(double x, double y, double z) => new Matrix3d(new[] {
            1, 0, 0, x,  0, 1, 0, y,  0, 0, 1, z,  0, 0, 0, 1
        });
        static readonly Matrix3d Initial = Translate(2, 1, 3);
        static readonly Matrix3d Displayed = new Matrix3d(new double[] {
            0, -1, 0, 10,  1, 0, 0, 20,  0, 0, 1, 30,  0, 0, 0, 1
        });
        static List<Pose> Rows(Matrix3d pose) => new List<Pose> { new Pose { Handle = "A", Matrix = pose } };

        readonly Document doc = new Document();
        readonly TransientManager graphics = new TransientManager();
        readonly Preview preview;
        readonly BlockReference source = new BlockReference {
            BlockTableRecord = new ObjectId(3), BlockTransform = Initial, ColorIndex = 4
        };
        readonly Solid3d leaf = new Solid3d {
            GeometricExtents = new Extents3d { MinPoint = new Point3d(1, 2, 3), MaxPoint = new Point3d(3, 6, 9) }
        };
        readonly double[] bounds = { 12, 23, 39, 14, 25, 41 };

        static List<Pose> Pair(Matrix3d a, Matrix3d e) => new List<Pose> {
            new Pose { Handle = "A", Matrix = a }, new Pose { Handle = "E", Matrix = e }
        };

        Tests(bool pair = false, bool chain = false, Action<Tests> arrange = null,
              List<Pose> initialRows = null)
        {
            var db = HostApplicationServices.WorkingDatabase = doc.Database;
            Application.DocumentManager.MdiActiveDocument = doc;
            TransientManager.CurrentTransientManager = graphics;
            db.Add(1, 0, new BlockTable());
            db.Add(2, 1, new BlockTableRecord());
            db.Add(3, 1, new BlockTableRecord());
            db.Add(4, 1, new BlockTableRecord());
            db.Add(7, 0, new ViewportTableRecord());
            // A and E share a definition. B is nested, C is its solid.
            db.Add(0xA, 2, source);
            db.Add(0xB, 3, new BlockReference {
                BlockTableRecord = new ObjectId(4), BlockTransform = Translate(2, -3, 4)
            });
            db.Add(0xC, 4, leaf);
            db.Add(0xD, 2, new Solid3d {
                GeometricExtents = new Extents3d {
                    MinPoint = new Point3d(12, 22, 36), MaxPoint = new Point3d(20, 26, 44)
                }
            });
            db.Add(0xE, 2, new BlockReference {
                BlockTableRecord = new ObjectId(3), BlockTransform = Translate(-10, 0, 0)
            });
            // Slider test, with the same 10 mm size and wall coordinates as example 01.
            db.Add(0xF, 3, new Solid3d {
                GeometricExtents = new Extents3d(new Point3d(0, 0, 0), new Point3d(10, 10, 10))
            });
            db.Add(0xF0, 2, new Solid3d {
                GeometricExtents = new Extents3d(new Point3d(20, 0, 0), new Point3d(30, 10, 10))
            });
            preview = new Preview(doc);
            var start = pair ? Pair(Initial, Translate(-10, 0, 0)) : Rows(Initial);
#if JOG_R9 || JOG_R10
            if (chain)
            {
                start = Chain(0);
                foreach (var row in start)
                    db.Add(Convert.ToInt64(row.Handle, 16), 2, new BlockReference {
                        BlockTableRecord = new ObjectId(3), BlockTransform = row.Matrix
                    });
            }
#endif
            arrange?.Invoke(this);
            preview.Begin(initialRows ?? start);
            Check(db.Watching && Application.DocumentManager.Watching, "Missing document watches");
        }

        bool Alert(string obstacle = "D") => preview.Alert("INTERFERENCE", "A/B/C", obstacle, bounds);
        void Clear() => Check(preview.Alert("CLEAR", "-", "-", new double[6]), "Clear failed");
        BlockReference Ghost => graphics.Active.OfType<BlockReference>().Single();

        void Finish()
        {
            preview.Close();
            preview.Close();
            Check(graphics.MainOnly, "A transient bypassed scene depth");
            Check(graphics.Active.Count == 0 && graphics.RegisteredColors.Count == 0 && graphics.InvalidDisposals == 0
                  && graphics.Allocated.All(e => e.IsDisposed), "Leaked or prematurely disposed transient");
            Check(!doc.Database.Watching && !Application.DocumentManager.Watching, "Leaked event handlers");
            Check(!source.IsDisposed && source.Visible && source.ColorIndex == 4
                  && source.BlockTransform.IsEqualTo(Initial, default)
                  && !leaf.IsDisposed && leaf.ColorIndex == 256
                  && leaf.Transform.IsEqualTo(Matrix3d.Identity, default), "Source modified");
        }

        static bool Near(Point3d p, double x, double y, double z) =>
            Math.Abs(p.X-x) < 1e-8 && Math.Abs(p.Y-y) < 1e-8 && Math.Abs(p.Z-z) < 1e-8;

        static Point3d[] WorldPoints(Polyline stripe)
        {
            var inverse = Matrix3d.WorldToPlane(stripe.Normal).Inverse();
            return stripe.Vertices.Select(p => new Point3d(p.X, p.Y, stripe.Elevation).TransformBy(inverse)).ToArray();
        }

        static Point3d Center(Polyline stripe)
        {
            var points = WorldPoints(stripe);
            return new Point3d(points.Average(p => p.X), points.Average(p => p.Y), points.Average(p => p.Z));
        }

        void Marker(short color, double x, double y, double z)
        {
            var lines = graphics.Active.OfType<Line>().Where(l => l.ColorIndex == color).ToArray();
            Check(lines.Length == MarkerLines, "Missing marker box or cross");
            Check(lines.All(l => !l.StartPoint.Equals(l.EndPoint)), "Zero-length indicator");
            var pts = lines.SelectMany(l => new[] { l.StartPoint, l.EndPoint }).ToArray();
            var center = new Point3d((pts.Min(p => p.X) + pts.Max(p => p.X))/2,
                                     (pts.Min(p => p.Y) + pts.Max(p => p.Y))/2,
                                     (pts.Min(p => p.Z) + pts.Max(p => p.Z))/2);
            Check(Near(center, x, y, z), "Marker not centered on the rejected bounds");
            var stripes = graphics.Active.OfType<Polyline>().ToArray();
            Check(stripes.Length + lines.Length == MarkerCount(color) &&
                  stripes.All(s => s.ColorIndex == color && s.ConstantWidth > 0 &&
                                   s.Vertices.Count == (s.Closed ? 4 : 2)), "Missing wide strokes");
            Check(stripes.Count(s => s.Closed) == (color == 2 ? 4 : 0), "Wrong confirmation symbol");
            Check(graphics.RegisteredColors.All(pair => pair.Key.ColorIndex == pair.Value) &&
                  graphics.RegisteredColors.Values.Count(value => value == color) == MarkerCount(color) &&
                  !graphics.RegisteredColors.Values.Contains((short)(color == 2 ? 30 : 2)), "Stale cached marker color");
        }

        void BoundaryFrame()
        {
            var pose = Translate(7.9, 0, 0);
            var region = new double[] { 18, 0, 0, 20, 10, 10 };
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                Check(graphics.Active.Count == SceneSize(30), "Intermediate boundary frame");
                Check(Ghost.BlockTransform.IsEqualTo(pose, default), "Wrong boundary ghost");
                var solids = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                Check(solids.Length == 2 &&
                      solids.Any(s => Near(new Point3d(5, 5, 5).TransformBy(s.Transform), 12.9, 5, 5)) &&
                      solids.Any(s => Near(new Point3d(25, 5, 5).TransformBy(s.Transform), 25, 5, 5)),
                      "Wrong moving or stationary highlight transform");
                Marker(30, 19, 5, 5);
            };
            Check(preview.ShowBoundary(Rows(pose), "A/F", "F0", region), "Missing boundary marker");
            Check(doc.Editor.Refreshes == before + 1, "Expected one combined redraw");
            doc.Editor.OnRefresh = null;
            // A stopped post-display permit uses the standard Show rollback.
            preview.Show(Rows(Initial));
            Check(graphics.Active.Count == 1 && Ghost.BlockTransform.IsEqualTo(Initial, default),
                  "Boundary rollback retained an annotation");
        }

#if JOG_R8 || JOG_R9 || JOG_R10
        void PairGhosts(double a, double e)
        {
            var ghosts = graphics.Active.OfType<BlockReference>().ToArray();
            Check(ghosts.Length == 2 &&
                  ghosts.Any(g => g.BlockTransform.IsEqualTo(Translate(a,0,0), default)) &&
                  ghosts.Any(g => g.BlockTransform.IsEqualTo(Translate(e,0,0), default)),
                  "Missing or stale pair transforms");
        }

        void PairBoundary(bool wall)
        {
            preview.Show(Pair(Translate(-6,0,0), Translate(6,0,0)));
            Check(preview.Alert("INTERFERENCE", "A/F", "E/F", bounds), "Initial pair marker");
            double[] region = wall ? new double[] { 18,0,0,20,10,10 } : new double[] { 6,0,0,8,10,10 };
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                PairGhosts(-4,8);
                Check(graphics.Active.Count == SceneSize(30) + 1, "Partial pair or stale annotation");
                var copies = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                var center = new Point3d(5,5,5);
                Check(copies.Length == 2 && copies.Any(s => Near(center.TransformBy(s.Transform), 13,5,5)) &&
                      (wall ? copies.Any(s => Near(new Point3d(25,5,5).TransformBy(s.Transform), 25,5,5)) :
                              copies.Any(s => Near(center.TransformBy(s.Transform), 1,5,5))),
                      "Wrong solid instance or pose after the two-part update");
                Marker(30, wall ? 19 : 7,5,5);
            };
            Check(preview.ShowBoundary(Pair(Translate(-4,0,0), Translate(8,0,0)), "E/F",
                                       wall ? "F0" : "A/F", region), "Missing boundary annotation");
            Check(doc.Editor.Refreshes == before + 1, "Multiple redraws for one accepted pair");
            doc.Editor.OnRefresh = null;
            preview.Show(Pair(Translate(-6,0,0), Translate(6,0,0)));
            PairGhosts(-6,6);
            Check(graphics.Active.Count == 2, "Marker retained after pair rollback");
        }

#if JOG_R10
        void WedgeBoundary()
        {
            preview.Show(Pair(Translate(16,0,0), Translate(22,13,0)));
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                var ghosts = graphics.Active.OfType<BlockReference>().ToArray();
                Check(ghosts.Length == 2 && ghosts[0].BlockTransform.IsEqualTo(Translate(20,0,0), default) &&
                        ghosts[1].BlockTransform.IsEqualTo(Translate(22,15,0), default), "Wedge and lift desynchronized");
                var center = new Point3d(5,5,5);
                var red = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                Check(red.Length == 2 && red.Any(s => Near(center.TransformBy(s.Transform), 27,20,5)),
                      "Vertical lift was highlighted at the wrong pose");
            };
            Check(preview.ShowBoundary(Pair(Translate(20,0,0), Translate(22,15,0)), "E/F", "F0",
                  new double[] {22,24.9998,0,30,25,10}), "Upper wall alert missing");
            Check(doc.Editor.Refreshes == before + 1, "Wedge refreshed twice");
            doc.Editor.OnRefresh = null;
        }
#endif
        void PairUnavailable()
        {
            // Two ghosts and the first highlighted solid register before
            // failure. Only the two accepted ghosts may survive cleanup.
            graphics.RejectAdd = 4;
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                PairGhosts(-4,8);
                Check(graphics.Active.Count == 2, "Partially displayed annotation");
            };
            Check(!preview.ShowBoundary(Pair(Translate(-4,0,0),Translate(8,0,0)),
                                        "E/F", "A/F", bounds), "Unavailable marker reported as drawn");
            Check(doc.Editor.Refreshes == before + 1, "Missing or repeated redraw on partial failure");
            doc.Editor.OnRefresh = null;
        }
#endif

#if JOG_R9 || JOG_R10
        // Sixteen instances share definition 3. In descending handle order,
        // the last instance 101 starts at x=0 facing a fixed wall at x=20.
        static List<Pose> Chain(int shift) => Enumerable.Range(0, 16)
            .Select(i => new Pose {
                Handle = (0x110 - i).ToString("X"), Matrix = Translate(12 * (i - 15) + shift, 0, 0)
            }).ToList();

        void VerifyChain(int shift)
        {
            var ghosts = graphics.Active.OfType<BlockReference>().ToArray();
            Check(ghosts.Length == 16, "Partial chain");
            int index = 0;
            foreach (var pose in Chain(shift))
                Check(ghosts[index++].BlockTransform.IsEqualTo(pose.Matrix, default), "Stale chain position");
        }

        void ChainBoundary(bool wall)
        {
            preview.Show(Chain(6));
            VerifyChain(6);
            Check(preview.Alert("INTERFERENCE", "101/F", "F0", bounds), "Initial marker unavailable");
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                VerifyChain(8);
                Check(graphics.Active.Count == SceneSize(30) + 15, "Incomplete or stale annotation");
                var red = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
                var center = new Point3d(5,5,5);
                Check(red.Length == 2 && red.Any(s => Near(center.TransformBy(s.Transform), wall ? 13 : 1,5,5)) &&
                      (wall ? red.Any(s => Near(new Point3d(25,5,5).TransformBy(s.Transform), 25,5,5)) :
                              red.Any(s => Near(center.TransformBy(s.Transform), -11,5,5))),
                      "Wrong chain members highlighted");
                Marker(30, wall ? 19 : -5,5,5);
            };
            var region = wall ? new double[] { 18,0,0,20,10,10 } : new double[] { -6,0,0,-4,10,10 };
            Check(preview.ShowBoundary(Chain(8), wall ? "F0" : "102/F", wall ? "101/F" : "103/F", region),
                  "Chain annotation unavailable");
            Check(doc.Editor.Refreshes == before + 1, "Multiple redraws in a chain frame");
            doc.Editor.OnRefresh = null;
            preview.Show(Chain(6));
            Check(graphics.Active.Count == 16, "Annotation remained after rollback");
            VerifyChain(6);
        }

        void ChainOrder()
        {
            preview.Show(Chain(6));
            int before = doc.Editor.Refreshes;
            var wrong = Chain(8);
            wrong.Reverse(14,2);
            Expect(() => preview.ShowBoundary(wrong, "101/F", "F0", bounds), "PV_ORDER");
            Check(before == doc.Editor.Refreshes, "Out-of-order chain was redrawn");
            VerifyChain(6);
        }

        void ChainUnavailable()
        {
            graphics.RejectAdd = 18;
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                VerifyChain(8);
                Check(graphics.Active.Count == 16, "Partial chain alert left behind");
            };
            Check(!preview.ShowBoundary(Chain(8), "101/F", "F0", bounds), "Unavailable marker accepted");
            Check(doc.Editor.Refreshes == before + 1, "Repeated or missing redraw");
            doc.Editor.OnRefresh = null;
        }
#endif

        void ReplaceWithBoundary()
        {
            preview.Show(Rows(Initial));
            Check(Alert(), "Initial yellow alert");
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                Check(Ghost.BlockTransform.IsEqualTo(Displayed, default), "Stale boundary pose");
                Check(graphics.Active.Count == SceneSize(30), "Stale or missing marker");
                Marker(30, 13, 24, 40);
            };
            Check(preview.ShowBoundary(Rows(Displayed), "D", "A/B/C", bounds), "Replacement failed");
            Check(doc.Editor.Refreshes == before + 1, "Multiple redraws on replacement");
            doc.Editor.OnRefresh = null;
        }

        void BoundaryMarkerUnavailable()
        {
            graphics.RejectAdd = 2; // Moving ghost succeeds, first red solid fails.
            int before = doc.Editor.Refreshes;
            doc.Editor.OnRefresh = () => {
                Check(graphics.Active.Count == 1 && Ghost.BlockTransform.IsEqualTo(Displayed, default),
                      "Unavailable alert must retain exactly the final safe pose");
            };
            Check(!preview.ShowBoundary(Rows(Displayed), "A/B/C", "D", bounds), "Unexpected marker");
            Check(doc.Editor.Refreshes == before + 1, "Lost deferred pose redraw");
            doc.Editor.OnRefresh = null;
        }

        void BoundarySourceChange()
        {
            doc.Editor.OnRefresh = () => doc.Database.Modify(leaf);
            Expect(() => preview.ShowBoundary(Rows(Displayed), "A/B/C", "D", bounds), "PV_SOURCE_CHANGED");
            Expect(preview.Check, "PV_SOURCE_CHANGED");
            doc.Editor.OnRefresh = null;
        }

        void AtSafePose()
        {
            Check(Alert(), "Initial alert failed");
            var red = graphics.Active.OfType<Solid3d>().Where(s => s.ColorIndex == 1).ToArray();
            Check(red.Length == 2 && graphics.Active.OfType<Line>().Count(l => l.ColorIndex == 1) == DefaultRedLines,
                  "Wrong number of highlighted solids or edge lines");
            var local = new Point3d(2, 4, 6);
            Check(red.Any(s => Near(local.TransformBy(s.Transform), 6, 2, 13)), "Initial nested pose");
            Clear();
            Check(graphics.Active.Count == 0, "Created a moving ghost before Show");
            preview.Show(Rows(Displayed));
            Check(Alert(), "Alert at displayed pose");
            Check(Ghost.BlockTransform.IsEqualTo(Displayed, default) && Ghost.ColorIndex == 4, "Ghost changed");
            var solids = graphics.Active.OfType<Solid3d>().ToArray();
            // B maps the local center to (4,1,10). The shown +90-degree rotation
            // and translation map it to (9,24,40). Rejected bounds center on (13,24,40).
            var shown = solids.Single(s => Near(local.TransformBy(s.Transform), 9, 24, 40));
            Check(Near(new Point3d(3, 4, 6).TransformBy(shown.Transform), 9, 25.0002, 40), "Rotation or expansion");
            Check(solids.Any(s => Near(new Point3d(16, 24, 40).TransformBy(s.Transform), 16, 24, 40)),
                  "Static obstacle moved");
            Marker(2, 13, 24, 40);
        }

        void EnclosedPoint()
        {
            preview.Show(Rows(Displayed));
            var point = new double[] { 16, 24, 39, 16, 24, 39 };
            Check(preview.Alert("INTERFERENCE", "A/B/C", "D", point), "Contact inside obstacle");
            Marker(2, 16, 24, 39);
            // D spans Z=36..44. The central marker alone would be hidden.
            var ticks = graphics.Active.OfType<Polyline>().Where(s => s.Normal.Z != 0).Select(Center).ToArray();
            Check(ticks.Count(p => p.Z > 44) == 3 && ticks.Count(p => p.Z < 36) == 3,
                  "Missing locator above or below the obstacle");
            Check(ticks.All(p => Near(p, 16, 24, p.Z)), "Misplaced projected marker");
        }

        void ThinOverlapChangesColor()
        {
            preview.Show(Rows(Translate(9, 0, 0)));
            var thin = new double[] { 20, 0, 0, 20.001, 10, 10 };
            Check(preview.Alert("BOUND_HOLD", "A/F", "F0", thin), "Initial hold");
            Marker(30, 20.0005, 5, 5);
            var bodies = graphics.Active.Where(e => e.ColorIndex == 1).ToArray();
            var orange = graphics.Active.Where(e => e.ColorIndex == 30).ToArray();
            Check(graphics.Active.Count == SceneSize(30) && bodies.Length == 2 + DefaultRedLines, "Unexpected hold scene");
            int refreshes = doc.Editor.Refreshes;
            Check(preview.Alert("INTERFERENCE", "F0", "A/F", thin), "Confirmation at unchanged bounds");
            Marker(2, 20.0005, 5, 5);
            Check(orange.All(e => e.IsDisposed) && bodies.All(graphics.Active.Contains) &&
                  graphics.Active.Count == SceneSize(2) && doc.Editor.Refreshes == refreshes + 1,
                  "Replaced the bodies, kept orange, or flashed an empty frame");
            var diamonds = graphics.Active.OfType<Polyline>().Where(s => s.Closed).ToArray();
            foreach (var diamond in diamonds)
            {
                var center = Center(diamond);
                var pts = WorldPoints(diamond);
                Check(diamond.ConstantWidth >= 0.3 && pts.Max(p => p.X) - pts.Min(p => p.X) >= 3.0,
                      "Thin overlap produced a hairline locator");
                if (diamond.Normal.Z != 0)
                    Check(Near(center, 20.0005, 5, center.Z) && (center.Z < -0.001 || center.Z > 10.001),
                          "Plan locator is hidden in the red highlight");
                else
                    Check(Near(center, 20.0005, center.Y, 5) && (center.Y < -0.001 || center.Y > 10.001),
                          "Side locator is hidden in the red highlight");
            }
            Check(diamonds.Select(s => s.Normal).Distinct().Count() == 4, "Missing outward projection");
            int allocations = graphics.Allocated.Count;
            int attempts = graphics.Attempts;
            graphics.Updated.Clear();
            preview.ViewChange(() => doc.Database.Modify(doc.Database.Objects[7]));
            Check(graphics.Updated.Count == SceneSize(2) && diamonds.All(graphics.Updated.Contains), "Orbit lost yellow");
            var rotated = new double[] { 20, 0, 0, 30, 0.001, 10 };
            Check(preview.Alert("INTERFERENCE", "A/F", "F0", rotated), "Reorient locator");
            Marker(2, 25, 0.0005, 5);
            Check(diamonds.Count(s => s.Normal.X != 0 &&
                   Near(Center(s), Center(s).X, 0.0005, 5)) == 2, "No X-side locator for Y-thin region");
            Check(graphics.Allocated.Count == allocations && graphics.Attempts == attempts, "Rebuilt moving marker");
            for (int i = 0; i < 8; ++i)
            {
                bool hit = i % 2 != 0;
                Check(preview.Alert(hit ? "INTERFERENCE" : "BOUND_HOLD", "A/F", "F0", thin), "Switch status");
                Marker((short)(hit ? 2 : 30), 20.0005, 5, 5);
                Check(bodies.All(graphics.Active.Contains) &&
                      graphics.Allocated.Count(e => !e.IsDisposed) == graphics.Active.Count, "Graphics accumulated");
            }
        }

        void SwitchFailure()
        {
            preview.Show(Rows(Displayed));
            Check(preview.Alert("BOUND_HOLD", "A/B/C", "D", bounds), "Initial hold");
            graphics.RejectAdd = graphics.Attempts + MarkerCount(2);
            Check(!Alert() && graphics.Active.Count == 1, "Failed yellow registration left stale data");
            Check(preview.Alert("BOUND_HOLD", "A/B/C", "D", bounds), "Restore hold");
            var retained = graphics.RejectErase = graphics.Active.OfType<Polyline>().First();
            Expect(() => Alert(), "PV_CLEANUP_PENDING");
            Check(!retained.IsDisposed && graphics.Active.Contains(retained) &&
                  !graphics.RegisteredColors.Values.Contains((short)2), "Mixed orange and yellow after failed erase");
            Expect(preview.Close, "PV_CLEANUP_PENDING");
            Check(graphics.Active.Single() == retained && !retained.IsDisposed, "Lost cleanup ownership");
            graphics.RejectErase = null;
        }

        void RepeatReplaceOrbit()
        {
            preview.Show(Rows(Displayed));
            Check(Alert(), "First alert");
            int allocations = graphics.Allocated.Count, attempts = graphics.Attempts;
            int refreshes = doc.Editor.Refreshes;
            for (int i = 0; i < 50; i++) Check(Alert(), "Repeated alert");
            Check(preview.Alert("INTERFERENCE", "D", "A/B/C", bounds), "Pair order changed");
            Check(graphics.Attempts == attempts && graphics.Allocated.Count == allocations, "Rebuilt unchanged alert");
            Check(doc.Editor.Refreshes == refreshes, "Repainted unchanged alert");
            graphics.Updated.Clear();
            Check(preview.Alert("INTERFERENCE", "A/B/C", "D", new double[] {14,21,37,16,23,39}), "Changed bounds");
            Marker(2, 15, 22, 38);
            Check(graphics.Allocated.Count == allocations && graphics.Updated.Count == MarkerCount(2)
                  && graphics.Updated.All(e => e.ColorIndex == 2), "Rebuilt pair for marker update");
            graphics.Updated.Clear();
            preview.ViewChange(() => doc.Database.Modify(doc.Database.Objects[7]));
            Check(graphics.Updated.Count == SceneSize(2) && graphics.Active.All(graphics.Updated.Contains), "Orbit lost graphics");
            var previous = graphics.Active.OfType<Solid3d>().ToArray();
            Check(Alert("E/B/C"), "Repeated definition under another root");
            Check(graphics.Active.Count == SceneSize(2) && previous.All(e => e.IsDisposed), "Stale pair");
            Check(graphics.Active.OfType<Solid3d>().Any(s =>
                Near(new Point3d(2, 4, 6).TransformBy(s.Transform), -6, 1, 10)), "Wrong instance transform");
            preview.Show(Rows(Initial));
            Check(graphics.Active.Count == 1 && Ghost.BlockTransform.IsEqualTo(Initial, default), "Stale alert on Show");
            Clear();
        }

        void BrokenPath()
        {
            preview.Show(Rows(Displayed));
            Check(Alert(), "Valid pair");
            Check(!Alert("A/C") && graphics.Active.Count == 1, "Skipped intermediate owner accepted");
            Check(!Alert("FF") && graphics.Active.Count == 1, "Missing solid accepted");
            Check(Alert(), "Valid pair could not recover");
        }

        void AddFailure()
        {
            preview.Show(Rows(Displayed));
            graphics.RejectAdd = graphics.Attempts + 8;
            Check(!Alert() && graphics.Active.Count == 1, "Partial alert leaked after rejected add");
            graphics.ThrowAfterAdd = graphics.Attempts + SceneSize(2) - 2;
            Check(!Alert() && graphics.Active.Count == 1, "Registration before throw was lost");
            Check(Alert(), "Recovery after failed registration");
        }

        void UpdateFailure()
        {
            preview.Show(Rows(Displayed));
            Check(Alert(), "Alert before orbit");
            graphics.RejectUpdate = graphics.Active.OfType<Solid3d>().Last();
            preview.ViewChange(() => doc.Database.Modify(doc.Database.Objects[7]));
            Check(graphics.Active.Count == 1 && Alert(), "Failed orbit update left stale graphics");
            graphics.RejectUpdate = graphics.Active.OfType<Polyline>().Last();
            Check(!preview.Alert("INTERFERENCE", "A/B/C", "D", new double[] {14,21,37,16,23,39}),
                  "Failed marker update acknowledged");
            Check(graphics.Active.Count == 1 && Ghost.BlockTransform.IsEqualTo(Displayed, default),
                  "Failed marker update disturbed the accepted pose");
        }

        void RetryClose()
        {
            preview.Show(Rows(Displayed));
            Check(Alert(), "Alert before close");
            var marker = graphics.RejectErase = graphics.Active.Last(e => e is Line && e.ColorIndex == 2);
            Expect(preview.Close, "PV_CLEANUP_PENDING");
            Check(graphics.Active.Single() == marker && !marker.IsDisposed, "Disposed registered marker");
            graphics.RejectErase = null;
            doc.Editor.OnRefresh = () => throw new ArgumentException("Refresh failure");
            Expect(preview.Close, "PV_CLEANUP_PENDING");
            Check(marker.IsDisposed && graphics.Active.Count == 0, "Erase retry failed");
            doc.Editor.OnRefresh = null;
        }

        void BlockedClear()
        {
            preview.Show(Rows(Displayed));
            Check(Alert(), "Alert before replacement");
            graphics.RejectErase = graphics.Active.OfType<Solid3d>().First();
            Expect(() => preview.Show(Rows(Initial)), "PV_CLEANUP_PENDING");
            Check(Ghost.BlockTransform.IsEqualTo(Displayed, default), "Advanced pose with incomplete cleanup");
            graphics.RejectErase = null;
        }

        void SourceChange()
        {
            preview.Show(Rows(Displayed));
            doc.Editor.OnRefresh = () => doc.Database.Modify(leaf);
            Expect(() => Alert(), "PV_SOURCE_CHANGED");
            Expect(preview.Check, "PV_SOURCE_CHANGED");
            doc.Editor.OnRefresh = null;
        }

        static void Main()
        {
            Action<Tests>[] cases = { t => t.BoundaryFrame(), t => t.ReplaceWithBoundary(),
                t => t.BoundaryMarkerUnavailable(), t => t.BoundarySourceChange(),
                t => t.AtSafePose(), t => t.EnclosedPoint(), t => t.RepeatReplaceOrbit(),
                t => t.ThinOverlapChangesColor(), t => t.SwitchFailure(), t => t.BrokenPath(),
                t => t.AddFailure(), t => t.UpdateFailure(), t => t.RetryClose(),
                t => t.BlockedClear(), t => t.SourceChange() };
            foreach (var run in cases)
            {
                var test = new Tests();
                run(test);
                test.Finish();
            }
            int count = cases.Length;
#if JOG_R8 || JOG_R9 || JOG_R10
            foreach (Action<Tests> run in new Action<Tests>[] {
#if JOG_R10
                t => t.WedgeBoundary(),
#endif
                t => t.PairBoundary(false), t => t.PairBoundary(true), t => t.PairUnavailable() })
            {
                var test = new Tests(true);
                run(test);
                test.Finish();
                count++;
            }
#endif
#if JOG_R9 || JOG_R10
            foreach (Action<Tests> run in new Action<Tests>[] {
                t => t.ChainBoundary(false), t => t.ChainBoundary(true),
                t => t.ChainOrder(), t => t.ChainUnavailable() })
            {
                var test = new Tests(chain: true);
                run(test);
                test.Finish();
                count++;
            }
#endif
#if JOG_R10A
            count += RunOutlines();
#if JOG_R19
            count += RunProfiles();
#endif
#endif
#if JOG_R11 || JOG_R12
            var relay = new Tests(arrange: SetupRelay, initialRows: Relay(0,12,24));
            relay.RelayBoundary();
            relay.Finish();
            count++;
#endif
#if JOG_R12
            var branch = new Tests(arrange: SetupBranch, initialRows: Branch(0,0));
            branch.BranchBoundary();
            branch.Finish();
            count++;
#endif
            Console.WriteLine($"Preview and alert visuals: {count} offline scenarios passed");
        }
    }
}
