#if COLLISION_R17
using System;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Runtime;
using Br = Autodesk.AutoCAD.BoundaryRepresentation;
using Ge = Autodesk.AutoCAD.Geometry;

namespace C3DMove
{
    public static partial class Collision2022
    {
        // A closed, single exterior shell supported only by two horizontal
        // planes and one circular cylinder can enclose only the full drum.
        // Seam splits on the cylindrical surface are harmless. Holes, slots,
        // partial revolutions and fillets require other supporting faces.
        sealed class CylinderShape
        {
            int caps, sides;
            double z0, z1, x, y, radius;

            static bool Vertical(Ge.Vector3d v) =>
                Math.Abs(v.X) <= 1e-12 && Math.Abs(v.Y) <= 1e-12 &&
                Math.Abs(Math.Abs(v.Z) - 1) <= 1e-12;

            bool Support(Ge.Surface s, int depth)
            {
                // Face.Surface may wrap the analytic support. Avoid converting
                // NURBS or approximating a circle from sampled points.
                if (depth > 2) return false;
                if (s is Ge.ExternalBoundedSurface bounded)
                {
                    if (!(bounded.IsPlane || bounded.IsCylinder)) return false;
                    using (var baseSurface = bounded.BaseSurface)
                        return Support(baseSurface, depth+1);
                }
                if (s is Ge.ExternalSurface external)
                {
                    if (!(external.IsPlane || external.IsCylinder) || !external.IsNativeSurface)
                        return false;
                    using (var native = external.nativeSurface)
                        return Support(native, depth+1);
                }
                if (s is Ge.Plane plane)
                {
                    if (++caps > 2 || !Vertical(plane.Normal)) return false;
                    if (caps == 1) z0 = plane.PointOnPlane.Z;
                    else z1 = plane.PointOnPlane.Z;
                    return true;
                }
                if (!(s is Ge.Cylinder cylinder) || ++sides > 8 ||
                    !Vertical(cylinder.AxisOfSymmetry)) return false;
                Ge.Point3d center = cylinder.Origin;
                if (sides == 1)
                {
                    x = center.X;
                    y = center.Y;
                    radius = cylinder.Radius;
                    return radius > 0 && radius <= 1e9;
                }
                double eps = 1e-11 * radius;
                return Math.Abs(center.X-x) <= eps && Math.Abs(center.Y-y) <= eps &&
                       Math.Abs(cylinder.Radius-radius) <= eps;
            }

            bool Read(Br.Brep body)
            {
                int complexes = 0, shells = 0;
                foreach (Br.Complex part in body.Complexes)
                using (part)
                    if (++complexes > 1) return false;
                foreach (Br.Shell shell in body.Shells)
                using (shell)
                    if (++shells > 1 || shell.ShellType != Br.ShellType.ShellExterior) return false;
                if (complexes != 1 || shells != 1) return false;
                foreach (Br.Face face in body.Faces)
                using (face)
                using (var surface = face.Surface)
                    if (!Support(surface, 0)) return false;
                return caps == 2 && sides > 0;
            }

            // Restrict both the definition and the final placement to Z axes.
            // Descend has already checked ownership and positive uniform scale.
            static bool Placement(Ge.Matrix3d transform, out double scale)
            {
                var m = transform.ToArray();
                scale = m[10];
                double eps = scale * 1e-12;
                return scale >= .001 && scale <= 1000 &&
                       Math.Abs(m[2]) <= eps && Math.Abs(m[6]) <= eps &&
                       Math.Abs(m[8]) <= eps && Math.Abs(m[9]) <= eps &&
                       Math.Abs(m[0]-m[5]) <= eps && Math.Abs(m[1]+m[4]) <= eps &&
                       Math.Abs(m[0]*m[0]+m[4]*m[4]-scale*scale) <= eps*scale;
            }

            internal bool Verify(Solid3d solid, Ge.Matrix3d world, Extents3d bounds, double volume,
                                 out Ge.Point3d bottom, out Ge.Point3d top, out double r)
            {
                bottom = top = default(Ge.Point3d);
                r = 0;
                if (!Placement(world, out double scale)) return false;
                using (var body = new Br.Brep(solid))
                    if (!Read(body)) return false;

                double low = Math.Min(z0,z1), high = Math.Max(z0,z1), h = high-low;
                r = scale*radius;
                if (!(r >= .001 && r <= 1e6 && scale*h >= .001 && scale*h <= 1e6 &&
                      radius <= 1e4*h && h <= 1e4*radius &&
                      ResolvedSpan(x-radius,x+radius) && ResolvedSpan(y-radius,y+radius) &&
                      ResolvedSpan(low,high))) return false;

                // Independent integral checks catch missing material and invalid
                // topology. Area and centroid are in definition coordinates.
                double expectedVolume = Math.PI*r*r*(scale*h);
                double expectedArea = 2*Math.PI*radius*(radius+h);
                var center = solid.MassProperties.Centroid;
                double eps = 1e-8*Math.Min(radius,h);
                if (!(Math.Abs(volume-expectedVolume) <= 1e-9*expectedVolume &&
                      Math.Abs(solid.Area-expectedArea) <= 1e-9*expectedArea &&
                      Math.Abs(center.X-x) <= eps && Math.Abs(center.Y-y) <= eps &&
                      Math.Abs(center.Z-(low+h*.5)) <= eps)) return false;

                bottom = new Ge.Point3d(x,y,low).TransformBy(world);
                var upper = new Ge.Point3d(x,y,high).TransformBy(world);
                top = new Ge.Point3d(bottom.X,bottom.Y,upper.Z);
                // Scan encloses transformed corners of a local AABB and can
                // therefore overestimate XY spans for a rotated INSERT.
                var lo = bounds.MinPoint;
                var hi = bounds.MaxPoint;
                eps *= scale;
                return ResolvedSpan(bottom.X-r,bottom.X+r) && ResolvedSpan(bottom.Y-r,bottom.Y+r) &&
                       ResolvedSpan(bottom.Z,top.Z) &&
                       Math.Abs(upper.X-bottom.X) <= eps && Math.Abs(upper.Y-bottom.Y) <= eps &&
                       lo.X <= bottom.X-r+eps && hi.X >= bottom.X+r-eps &&
                       lo.Y <= bottom.Y-r+eps && hi.Y >= bottom.Y+r-eps &&
                       lo.Z <= bottom.Z+eps && hi.Z >= top.Z-eps;
            }
        }

        [LispFunction("C3D_CI22_CYLINDER" + Abi)]
        public static object Cylinder(ResultBuffer args)
        {
            string stage = "INPUT", detail = "";
            try
            {
                string[] path = null;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(path == null, "CYLINDER_ARGUMENTS");
                        path = Path(arg);
                        detail = " " + arg.Value;
                    }
                Require(path != null, "CYLINDER_ARGUMENTS");
                Database db = ActiveDatabase();
                Ge.Point3d bottom, top;
                double radius;
                bool verified;
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    stage = "RESOLVE_CYLINDER";
                    var solid = Resolve(tx, db, ModelSpace(tx,db), path, Ge.Matrix3d.Identity,
                                        out Ge.Matrix3d world, out Extents3d bounds, out double volume);
                    stage = "CYLINDER_TOPOLOGY";
                    verified = new CylinderShape().Verify(solid,world,bounds,volume,
                                                          out bottom,out top,out radius);
                    stage = "READ_COMMIT";
                    tx.Commit();
                }
                if (!verified) return null;
                return new ResultBuffer(
                    new TypedValue((int)LispDataType.ListBegin),
                    new TypedValue((int)LispDataType.Text,"CYLINDER"),
                    new TypedValue((int)LispDataType.Point3d,bottom),
                    new TypedValue((int)LispDataType.Point3d,top),
                    new TypedValue((int)LispDataType.Double,radius),
                    new TypedValue((int)LispDataType.ListEnd));
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage + detail; }
        }
    }
}
#endif
