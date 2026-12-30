#if JOG_R19
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Preview
    {
        // Only the two-part spring display uses this compact outline. The
        // checked motion and the identification of the bodies remain in Lisp
        // and the collision DLL. A drawing failure cannot authorize a pose.
        sealed class CamRims
        {
            internal Part Owner;
            internal Point2d[] Ring;
            internal double Low, High, Inradius;
            internal Matrix3d Pose;
            internal int Updates;
            internal List<OutlineEdge> Ordinary;
            internal Polyline Bottom, Top, Mark;
            internal bool BottomShown, TopShown, MarkShown;
        }

        CamRims profile;
        bool profileRead, profileVisible;

        // Match the two complete edge cycles of an upright prism. An analytic
        // cylinder has no vertical edge at every sample and is not a prism.
        static CamRims ProfileEdges(List<Point3d[]> lines)
        {
            int n = lines.Count / 3;
            if (n < 12 || n > 720 || n*3 != lines.Count) return null;
            const double tol = 1e-8;
            double low = double.MaxValue, high = double.MinValue;
            var ring = new List<Point2d>(n);
            foreach (var line in lines)
            {
                Point3d p = line[0], q = line[1];
                if (Math.Abs(p.Z-q.Z) <= tol) continue;
                if (Math.Abs(p.X-q.X) > tol || Math.Abs(p.Y-q.Y) > tol) return null;
                low = Math.Min(low, Math.Min(p.Z,q.Z));
                high = Math.Max(high, Math.Max(p.Z,q.Z));
                ring.Add(new Point2d(p.X,p.Y));
            }
            if (ring.Count != n || !(high-low > tol)) return null;
            ring.Sort((p,q) => Math.Atan2(p.Y,p.X).CompareTo(Math.Atan2(q.Y,q.X)));
            var ids = new Dictionary<Point2d,int>();
            double radius = double.MaxValue;
            for (int i = 0; i < n; ++i)
            {
                var p = ring[i];
                var q = ring[(i+1)%n];
                var r = ring[(i+2)%n];
                double dx = q.X-p.X, dy = q.Y-p.Y, cross = p.X*q.Y-p.Y*q.X;
                if (!(cross > 0 && dx*(r.Y-q.Y) > dy*(r.X-q.X))) return null;
                radius = Math.Min(radius, cross/Math.Sqrt(dx*dx+dy*dy));
                ids.Add(p,i);
            }
            // No chords, repeated edges or missing sides. Use only actual
            // straight BRep segments, never a convex hull or bounding box.
            var seen = new bool[3*n];
            foreach (var line in lines)
            {
                var p = line[0];
                var q = line[1];
                if (!ids.TryGetValue(new Point2d(p.X,p.Y),out int i) ||
                    !ids.TryGetValue(new Point2d(q.X,q.Y),out int j)) return null;
                int k;
                if (Math.Abs(p.Z-q.Z) > tol)
                {
                    if (i != j || Math.Abs(Math.Min(p.Z,q.Z)-low) > tol ||
                        Math.Abs(Math.Max(p.Z,q.Z)-high) > tol) return null;
                    k = 2*n + i;
                }
                else
                {
                    if ((i+1)%n == j) k = i;
                    else if ((j+1)%n == i) k = j;
                    else return null;
                    if (Math.Abs(p.Z-high) <= tol) k += n;
                    else if (Math.Abs(p.Z-low) > tol) return null;
                }
                if (seen[k]) return null;
                seen[k] = true;
            }
            if (!(radius > tol && radius <= 1e12)) return null;
            return new CamRims { Ring = ring.ToArray(), Low = low, High = high, Inradius = radius };
        }

        CamRims ReadProfile()
        {
            if (parts.Count != 2) return null;
            CamRims result = null;
            using (var tx = db.TransactionManager.StartOpenCloseTransaction())
            {
                foreach (var part in parts)
                {
                    var block = part.Ghost;
                    if (!HasVisibleLayer(tx,block) || !block.ExtensionDictionary.IsNull) continue;
                    var def = (BlockTableRecord)tx.GetObject(block.BlockTableRecord, OpenMode.ForRead);
                    Solid3d solid = null;
                    foreach (ObjectId id in def)
                    {
                        if (solid != null) { solid = null; break; }
                        solid = tx.GetObject(id, OpenMode.ForRead) as Solid3d;
                        if (solid == null) break;
                    }
                    if (solid == null || solid.OwnerId != def.ObjectId || !HasVisibleLayer(tx,solid)
                        || solid.GetRXClass().Name != "AcDb3dSolid") continue;
                    var lines = new List<Point3d[]>();
                    if (!OutlineGeometry.Read(solid, 3*720, lines, true)) continue;
                    var candidate = ProfileEdges(lines);
                    if (candidate == null) continue;
                    if (result != null) return null;
                    result = candidate;
                    result.Owner = part;
                }
                tx.Commit();
            }
            return result;
        }

        // Each ring is one lightweight polyline. Transform it in one native
        // call rather than crossing the interop boundary for every corner.
        void Rim(ref Polyline line, ref bool shown, Matrix3d delta, double z,
                 double width, bool mark, bool rebase)
        {
            var points = profile.Ring;
            int count = mark ? 2 : points.Length;
            bool create = line == null;
            if (create)
            {
                line = new Polyline(count);
                line.ColorIndex = (short)(mark ? 40 : 255);
            }
            if (create || rebase)
            {
                line.Elevation = z;
                for (int i = 0; i < count; ++i)
                {
                    Point2d p = mark ? new Point2d(i*0.8*profile.Inradius,0) : points[i];
                    if (create) line.AddVertexAt(i,p,0,0,0);
                    else line.SetPointAt(i,p);
                }
                line.Closed = !mark;
            }
            line.TransformBy(delta);
            line.ConstantWidth = width;
            Display(line,ref shown);
        }

        void DrawProfile(bool active, bool orbit)
        {
            if (!active)
            {
                Require(ClearProfile(), "PV_CLEANUP_PENDING");
                return;
            }
            try
            {
                if (!profileRead)
                {
                    profileRead = true;
                    profile = ReadProfile();
                }
                var c = profile;
                if (c == null) return;
                var part = c.Owner;
                Matrix3d pose = part.Ghost.BlockTransform;
                var a = pose.ToArray();
                Require(Math.Abs(a[10]-1) <= 1e-10 && Math.Abs(a[8])+Math.Abs(a[9]) <= 1e-10,
                        "PV_CAM_PLANE");
                if (profileVisible && !orbit &&
                    pose.IsEqualTo(c.Pose,new Tolerance(1e-12,1e-12))) return;
                if (!profileVisible && part.Edges != null)
                {
                    // Small prisms also fit the old edge budget. Keep their
                    // original local segments for rollback to a plain frame.
                    var original = part.Edges;
                    Require(ReleaseOutline(part), "PV_CLEANUP_PENDING");
                    foreach (var edge in original) edge.Core = edge.Rim = null;
                    c.Ordinary = original;
                    part.OutlineShown = false;
                }
                bool rebase = !profileVisible || (++c.Updates % 512 == 0);
                Matrix3d delta = rebase ? pose : pose*c.Pose.Inverse();
                double bias = 1e-4*Math.Min(c.High-c.Low,c.Inradius);
                double width = pixel > 0 ? Math.Min(2*pixel,0.035*c.Inradius) : 0.015*c.Inradius;
                Rim(ref c.Bottom,ref c.BottomShown,delta,c.Low-bias,width,false,rebase);
                Rim(ref c.Top,ref c.TopShown,delta,c.High+bias,width,false,rebase);
                Rim(ref c.Mark,ref c.MarkShown,delta,c.High+bias,2*width,true,rebase);
                c.Pose = pose;
                profileVisible = true;
            }
            catch (InvalidOperationException ex) when (ex.Message == "PV_CLEANUP_PENDING") { throw; }
            catch (Exception)
            {
                Require(ClearProfile(), "PV_CLEANUP_PENDING");
                profile = null;
            }
        }

        bool ReleaseRim(ref Polyline line, ref bool shown)
        {
            if (line == null) return true;
            if (!Release(line,ref shown)) return false;
            line = null;
            return true;
        }

        bool ClearProfile()
        {
            var c = profile;
            if (c == null) return true;
            bool clean = ReleaseRim(ref c.Mark,ref c.MarkShown);
            clean &= ReleaseRim(ref c.Top,ref c.TopShown);
            clean &= ReleaseRim(ref c.Bottom,ref c.BottomShown);
            if (!clean) return false;
            if (c.Ordinary != null)
            {
                c.Owner.Edges = c.Ordinary;
                c.Ordinary = null;
            }
            profileVisible = false;
            return true;
        }
    }
}
#endif
