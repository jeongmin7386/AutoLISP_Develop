#if JOG_R10A
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Br = Autodesk.AutoCAD.BoundaryRepresentation;

namespace C3DMove.Jog
{
    // Read the definition's local edges. The preview supplies all placement
    // transforms later, without keeping any native BRep object alive.
    internal static class OutlineGeometry
    {
        static bool Valid(Point3d p) =>
            Math.Abs(p.X) <= 1e12 && Math.Abs(p.Y) <= 1e12 && Math.Abs(p.Z) <= 1e12;

        static bool Add(Point3d a, Point3d b, int budget, List<Point3d[]> segments)
        {
            if (segments.Count >= budget || !Valid(a) || !Valid(b) || a.DistanceTo(b) <= 1e-10)
                return false;
            segments.Add(new[] { a, b });
            return true;
        }

        // Only analytic circular and elliptical arcs reach this routine. Test
        // the original trimmed curve, including its periodic seam. The midpoint
        // error limit gives 64 segments for a full, uniformly parameterized
        // circle. Do not relax it or bridge the remaining arc to fit a budget.
        static bool Subdivide(Curve3d curve, double lo, Point3d a, double hi, Point3d b,
                              int depth, int budget, List<Point3d[]> segments)
        {
            if (depth > 12 || segments.Count >= budget) return false;
            double t = lo + (hi-lo)*0.5;
            if (!(lo < t && t < hi)) return false;
            var mid = curve.EvaluatePoint(t);
            if (!Valid(mid)) return false;
            var chordMid = new Point3d((a.X+b.X)*0.5, (a.Y+b.Y)*0.5, (a.Z+b.Z)*0.5);
            if (depth > 0 && mid.DistanceTo(chordMid) <= a.DistanceTo(b)/72.0)
                return Add(a,b,budget,segments);
            return Subdivide(curve,lo,a,t,mid,depth+1,budget,segments) &&
                   Subdivide(curve,t,mid,hi,b,depth+1,budget,segments);
        }

        static bool ReadEdge(Br.Edge edge, int budget, List<Point3d[]> segments, bool straightOnly)
        {
            if (segments.Count >= budget) return false;
            using (var curve = edge.Curve)
            using (var first = edge.Vertex1)
            using (var last = edge.Vertex2)
            {
                var external = curve as ExternalCurve3d;
                bool hasFirst = first != null && !first.IsNull;
                bool hasLast = last != null && !last.IsNull;
                if (curve is LineSegment3d || curve is Line3d ||
                    (external != null && (external.IsLineSegment || external.IsLine)))
                    return hasFirst && hasLast && Add(first.Point,last.Point,budget,segments);

                if (straightOnly) return false;
                if (!(curve is CircularArc3d || curve is EllipticalArc3d ||
                      (external != null && (external.IsCircularArc || external.IsEllipticalArc))))
                    return false;
                using (var range = curve.GetInterval())
                {
                    if (!range.IsBounded) return false;
                    double lo = range.LowerBound, hi = range.UpperBound;
                    if (!(hi > lo) || double.IsInfinity(hi-lo)) return false;
                    var a = curve.EvaluatePoint(lo);
                    var b = curve.EvaluatePoint(hi);
                    if (!Valid(a) || !Valid(b)) return false;
                    // BRep and curve orientation can be opposite. Reject an
                    // untrimmed curve if it disagrees with the actual edge.
                    if (hasFirst && hasLast)
                    {
                        var p = first.Point;
                        var q = last.Point;
                        if (!Valid(p) || !Valid(q) ||
                            !((a.DistanceTo(p) <= 1e-7 && b.DistanceTo(q) <= 1e-7) ||
                              (a.DistanceTo(q) <= 1e-7 && b.DistanceTo(p) <= 1e-7))) return false;
                    }
                    else if (hasFirst || hasLast || !curve.IsClosed() || a.DistanceTo(b) > 1e-7)
                        return false;
                    return Subdivide(curve,lo,a,hi,b,0,budget,segments);
                }
            }
        }

        internal static bool Read(Solid3d solid, int budget, List<Point3d[]> segments, bool straightOnly = false)
        {
            if (segments == null) return false;
            bool complete = false;
            try
            {
                if (segments.Count != 0 || budget <= 0 || solid == null || solid.IsNull) return false;
                using (var brep = new Br.Brep(solid))
                    foreach (Br.Edge edge in brep.Edges)
                    using (edge)
                        if (!ReadEdge(edge,budget,segments,straightOnly)) return false;
                complete = segments.Count != 0;
                return complete;
            }
            catch (Exception) { return false; }
            finally { if (!complete) segments.Clear(); }
        }
    }
}
#endif
