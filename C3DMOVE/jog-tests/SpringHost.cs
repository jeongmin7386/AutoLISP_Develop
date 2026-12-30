#if JOG_R18
// Record the geometry produced by the production spring renderer. These
// doubles test ownership, redraws and erasure, not native GS behavior.
using System;
using System.Collections.Generic;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace C3DMove.Jog
{
    internal sealed partial class Preview
    {
        internal static readonly HashSet<Entity> Live = new HashSet<Entity>();
        internal static Entity BlockErase;

        static void Require(bool ok, string reason)
        {
            if (!ok) throw new InvalidOperationException(reason);
        }

        void Display(Entity item, ref bool shown)
        {
            Require(!item.Disposed && (shown ? Live.Contains(item) : Live.Add(item)), "BAD_DRAW");
            ++item.Displays;
            shown = true;
        }

        bool Release(Entity item, ref bool shown)
        {
            if (item == BlockErase) return false;
            Require(!item.Disposed && (!shown || Live.Remove(item)), "BAD_ERASE");
            shown = false;
            item.Disposed = true;
            return true;
        }
    }
}

namespace Autodesk.AutoCAD.Geometry
{
    public readonly struct Point2d
    {
        public readonly double X, Y;
        public Point2d(double x, double y) { X = x; Y = y; }
    }

    public sealed class Point3dCollection : IDisposable
    {
        internal Point3d[] Data;
        public Point3dCollection(Point3d[] a) { Data = (Point3d[])a.Clone(); }
        public void Dispose() { Data = null; }
    }

    public sealed class Int32Collection
    {
        internal readonly int[] Data;
        public Int32Collection(int[] a) { Data = (int[])a.Clone(); }
    }
}

namespace Autodesk.AutoCAD.DatabaseServices
{
    public abstract class Entity
    {
        internal bool Disposed;
        internal int Displays;
        public short ColorIndex;
    }

    public sealed class SubDMesh : Entity
    {
        internal Point3d[] Points;
        internal int[] Faces;
        public void SetSubDMesh(Point3dCollection points, Int32Collection faces, int level)
        {
            if (Disposed || level != 0) throw new InvalidOperationException();
            Points = points.Data;
            Faces = faces.Data;
        }
    }

    public sealed class Polyline : Entity
    {
        internal readonly List<Point2d> Points;
        public double ConstantWidth, Elevation;
        public Polyline(int count) { Points = new List<Point2d>(count); }
        public void AddVertexAt(int i, Point2d pt, double bulge, double start, double end)
        {
            Points.Insert(i, pt);
        }
        public void SetPointAt(int i, Point2d pt) { Points[i] = pt; }
    }
}
#endif
