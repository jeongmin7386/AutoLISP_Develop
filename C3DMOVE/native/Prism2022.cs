#if COLLISION_R19
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using Br = Autodesk.AutoCAD.BoundaryRepresentation;

namespace C3DMove
{
    public static partial class Collision2022
    {
        // Inspect the exact planar topology of one solid. A convex hull alone
        // would hide concavities, holes and features between the two caps.
        sealed class PrismShape
        {
            const int MinCorners = 12, MaxCorners = 720;
            readonly Matrix3d world;
            readonly List<Point3d> ring = new List<Point3d>();
            double low, high, xyTolerance, zTolerance;
            int[] byX;

            internal PrismShape(Matrix3d placement) { world = placement; }

            static double Cross(Point3d p, Point3d q, Point3d r) =>
                (q.X-p.X)*(r.Y-q.Y) - (q.Y-p.Y)*(r.X-q.X);

            static bool Left(Point3d p, Point3d q, Point3d r)
            {
                double a = Math.Abs(q.X-p.X)+Math.Abs(q.Y-p.Y);
                double b = Math.Abs(r.X-q.X)+Math.Abs(r.Y-q.Y);
                return Cross(p,q,r) > 1e-11*a*b;
            }

            void PushCorner(Point3d p, int floor)
            {
                while (ring.Count >= floor && !Left(ring[ring.Count-2],ring[ring.Count-1],p))
                    ring.RemoveAt(ring.Count-1);
                ring.Add(p);
            }

            // IDs 0..n-1 are lower vertices, n..2n-1 their corresponding upper
            // vertices. A nearby but ambiguous match must fail even at a seam.
            int VertexId(Point3d p)
            {
                if (!(Math.Abs(p.X) <= Limit && Math.Abs(p.Y) <= Limit && Math.Abs(p.Z) <= Limit)) return -1;
                int n = ring.Count, first = 0, last = n;
                int offset = Math.Abs(p.Z-low) <= zTolerance ? 0 :
                             Math.Abs(p.Z-high) <= zTolerance ? n : -1;
                if (offset < 0) return -1;
                while (first < last)
                {
                    int mid = (first+last)/2;
                    if (ring[byX[mid]].X < p.X-xyTolerance) first = mid+1;
                    else last = mid;
                }
                int found = -1;
                for (int k = first; k < n; k++)
                {
                    int i = byX[k];
                    if (ring[i].X > p.X+xyTolerance) break;
                    if (Math.Abs(p.Y-ring[i].Y) <= xyTolerance)
                    {
                        if (found >= 0) return -1;
                        found = offset+i;
                    }
                }
                return found;
            }

            bool Rings(Br.Brep brep, Extents3d bounds, double volume)
            {
                var points = new List<Point3d>();
                double xmin = Limit, xmax = -Limit, ymin = Limit, ymax = -Limit;
                low = Limit; high = -Limit;
                foreach (Br.Vertex vertex in brep.Vertices)
                using (vertex)
                {
                    if (points.Count >= 2*MaxCorners) return false;
                    Point3d p = vertex.Point.TransformBy(world);
                    if (!(Math.Abs(p.X) <= Limit && Math.Abs(p.Y) <= Limit && Math.Abs(p.Z) <= Limit))
                        return false;
                    xmin = Math.Min(xmin,p.X); xmax = Math.Max(xmax,p.X);
                    ymin = Math.Min(ymin,p.Y); ymax = Math.Max(ymax,p.Y);
                    low = Math.Min(low,p.Z); high = Math.Max(high,p.Z);
                    points.Add(p);
                }
                int n = points.Count/2;
                double span = Math.Max(xmax-xmin,ymax-ymin), height = high-low;
                if (n < MinCorners || points.Count != 2*n ||
                    !ResolvedSpan(xmin,xmax) || !ResolvedSpan(ymin,ymax) || !ResolvedSpan(low,high) ||
                    Math.Min(Math.Min(xmax-xmin,ymax-ymin),height) < .001 ||
                    Math.Max(span,height) > 1e6) return false;
                // The scanner may conservatively bound a rotated INSERT,
                // but none of the measured solid may lie outside that box.
                var lo = bounds.MinPoint;
                var hi = bounds.MaxPoint;
                if (!(lo.X <= xmin+1e-8 && xmax <= hi.X+1e-8 &&
                      lo.Y <= ymin+1e-8 && ymax <= hi.Y+1e-8 &&
                      lo.Z <= low+1e-8 && high <= hi.Z+1e-8)) return false;
                xyTolerance = Math.Min(1e-8, Math.Max(1e-10,span*1e-10));
                zTolerance = Math.Min(1e-8, Math.Max(1e-10,height*1e-10));
                var bottom = new List<Point3d>();
                foreach (Point3d p in points)
                    if (p.Z-low <= zTolerance) bottom.Add(new Point3d(p.X,p.Y,0));
                    else if (high-p.Z > zTolerance) return false;
                if (bottom.Count != n) return false;

                // Monotone chain in WCS XY. No discarded point, extra point
                // on a straight edge or repeated corner is permitted.
                bottom.Sort((p,q) => p.X == q.X ? p.Y.CompareTo(q.Y) : p.X.CompareTo(q.X));
                foreach (Point3d p in bottom) PushCorner(p,2);
                int floor = ring.Count+1;
                for (int i = n-2; i >= 0; --i) PushCorner(bottom[i],floor);
                ring.RemoveAt(ring.Count-1);
                if (ring.Count != n) return false;
                byX = new int[n];
                for (int i = 0; i < n; ++i)
                {
                    byX[i] = i;
                    if (!Left(ring[i],ring[(i+1)%n],ring[(i+2)%n])) return false;
                }
                Array.Sort(byX,(i,j) => ring[i].X.CompareTo(ring[j].X));
                var seen = new bool[2*n];
                foreach (Point3d p in points)
                {
                    int i = VertexId(p);
                    if (i < 0 || seen[i]) return false;
                    seen[i] = true;
                }

                // Sum positive triangles relative to one corner so a translated
                // INSERT does not lose area to cancellation about the WCS origin.
                double twiceArea = 0;
                for (int i = 1; i < n-1; i++) twiceArea += Cross(ring[0],ring[i],ring[i+1]);
                double expected = .5*twiceArea*height;
                return expected > 0 && Math.Abs(expected-volume) <= 1e-9*expected;
            }

            // Edges are numbered lower ring, upper ring, vertical generators.
            int EdgeId(Br.Edge edge)
            {
                using (var a = edge.Vertex1)
                using (var b = edge.Vertex2)
                {
                    if (a == null || b == null) return -1;
                    int i = VertexId(a.Point.TransformBy(world));
                    int j = VertexId(b.Point.TransformBy(world));
                    int n = ring.Count;
                    if (i < 0 || j < 0 || i == j) return -1;
                    if (i/n != j/n) return i%n == j%n ? 2*n+i%n : -1;
                    if ((i+1)%n == j%n) return i;
                    if ((j+1)%n == i%n) return j;
                    return -1;
                }
            }

            bool Edges(Br.Brep brep)
            {
                var seen = new bool[3*ring.Count];
                int count = 0;
                foreach (Br.Edge edge in brep.Edges)
                using (edge)
                {
                    if (++count > seen.Length) return false;
                    using (var curve = edge.Curve)
                        if (!(curve is LineSegment3d || curve is Line3d ||
                              (curve is ExternalCurve3d ext && (ext.IsLineSegment || ext.IsLine)))) return false;
                    int id = EdgeId(edge);
                    if (id < 0 || seen[id]) return false;
                    seen[id] = true;
                }
                return count == seen.Length;
            }

            // A cap has one complete ring. Each side must use a pair of
            // corresponding ring edges and precisely their two generators.
            int FaceId(Br.Face face)
            {
                using (var s = face.Surface)
                    if (!(s is Plane || (s is ExternalBoundedSurface bounded && bounded.IsPlane) ||
                          (s is ExternalSurface external && external.IsPlane))) return -1;
                var edges = new HashSet<int>();
                int n = ring.Count, bottom = 0, top = 0, side = -1, loops = 0;
                foreach (Br.BoundaryLoop loop in face.Loops)
                using (loop)
                {
                    if (++loops > 1 || loop.LoopType != Br.LoopType.LoopExterior) return -1;
                    foreach (Br.Edge edge in loop.Edges)
                    using (edge)
                    {
                        int id = EdgeId(edge);
                        if (id < 0 || !edges.Add(id) || edges.Count > n) return -1;
                        if (id < n) { bottom++; side = id; }
                        else if (id < 2*n) top++;
                    }
                }
                if (edges.Count == n && bottom == n) return n;
                if (edges.Count == n && top == n) return n+1;
                return edges.Count == 4 && bottom == 1 && top == 1 &&
                       edges.Contains(n+side) && edges.Contains(2*n+side) &&
                       edges.Contains(2*n+(side+1)%n) ? side : -1;
            }

            internal bool Verify(Solid3d solid, Extents3d bounds, double volume, out Point3d[] points,
                                 out double zMin, out double zMax)
            {
                points = null;
                zMin = zMax = 0;
                using (var body = new Br.Brep(solid))
                {
                    int parts = 0, shells = 0;
                    foreach (Br.Complex part in body.Complexes)
                    using (part)
                        if (++parts > 1) return false;
                    foreach (Br.Shell shell in body.Shells)
                    using (shell)
                        if (++shells > 1 || shell.ShellType != Br.ShellType.ShellExterior) return false;
                    if (parts != 1 || shells != 1 || !Rings(body,bounds,volume) || !Edges(body)) return false;
                    var seen = new bool[ring.Count+2];
                    int count = 0;
                    foreach (Br.Face face in body.Faces)
                    using (face)
                    {
                        if (++count > seen.Length) return false;
                        int id = FaceId(face);
                        if (id < 0 || seen[id]) return false;
                        seen[id] = true;
                    }
                    if (count != seen.Length) return false;
                }
                points = ring.ToArray();
                zMin = low;
                zMax = high;
                return true;
            }
        }

        static bool VerifyPrism(Solid3d solid, Matrix3d world, out Point3d[] ring,
                                out double zMin, out double zMax)
        {
            double volume = ValidateSolid(solid)*world.GetDeterminant();
            return new PrismShape(world).Verify(solid,Bounds(solid,world),volume,out ring,out zMin,out zMax);
        }

        [LispFunction("C3D_CI22_PRISM" + Abi)]
        public static object Prism(ResultBuffer args)
        {
            string stage = "INPUT", detail = "";
            try
            {
                string[] path = null;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(path == null,"PRISM_ARGUMENTS");
                        path = Path(arg);
                        detail = " " + arg.Value;
                    }
                Require(path != null,"PRISM_ARGUMENTS");
                Database db = ActiveDatabase();
                Point3d[] ring;
                double low, high;
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    stage = "RESOLVE_PRISM";
                    var solid = Resolve(tx,db,ModelSpace(tx,db),path,Matrix3d.Identity,
                                        out Matrix3d world,out Extents3d bounds,out double volume);
                    stage = "PRISM_TOPOLOGY";
                    bool verified = new PrismShape(world).Verify(solid,bounds,volume,out ring,out low,out high);
                    stage = "READ_COMMIT";
                    tx.Commit();
                    if (!verified) return null;
                }
                var values = new TypedValue[ring.Length+5];
                values[0] = new TypedValue((int)LispDataType.ListBegin);
                values[1] = new TypedValue((int)LispDataType.Text,"PRISM");
                values[2] = new TypedValue((int)LispDataType.Double,low);
                values[3] = new TypedValue((int)LispDataType.Double,high);
                for (int i = 0; i < ring.Length; i++)
                    values[4+i] = new TypedValue((int)LispDataType.Point3d,ring[i]);
                values[values.Length-1] = new TypedValue((int)LispDataType.ListEnd);
                return new ResultBuffer(values);
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + detail; }
        }
    }
}
#endif
