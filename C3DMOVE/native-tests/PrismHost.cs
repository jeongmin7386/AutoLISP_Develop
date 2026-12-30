#if COLLISION_R19
// Straight closed polylines and +Z extrusions for the builder test fixture.
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.BoundaryRepresentation;

namespace Autodesk.AutoCAD.Geometry {
    public struct Point2d {
        public readonly double X,Y;
        public Point2d(double x,double y){X=x;Y=y;}
    }
}
namespace Autodesk.AutoCAD.DatabaseServices {
    public partial class Polyline : IDisposable {
        internal readonly List<Point2d> points=new List<Point2d>();
        public bool Closed;
        public Polyline(){}
        public Polyline(int n){points.Capacity=n;}
        public void AddVertexAt(int i,Point2d p,double bulge,double startWidth,double endWidth){
            if(bulge!=0 || startWidth!=0 || endWidth!=0)throw new InvalidOperationException("not linear");
            points.Insert(i,p);
        }
        public void Dispose(){}
    }
    public class DBObjectCollection : List<DBObject>, IDisposable {
        public void Dispose(){}
    }
    public class Region : DBObject, IDisposable {
        internal Point2d[] points;
        public static DBObjectCollection CreateFromCurves(DBObjectCollection input){
            var line=(Polyline)input.Single();
            if(!line.Closed || line.points.Count<3)throw new InvalidOperationException("invalid region");
            return new DBObjectCollection {new Region{points=line.points.ToArray()}};
        }
        public void Dispose(){}
    }
    public partial class Solid3d {
        public static bool FailExtrude;
        public void Extrude(Region region,double height,double taper) {
            if (FailExtrude) throw new InvalidOperationException("bad extrusion");
            if(!ObjectId.IsNull || height<=0 || taper!=0)throw new InvalidOperationException("extrusion");
            var data=Brep.Attach(this);
            var points=region.points;
            int n=points.Length;
            double twiceArea=0;
            for(int i=0;i<n;i++){
                var p=points[i];var q=points[(i+1)%n];
                twiceArea+=p.X*q.Y-p.Y*q.X;
            }
            MassProperties.Volume=Math.Abs(twiceArea)*.5*height;
            for(int j=0;j<2;j++)
            foreach(var point in points){
                var p=new Point3d(point.X,point.Y,j*height);
                if(data.Vertices.Count==0)GeometricExtents=new Extents3d(p,p);
                else GeometricExtents.AddPoint(p);
                data.Vertices.Add(new Vertex{Point=p});
            }
            data.AddFace(Enumerable.Range(0,n).Reverse().ToArray());
            data.AddFace(Enumerable.Range(n,n).ToArray());
            for(int i=0;i<n;i++) {
                int j=(i+1)%n;
                data.AddFace(i,j,j+n,i+n);
            }
        }
    }
}
#endif
