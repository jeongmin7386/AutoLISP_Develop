#if JOG_R18
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    // Keep the optional drawing data on the exact frame retained by Session.
    // A failed second input check restores the previous spring and spin too.
    internal sealed class SpringFrame : List<Pose>
    {
        internal readonly double X, Bottom, Top, Z, Radius, Roller, Spin, FaceZ;

        internal SpringFrame(List<Pose> rows, double x, double bottom, double top, double z,
                             double radius, double roller, double spin, double faceZ) : base(rows)
        {
            X = x;
            Bottom = bottom;
            Top = top;
            Z = z;
            Radius = radius;
            Roller = roller;
            Spin = spin;
            FaceZ = faceZ;
        }
    }

    internal sealed partial class Preview
    {
        // WCS geometry. Both objects use the same depth-tested Main display
        // and retryable erase path as the moving blocks. Neither enters a DB.
        SubDMesh coil;
        Polyline spoke;
        bool coilVisible, spokeVisible;
        Point3d[] coilVertices;
        Int32Collection coilFaces;

        // Five turns of octagonal wire. The topology and unit vectors never
        // change as the pitch contracts. Initialize them only on first use.
        static class Helix
        {
            const int Turns = 5, Steps = Turns * 16, Sides = 8;
            internal const int Size = (Steps + 1) * Sides;
            internal static readonly int[] Faces = new int[Steps * Sides * 5 + 2 * (Sides + 1)];
            static readonly double[] Dx = new double[Steps + 1], Dz = new double[Steps + 1];
            static readonly double[] Dr = new double[Sides], Dy = new double[Sides];

            static Helix()
            {
                for (int j = 0; j < Sides; ++j)
                {
                    double angle = 2 * Math.PI * j / Sides;
                    Dr[j] = Math.Cos(angle);
                    Dy[j] = Math.Sin(angle);
                }
                int n = 0;
                for (int i = 0; i <= Steps; ++i)
                {
                    // Start above the contact line on top of the roller.
                    double angle = 2 * Math.PI * Turns * i / Steps;
                    Dx[i] = Math.Sin(angle);
                    Dz[i] = -Math.Cos(angle);
                    if (i == Steps) break;
                    for (int j = 0; j < Sides; ++j)
                    {
                        int a = i * Sides + j, b = i * Sides + (j + 1) % Sides;
                        Faces[n++] = 4;
                        Faces[n++] = a;
                        Faces[n++] = b;
                        Faces[n++] = b + Sides;
                        Faces[n++] = a + Sides;
                    }
                }
                Faces[n++] = Sides;
                for (int j = Sides - 1; j >= 0; --j) Faces[n++] = j;
                Faces[n++] = Sides;
                for (int j = 0; j < Sides; ++j) Faces[n++] = Steps * Sides + j;
            }

            internal static void Fill(Point3d[] points, SpringFrame f)
            {
                double span = f.Top - f.Bottom;
                double wire = Math.Min(0.105 * f.Radius, span / (3.2 * Turns));
                for (int i = 0; i <= Steps; ++i)
                {
                    double y = f.Bottom + wire + (span - 2 * wire) * i / Steps;
                    for (int j = 0; j < Sides; ++j)
                    {
                        double r = f.Radius + wire * Dr[j];
                        points[i * Sides + j] = new Point3d(f.X + r * Dx[i], y + wire * Dy[j],
                                                           f.Z + r * Dz[i]);
                    }
                }
            }
        }

        void DrawSpring(SpringFrame f)
        {
            if (f == null)
            {
                Require(ClearSpring(), "PV_CLEANUP_PENDING");
                return;
            }
            if (coil == null)
            {
                coil = new SubDMesh();
                coil.ColorIndex = 40; // gold
                coilVertices = new Point3d[Helix.Size];
                coilFaces = new Int32Collection(Helix.Faces);
            }
            Helix.Fill(coilVertices, f);
            using (var vertices = new Point3dCollection(coilVertices))
                coil.SetSubDMesh(vertices, coilFaces, 0);
            Display(coil, ref coilVisible);

            if (f.Roller == 0)
            {
                Require(ClearSpoke(), "PV_CLEANUP_PENDING");
                return;
            }
            var center = new Point2d(f.X, f.Bottom - f.Roller);
            double length = 0.85 * f.Roller;
            var tip = new Point2d(center.X + length * Math.Cos(f.Spin),
                                  center.Y + length * Math.Sin(f.Spin));
            if (spoke == null)
            {
                spoke = new Polyline(2);
                spoke.ColorIndex = 40;
                spoke.AddVertexAt(0, center, 0, 0, 0);
                spoke.AddVertexAt(1, tip, 0, 0, 0);
            }
            else
            {
                spoke.SetPointAt(0, center);
                spoke.SetPointAt(1, tip);
            }
            spoke.ConstantWidth = 0.12 * f.Roller;
            spoke.Elevation = f.FaceZ + 0.001 * f.Roller; // avoid coplanar flicker
            Display(spoke, ref spokeVisible);
        }

        void RefreshSpring()
        {
            if (coilVisible) Display(coil, ref coilVisible);
            if (spokeVisible) Display(spoke, ref spokeVisible);
        }

        bool ClearSpoke()
        {
            if (spoke == null) return true;
            if (!Release(spoke, ref spokeVisible)) return false;
            spoke = null;
            return true;
        }

        bool ClearSpring()
        {
            bool cleared = ClearSpoke();
            if (coil == null) return cleared;
            if (!Release(coil, ref coilVisible)) return false;
            coil = null;
            coilVertices = null;
            coilFaces = null;
            return cleared;
        }
    }
}
#endif
