#if JOG_R10A
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Application = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace C3DMove.Jog
{
    internal sealed partial class Preview
    {
        // Keep only local coordinates from the source transaction. Repeated
        // inserts share the edge data, but never the displayed drawables.
        const int EdgesPerPart = 256, EdgeBudget = 768;
        readonly Dictionary<ObjectId,List<Point3d[]>> edgeCache = new Dictionary<ObjectId,List<Point3d[]>>();
        int edgeCount, inspected;
        Vector3d eye;
        double pixel;

        sealed class OutlineEdge
        {
            internal Point3d A, B;
            internal Polyline Rim, Core;
            internal bool RimVisible, CoreVisible;
        }

        List<Point3d[]> LocalEdges(Solid3d solid)
        {
            if (edgeCache.TryGetValue(solid.ObjectId, out var lines)) return lines;
            if (edgeCache.Count >= 512) return null;
            lines = new List<Point3d[]>();
            try
            {
                if (!OutlineGeometry.Read(solid, EdgesPerPart, lines) || lines.Count == 0)
                    lines = null;
            }
            catch (Exception) { lines = null; }
            edgeCache.Add(solid.ObjectId, lines);
            return lines;
        }

        static bool HasVisibleLayer(Transaction tx, Entity entity)
        {
            if (!entity.Visible) return false;
            if (entity.LayerId.IsNull) return true;
            var layer = tx.GetObject(entity.LayerId, OpenMode.ForRead) as LayerTableRecord;
            return layer != null && !layer.IsOff && !layer.IsFrozen;
        }

        bool ReadDefinition(Transaction tx, BlockTableRecord def, Matrix3d parent, HashSet<ObjectId> stack,
                            List<OutlineEdge> edges)
        {
            if (stack.Count >= 24 || def.IsLayout || def.IsFromExternalReference ||
                def.IsFromOverlayReference || def.IsDependent || def.IsDynamicBlock ||
                !stack.Add(def.ObjectId)) return false;
            foreach (ObjectId id in def)
            {
                if (++inspected > 4096) return false;
                var entity = tx.GetObject(id, OpenMode.ForRead) as Entity;
                if (entity == null || entity.OwnerId != def.ObjectId || !HasVisibleLayer(tx, entity)) continue;
                if (entity is Solid3d solid && solid.GetRXClass().Name == "AcDb3dSolid")
                {
                    var lines = LocalEdges(solid);
                    if (lines == null || edges.Count + lines.Count > EdgesPerPart ||
                        edgeCount + edges.Count + lines.Count > EdgeBudget) return false;
                    foreach (var pair in lines)
                        edges.Add(new OutlineEdge { A = pair[0].TransformBy(parent), B = pair[1].TransformBy(parent) });
                }
                else if (entity is BlockReference child)
                {
                    if (child.IsDynamicBlock || !child.ExtensionDictionary.IsNull ||
                        child.GetRXClass().Name != "AcDbBlockReference") return false;
                    var nested = (BlockTableRecord)tx.GetObject(child.BlockTableRecord, OpenMode.ForRead);
                    if (!ReadDefinition(tx, nested, parent * child.BlockTransform, stack, edges)) return false;
                }
            }
            stack.Remove(def.ObjectId);
            return true;
        }

        void CaptureOutline(Transaction tx, BlockReference root, BlockTableRecord definition, Part part)
        {
            try
            {
                if (edgeCount >= EdgeBudget || inspected >= 4096 || !HasVisibleLayer(tx,root) ||
                    !root.ExtensionDictionary.IsNull) return;
                var edges = new List<OutlineEdge>();
                if (!ReadDefinition(tx, definition, Matrix3d.Identity, new HashSet<ObjectId>(), edges) ||
                    edges.Count == 0) return;
                part.Edges = edges;
                edgeCount += edges.Count;
            }
            catch (Exception) { /* Optional. Keep the complete block preview. */ }
        }

        void ReadOutlineView()
        {
            pixel = 0;
            if (edgeCount == 0) return;
            try
            {
                using (var view = document.Editor.GetCurrentView())
                {
                    var v = view.ViewDirection;
                    double size = Math.Sqrt(v.X*v.X + v.Y*v.Y + v.Z*v.Z);
                    if (!(size > 0) || double.IsInfinity(size)) return;
                    eye = new Vector3d(v.X/size, v.Y/size, v.Z/size);
                    var screen = Application.GetSystemVariable("SCREENSIZE");
                    double height = screen is Point2d p ? p.Y : screen is Point3d q ? q.Y :
                        screen is double[] a && a.Length >= 2 ? a[1] : 0;
                    if (height > 0 && view.Height > 0 && view.Height < 1e12)
                        pixel = view.Height / height;
                }
            }
            catch (Exception) { pixel = 0; }
        }

        // The strip's center line follows the full 3D segment. Its transverse
        // direction is perpendicular to both the edge and the camera. This
        // leaves the Z range intact even for a steeply receding edge.
        static Vector3d StripNormal(Point3d a, Point3d b, Vector3d view, out double length)
        {
            double x = b.X-a.X, y = b.Y-a.Y, z = b.Z-a.Z;
            length = Math.Sqrt(x*x+y*y+z*z);
            Require(length > 1e-12 && length < 1e12, "PV_EDGE_LENGTH");
            x /= length; y /= length; z /= length;
            double dot = x*view.X + y*view.Y + z*view.Z;
            double u = view.X-dot*x, v = view.Y-dot*y, w = view.Z-dot*z;
            double n = Math.Sqrt(u*u+v*v+w*w);
            if (n < 1e-6)
            {
                // End-on. Choose a stable plane that still contains the edge.
                if (Math.Abs(z) < 0.8) { u = y; v = -x; w = 0; }
                else { u = 0; v = z; w = -y; }
                n = Math.Sqrt(u*u+v*v+w*w);
            }
            return new Vector3d(u/n,v/n,w/n);
        }

        void Stroke(ref Polyline line, ref bool visible, short color, Vector3d normal,
                    Point3d a, Point3d b, double width)
        {
            bool create = line == null;
            if (create)
            {
                line = new Polyline(2);
                line.ColorIndex = color;
            }
            line.Normal = normal;
            line.Elevation = a.Z;
            var p = new Point2d(a.X,a.Y);
            var q = new Point2d(b.X,b.Y);
            if (create)
            {
                line.AddVertexAt(0,p,0,0,0);
                line.AddVertexAt(1,q,0,0,0);
            }
            else
            {
                line.SetPointAt(0,p);
                line.SetPointAt(1,q);
            }
            line.ConstantWidth = width;
            Display(line, ref visible);
        }

        // A small depth bias along the view avoids ties with the ghost's
        // surfaces. No screen overlay, no scaling of the underlying model.
        Point3d Lift(Point3d p, double bias) =>
            new Point3d(p.X + eye.X*bias, p.Y + eye.Y*bias, p.Z + eye.Z*bias);

        void DrawOutline(Part part, Matrix3d pose, bool orbit)
        {
            if (part.Edges == null || !part.Displayed) return;
            if (!orbit && part.OutlineShown && pose.IsEqualTo(part.OutlinePose,new Tolerance(1e-12,1e-12))) return;
            try
            {
                Require(pixel > 0, "PV_EDGE_VIEW");
                foreach (var edge in part.Edges)
                {
                    var a = edge.A.TransformBy(pose);
                    var b = edge.B.TransformBy(pose);
                    var normal = StripNormal(a,b,eye,out double length);
                    var plane = Matrix3d.WorldToPlane(normal);
                    // Cap very short segments when zoomed far out.
                    double unit = Math.Min(pixel, 0.12*length);
                    double bias = Math.Min(0.002*unit,1e-5*length);
                    Stroke(ref edge.Rim, ref edge.RimVisible, 250, normal,
                        Lift(a,bias).TransformBy(plane), Lift(b,bias).TransformBy(plane), 3.2*unit);
                    Stroke(ref edge.Core, ref edge.CoreVisible, 255, normal,
                        Lift(a,2*bias).TransformBy(plane), Lift(b,2*bias).TransformBy(plane), 1.5*unit);
                }
                part.OutlinePose = pose;
                part.OutlineShown = true;
            }
            catch (Exception)
            {
                // A failed cosmetic update cannot leave a previous pose on screen.
                Require(ReleaseOutline(part), "PV_CLEANUP_PENDING");
            }
        }

        bool ReleaseOutline(Part part)
        {
            if (part.Edges == null) return true;
            bool clean = true;
            foreach (var edge in part.Edges)
            {
                if (edge.Core != null && !Release(edge.Core,ref edge.CoreVisible)) clean = false;
                if (edge.Rim != null && !Release(edge.Rim,ref edge.RimVisible)) clean = false;
            }
            if (clean) part.Edges = null;
            return clean;
        }
    }
}
#endif
