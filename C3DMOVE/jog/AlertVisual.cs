using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Preview
    {
        // Independent of the solver. The paths identify two existing solids.
        // Only the marker represents the supplied region, never a new pose.
        sealed class Visual
        {
            internal readonly Entity Item;
            internal bool Displayed;
            internal Visual(Entity item) { Item = item; }
        }

        const short InterferenceColor = 2, HoldColor = 30;
        readonly List<Visual> visuals = new List<Visual>(53);
        readonly List<Extents3d> bodyBounds = new List<Extents3d>(2);
        string firstPath, secondPath, alertKind;
        readonly double[] lastRegion = new double[6];
        int markerStart;
        double markerSize;

        bool ReleaseVisuals(int first)
        {
            for (int i = visuals.Count - 1; i >= first; --i)
            {
                var v = visuals[i];
                if (Release(v.Item, ref v.Displayed)) visuals.RemoveAt(i);
            }
            return visuals.Count == first;
        }

        bool ClearAlert()
        {
            firstPath = secondPath = alertKind = null;
            bodyBounds.Clear();
            return ReleaseVisuals(0);
        }

        void RefreshAlert()
        {
            try
            {
                foreach (var v in visuals) manager.UpdateTransient(v.Item, viewports);
            }
            catch (Exception)
            {
                // Orbit can continue without the optional annotation, provided
                // it could be fully removed. The next alert rebuilds the pair.
                Require(ClearAlert(), "PV_CLEANUP_PENDING");
            }
        }

        void Segment(ref int index, Point3d a, Point3d b, short color, LineWeight weight)
        {
            Line line;
            if (index == visuals.Count)
            {
                line = new Line(a, b);
                visuals.Add(new Visual(line));
                line.LineWeight = weight;
            }
            else
            {
                line = (Line)visuals[index].Item;
                line.StartPoint = a;
                line.EndPoint = b;
            }
            line.ColorIndex = color;
            ++index;
        }

        Point3d[] WireBox(ref int index, Matrix3d world, Point3d c, double x, double y, double z,
                          short color, LineWeight weight)
        {
            var corners = new Point3d[8];
            for (int i = 0; i < 8; ++i)
            {
                var point = new Point3d(c.X + ((i & 1) == 0 ? -x : x),
                                        c.Y + ((i & 2) == 0 ? -y : y),
                                        c.Z + ((i & 4) == 0 ? -z : z));
                corners[i] = point.TransformBy(world);
                for (int bit = 1; bit <= 4; bit *= 2)
                    if ((i & bit) != 0)
                        Segment(ref index, corners[i - bit], corners[i], color, weight);
            }
            return corners;
        }

        // A polyline has actual width in drawing units even with lineweight
        // display disabled. These glyphs use no solid or modeler operations.
        void Stripe(ref int index, Vector3d normal, double elevation, double width, short color,
                    params Point2d[] points)
        {
            bool create = index == visuals.Count;
            if (create) visuals.Add(new Visual(new Polyline(points.Length)));
            var stroke = (Polyline)visuals[index++].Item;
            stroke.Normal = normal;
            stroke.Elevation = elevation;
            for (int i = 0; i < points.Length; ++i)
            {
                if (create) stroke.AddVertexAt(i, points[i], 0, 0, 0);
                else stroke.SetPointAt(i, points[i]);
            }
            stroke.Closed = points.Length > 2;
            stroke.ConstantWidth = width;
            stroke.ColorIndex = color;
        }

        void Locator(ref int index, Point3d center, Vector3d normal, double size, short color)
        {
            // Lightweight polyline vertices are in the entity's own plane.
            var p = center.TransformBy(Matrix3d.WorldToPlane(normal));
            double x = p.X, y = p.Y;
            bool confirmed = color == InterferenceColor;
            double arm = (confirmed ? 0.48 : 0.76) * size;
            double width = (confirmed ? 0.22 : 0.18) * size;
            Stripe(ref index, normal, p.Z, width, color, new Point2d(x-arm, y), new Point2d(x+arm, y));
            Stripe(ref index, normal, p.Z, width, color, new Point2d(x, y-arm), new Point2d(x, y+arm));
            if (confirmed)
                Stripe(ref index, normal, p.Z, width, color, new Point2d(x-size, y),
                       new Point2d(x, y-size), new Point2d(x+size, y), new Point2d(x, y+size));
        }

        void Region(double[] box, short color)
        {
            double x = (box[3] - box[0]) / 2, y = (box[4] - box[1]) / 2, z = (box[5] - box[2]) / 2;
            double a = box[0] + x, b = box[1] + y, c = box[2] + z;
            // Keep even a point or planar contact legible. The three axes
            // extend past the region so their ends can show outside a face.
            double radius = Math.Max(1.3 * Math.Max(x, Math.Max(y, z)), 0.15 * markerSize);
            double min = Math.Max(0.01 * radius, 1e-8);
            foreach (double v in box) min = Math.Max(min, Math.Abs(v) * 1e-14);
            radius = Math.Max(radius, min * 2);
            int n = markerStart;
            WireBox(ref n, Matrix3d.Identity, new Point3d(a, b, c),
                    Math.Max(min, x), Math.Max(min, y), Math.Max(min, z),
                    color, LineWeight.LineWeight070);
            Segment(ref n, new Point3d(a-radius, b, c), new Point3d(a+radius, b, c), color, LineWeight.LineWeight100);
            Segment(ref n, new Point3d(a, b-radius, c), new Point3d(a, b+radius, c), color, LineWeight.LineWeight100);
            Segment(ref n, new Point3d(a, b, c-radius), new Point3d(a, b, c+radius), color, LineWeight.LineWeight100);

            // Keep the locator large enough for even a sliver of overlap.
            // Project it just outside the enclosing red wire bounds in plan
            // and along the longer horizontal span. Main still tests depth.
            bool alongY = y >= x;
            double lateral = alongY ? b : a;
            double extent = Math.Max(min, alongY ? y : x);
            double near = lateral - extent, far = lateral + extent;
            double bottom = c - Math.Max(z, min), top = c + Math.Max(z, min);
            foreach (var body in bodyBounds)
            {
                var lo = body.MinPoint;
                var hi = body.MaxPoint;
                if (a < lo.X || a > hi.X || b < lo.Y || b > hi.Y || c < lo.Z || c > hi.Z) continue;
                bottom = Math.Min(bottom, lo.Z);
                top = Math.Max(top, hi.Z);
                near = Math.Min(near, alongY ? lo.Y : lo.X);
                far = Math.Max(far, alongY ? hi.Y : hi.X);
            }
            double size = Math.Max(0.16 * markerSize, Math.Max(0.24 * radius, 4 * min));
            double pad = Math.Max(0.012 * size, min * 0.25);
            for (int side = -1; side <= 1; side += 2)
            {
                double planeZ = side < 0 ? bottom - pad : top + pad;
                Locator(ref n, new Point3d(a, b, planeZ), new Vector3d(0, 0, side), size, color);
                double plane = side < 0 ? near - pad : far + pad;
                Locator(ref n, alongY ? new Point3d(a, plane, c) : new Point3d(plane, b, c),
                        alongY ? new Vector3d(0, side, 0) : new Vector3d(side, 0, 0), size, color);
            }
        }

        double MarkSolid(Solid3d source, Matrix3d world)
        {
            var ext = source.GeometricExtents;
            var lo = ext.MinPoint;
            var hi = ext.MaxPoint;
            double x = (hi.X - lo.X) / 2, y = (hi.Y - lo.Y) / 2, z = (hi.Z - lo.Z) / 2;
            var center = new Point3d(lo.X + x, lo.Y + y, lo.Z + z);
            var span = 2 * Math.Max(x, Math.Max(y, z));
            Require(x > 0 && y > 0 && z > 0 && !double.IsInfinity(span), "PV_SOLID_BOUNDS");
            var copy = (Solid3d)source.Clone();
            Require(copy != null && copy != source && copy.ObjectId.IsNull, "PV_SOLID_CLONE");
            visuals.Add(new Visual(copy));
            // Reduce coplanar depth ties on the disposable highlight only.
            // Original drawing geometry and pose matrices stay unchanged.
            copy.TransformBy(world * Matrix3d.Scaling(1.0002, center));
            copy.ColorIndex = 1;
            int n = visuals.Count;
            double pad = Math.Min(0.004 * span, 0.2 * Math.Min(x, Math.Min(y, z)));
#if JOG_R10A
            // A wedge's bounding rectangle cuts through the empty side of
            // the incline. Only its actual solid edges can mark the part.
            var actual = LocalEdges(source);
            if (actual != null)
            {
                Matrix3d tint = world * Matrix3d.Scaling(1.0002, center);
                foreach (var e in actual)
                    Segment(ref n, e[0].TransformBy(tint), e[1].TransformBy(tint), 1, LineWeight.LineWeight070);
            }
            // The locator still needs clearance around the complete body.
            // These corners are measurements only, never registered graphics.
            var corners = new Point3d[8];
            for (int j = 0; j < 8; ++j)
                corners[j] = new Point3d(
                    center.X + ((j&1)==0 ? -1 : 1)*(x*1.0002+pad),
                    center.Y + ((j&2)==0 ? -1 : 1)*(y*1.0002+pad),
                    center.Z + ((j&4)==0 ? -1 : 1)*(z*1.0002+pad)).TransformBy(world);
#else
            var corners = WireBox(ref n, world, center, x * 1.0002 + pad, y * 1.0002 + pad,
                                  z * 1.0002 + pad, 1, LineWeight.LineWeight050);
#endif
            var box = new Extents3d(corners[0], corners[0]);
            foreach (var corner in corners) box.AddPoint(corner);
            bodyBounds.Add(box);
            return span * Math.Pow(world.GetDeterminant(), 1.0 / 3.0);
        }

        double ResolveSolid(Transaction tx, ObjectId owner, string path)
        {
            Require(!string.IsNullOrEmpty(path) && path.Length <= 17 * 25, "PV_PATH");
            var handles = path.Split('/');
            Require(handles.Length <= 25, "PV_PATH_DEPTH");
            var world = Matrix3d.Identity;
            var visited = new HashSet<ObjectId> { owner };
            for (int i = 0; i < handles.Length; ++i)
            {
                var id = ResolveHandle(handles[i]);
                var entity = tx.GetObject(id, OpenMode.ForRead) as Entity;
                Require(entity != null && entity.ObjectId == id && entity.OwnerId == owner, "PV_PATH_OWNER");
                if (i == handles.Length - 1)
                {
                    var solid = entity as Solid3d;
                    Require(solid != null && !solid.IsNull && solid.GetRXClass().Name == "AcDb3dSolid",
                            "PV_SOLID_TYPE");
                    return MarkSolid(solid, world);
                }
                var insert = entity as BlockReference;
                Require(insert != null && insert.GetRXClass().Name == "AcDbBlockReference"
                    && insert.AttributeCollection.Count == 0 && !insert.IsDynamicBlock
                    && insert.ExtensionDictionary.IsNull, "PV_PATH_INSERT");
                owner = insert.BlockTableRecord;
                var block = (BlockTableRecord)tx.GetObject(owner, OpenMode.ForRead);
                Require(visited.Add(owner) && !block.IsLayout && !block.IsFromExternalReference
                    && !block.IsFromOverlayReference && !block.IsDependent && !block.IsDynamicBlock,
                    "PV_PATH_DEFINITION");
                var scale = insert.ScaleFactors;
                Require(scale.X > 0 && scale.X == scale.Y && scale.X == scale.Z, "PV_PATH_SCALE");
                // Replace the root matrix exactly once. At sequence zero there
                // is no displayed ghost yet. Descendants remain in local space.
                Matrix3d step = insert.BlockTransform;
                if (i == 0)
                    foreach (var part in parts)
                        if (part.Handle == handles[0])
                        {
                            step = part.Displayed ? part.Ghost.BlockTransform : part.Source;
                            break;
                        }
                world = world * step;
                double det = world.GetDeterminant();
                Require(det > 1e-24 && det < 1e24 && world.IsUniscaledOrtho(), "PV_PATH_TRANSFORM");
            }
            throw new InvalidOperationException("PV_PATH");
        }

        void CaptureAlert(string a, string b)
        {
            Require(a != b, "PV_SAME_PATH");
            using (var tx = db.TransactionManager.StartOpenCloseTransaction())
            {
                var table = (BlockTable)tx.GetObject(db.BlockTableId, OpenMode.ForRead);
                var model = table[BlockTableRecord.ModelSpace];
                Require(db.CurrentSpaceId == model, "PV_MODEL_SPACE");
                markerSize = Math.Min(ResolveSolid(tx, model, a), ResolveSolid(tx, model, b));
                tx.Commit();
            }
            markerStart = visuals.Count;
        }

        internal bool Alert(string kind, string pathA, string pathB, double[] bounds)
        {
            Check();
            Require(ready && !drawing, "PV_NOT_READY");
            drawing = true;
            try
            {
                bool clear = kind == "CLEAR";
                bool reuse = !clear && firstPath != null &&
                    ((pathA == firstPath && pathB == secondPath) || (pathA == secondPath && pathB == firstPath));
                if (!reuse) Require(ClearAlert(), "PV_CLEANUP_PENDING");
                // A transient can keep its registered color in the host's
                // graphics cache. Replace only the marker on a status change,
                // keeping both red bodies in place for a single redraw.
                else if (kind != alertKind) Require(ReleaseVisuals(markerStart), "PV_CLEANUP_PENDING");
                bool ok = true;
                if (!clear)
                {
                    try
                    {
                        Require((kind == "BOUND_HOLD" || kind == "INTERFERENCE")
                            && bounds != null && bounds.Length == 6, "PV_REGION");
                        bool unchanged = reuse && kind == alertKind;
                        for (int i = 0; i < 6; ++i)
                        {
                            Require(Math.Abs(bounds[i]) <= 1e12 && (i >= 3 || bounds[i] <= bounds[i + 3]),
                                    "PV_REGION");
                            unchanged &= bounds[i] == lastRegion[i];
                        }
                        if (unchanged) return true;
                        if (!reuse) CaptureAlert(pathA, pathB);
                        Region(bounds, kind == "INTERFERENCE" ? InterferenceColor : HoldColor);
                        Check();
                        for (int i = reuse ? markerStart : 0; i < visuals.Count; ++i)
                        {
                            var v = visuals[i];
                            Display(v.Item, ref v.Displayed);
                        }
                        firstPath = pathA;
                        secondPath = pathB;
                        alertKind = kind;
                        Array.Copy(bounds, lastRegion, 6);
                        refresh = true;
                    }
                    catch (Exception)
                    {
                        // Optional visualization can fail without affecting a
                        // safety decision. Never tolerate a stale partial pair.
                        Require(ClearAlert(), "PV_CLEANUP_PENDING");
                        ok = false;
                    }
                }
                Check();
                if (refresh)
                {
                    document.Editor.UpdateScreen();
                    refresh = false;
                    Check();
                }
                return ok;
            }
            catch (Exception ex)
            {
                dirty = true;
                if (ex is InvalidOperationException) throw;
                throw new InvalidOperationException("PV_ALERT", ex);
            }
            finally { drawing = false; }
        }
    }
}
