#if COLLISION_R10
// In-memory topology for testing the read-only classifier. Faces share their
// edges and vertices. No geometry kernel or AutoCAD installation is involved.
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace Autodesk.AutoCAD.Geometry
{
    public class Surface : IDisposable { public void Dispose() {} }
    public class Plane : Surface
    {
        public Point3d PointOnPlane;
        public Vector3d Normal = new Vector3d(0,0,1);
    }
    public class Cylinder : Surface
    {
        public double Radius;
        public Point3d Origin;
        public Vector3d AxisOfSymmetry = new Vector3d(0,0,1);
    }
    public class ExternalSurface : Surface
    {
        public bool IsPlane, IsCylinder, IsNativeSurface;
        public Surface nativeSurface;
    }
    public class ExternalBoundedSurface : Surface
    {
        public bool IsPlane, IsCylinder;
        public Surface BaseSurface;
    }
    public class Curve3d : IDisposable { public void Dispose() {} }
    public class LineSegment3d : Curve3d {}
    public class Line3d : Curve3d {}
    public class ExternalCurve3d : Curve3d { public bool IsLineSegment, IsLine; }
}

namespace Autodesk.AutoCAD.BoundaryRepresentation
{
    public class BrepEntity : IDisposable { public void Dispose() {} }
    public class Vertex : BrepEntity { public Point3d Point; }
    public class Edge : BrepEntity
    {
        public Vertex Vertex1, Vertex2;
        public Curve3d Curve = new LineSegment3d();
    }
    public enum LoopType { LoopExterior, LoopInterior }
    public class BoundaryLoop : BrepEntity
    {
        public LoopType LoopType = LoopType.LoopExterior;
        public readonly List<Edge> Edges = new List<Edge>();
        public readonly List<Vertex> Vertices = new List<Vertex>();
    }
    public class Face : BrepEntity
    {
        public Surface Surface = new Plane();
        public readonly List<BoundaryLoop> Loops = new List<BoundaryLoop>();
    }
    public enum ShellType { ShellExterior, ShellInterior }
    public class Shell : BrepEntity { public ShellType ShellType = ShellType.ShellExterior; }
    public class Complex : BrepEntity {}

    public sealed class Brep : IDisposable
    {
        // A test fixture provides a snapshot of one solid's geometry to each
        // new reader. Count ownership separately from the shared test data.
        public sealed class Topology
        {
            public readonly List<Complex> Complexes = new List<Complex> { new Complex() };
            public readonly List<Shell> Shells = new List<Shell> { new Shell() };
            public readonly List<Vertex> Vertices = new List<Vertex>();
            public readonly List<Edge> Edges = new List<Edge>();
            public readonly List<Face> Faces = new List<Face>();
            public int Reads, Closes;
            public bool FailClose;

            public void AddFace(params int[] ring)
            {
                var loop = new BoundaryLoop();
                for (int i = 0; i < ring.Length; i++)
                {
                    var a = Vertices[ring[i]];
                    var b = Vertices[ring[(i + 1) % ring.Length]];
                    var edge = Edges.Find(e => (e.Vertex1 == a && e.Vertex2 == b) ||
                                               (e.Vertex1 == b && e.Vertex2 == a));
                    if (edge == null)
                    {
                        edge = new Edge { Vertex1 = a, Vertex2 = b };
                        Edges.Add(edge);
                    }
                    loop.Edges.Add(edge);
                    loop.Vertices.Add(a);
                }
                var face = new Face();
                face.Loops.Add(loop);
                Faces.Add(face);
            }
        }

        static readonly ConditionalWeakTable<Entity,Topology> Sources = new ConditionalWeakTable<Entity,Topology>();
        public static Topology Attach(Entity source) => Sources.GetOrCreateValue(source);
        readonly Topology data;
        public Brep(Entity source)
        {
            if (!Sources.TryGetValue(source, out data)) throw new InvalidOperationException("NO_BREP");
            data.Reads++;
        }
        public List<Complex> Complexes => data.Complexes;
        public List<Shell> Shells => data.Shells;
        public List<Vertex> Vertices => data.Vertices;
        public List<Edge> Edges => data.Edges;
        public List<Face> Faces => data.Faces;
        public void Dispose()
        {
            data.Closes++;
            if (data.FailClose) throw new InvalidOperationException("BREP_RELEASE_FAILED");
        }
    }
}
#endif
