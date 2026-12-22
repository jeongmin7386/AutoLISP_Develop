using System;
using System.Collections.Generic;
using System.Linq;
using C3DMove.Jog;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

public class Resource : IDisposable
{
    public bool Disposed,Fail;
    public void Dispose()
    {
        if(Disposed)throw new Exception("double dispose");
        Disposed=true;
        if(Fail)throw new Exception("dispose failed");
    }
}
namespace Autodesk.AutoCAD.DatabaseServices
{
    public class Solid3d {
        public bool IsNull,Fail;
        public int Reads, Closed;
        public List<Edge> Edges=new List<Edge>();
    }
}
namespace Autodesk.AutoCAD.BoundaryRepresentation
{
    public class Vertex : Resource
    {
        public bool IsNull;
        public Point3d Point;
    }
    public class Edge : Resource
    {
        public Vertex Vertex1,Vertex2;
        public Curve3d Curve;
    }
    public class Brep : IDisposable
    {
        readonly Solid3d source;
        public Brep(Solid3d solid){source=solid;source.Reads++;}
        public List<Edge> Edges => source.Edges;
        public void Dispose(){source.Closed++;if(source.Fail)throw new Exception("close");}
    }
}
namespace Autodesk.AutoCAD.Geometry
{
    public struct Point3d
    {
        public readonly double X,Y,Z;
        public Point3d(double x,double y=0,double z=0){X=x;Y=y;Z=z;}
        public double DistanceTo(Point3d p)=> Math.Sqrt((X-p.X)*(X-p.X)+(Y-p.Y)*(Y-p.Y)+(Z-p.Z)*(Z-p.Z));
    }
    public class Interval : Resource
    {
        public double LowerBound=0,UpperBound=2*Math.PI;
        public bool IsBounded=true;
    }
    public class Curve3d : Resource
    {
        public Interval Range = new Interval();
        public double Rx=1,Ry=1;
        public bool Bad;
        public int Samples;
        public Interval GetInterval()=>Range;
        public Point3d EvaluatePoint(double t){
            Samples++;
            return Bad && t>0.1 && t<4?new Point3d(double.NaN):new Point3d(Rx*Math.Cos(t),Ry*Math.Sin(t));}
        public bool IsClosed()=>Range.UpperBound==2*Math.PI;
    }
    public class LineSegment3d : Curve3d {}
    public class Line3d : Curve3d {}
    public class CircularArc3d : Curve3d {}
    public class EllipticalArc3d : Curve3d {}
    public class ExternalCurve3d : Curve3d {
        public bool IsLine,IsLineSegment,IsCircularArc,IsEllipticalArc;
    }
}
static class Tests
{
    static int n;
    static void Check(bool valid,string why){if(!valid)throw new Exception(why);}
    static Vertex V(Point3d p)=>new Vertex{Point=p};
    static Edge Line(Curve3d c=null)=>new Edge{Curve=c??new Line3d(),Vertex1=V(new Point3d(1,2,3)),Vertex2=V(new Point3d(6,7,8))};
    static Edge Arc(Curve3d c=null,double end=2*Math.PI,bool reverse=false)
    {
        if(c==null)c=new CircularArc3d();
        c.Range.UpperBound=end;
        var p=V(c.EvaluatePoint(0));var q=V(c.EvaluatePoint(end));
        return new Edge{Curve=c,Vertex1=reverse?q:p,Vertex2=reverse?p:q};
    }
    static void Read(string label,bool expected,int budget,Solid3d solid,Action<List<Point3d[]>> verify=null)
    {
        var segments=new List<Point3d[]>();
        Check(OutlineGeometry.Read(solid,budget,segments)==expected,label);
        Check(solid.Reads==solid.Closed,label+" Brep leaked");
        if(expected)
        {
            Check(segments.Count>0&&segments.Count<=budget&&segments.All(a=>a.Length==2),label+" segment count");
            foreach(var e in solid.Edges){
                Check(e.Disposed&&e.Curve.Disposed&&(e.Vertex1==null||e.Vertex1.Disposed)&&(e.Vertex2==null||e.Vertex2.Disposed),label+" wrapper leak");
            }
            verify?.Invoke(segments);
        }
        else Check(segments.Count==0,label+" stale outline");
        Console.WriteLine("PASS "+label+" segments="+segments.Count);
        n++;
    }
    static Solid3d Solid(params Edge[] edges)=>new Solid3d{Edges=edges.ToList()};
    static void Main()
    {
        Read("empty",false,12,Solid());
        Read("zero budget",false,0,Solid(Line()));
        Read("invalid source",false,2,new Solid3d{IsNull=true});
        Read("bounded lines",true,4,Solid(Line(),Line(new LineSegment3d()),Line(new ExternalCurve3d{IsLine=true}),Line(new ExternalCurve3d{IsLineSegment=true})),s=>Check(s.Count==4&&s.All(t=>t[0].X==1&&t[1].X==6),"line mismatch"));
        Read("unverified curve after real line",false,64,Solid(Line(),Line(new Curve3d())));
        Read("zero chord",false,8,Solid(new Edge{Curve=new Line3d(),Vertex1=V(new Point3d(1)),Vertex2=V(new Point3d(1))}));
        Read("line overrun",false,1,Solid(Line(),Line()));
        Read("circle",true,64,Solid(Arc()),s=>{
            Check(s.Count==64&&s[0][0].DistanceTo(s[63][1])<1e-10,"circle seam");
            for(int i=0;i<64;i++)
            {
                var p=s[i][0]; var q=s[i][1];
                var r=Math.Sqrt((p.X+q.X)*(p.X+q.X)+(p.Y+q.Y)*(p.Y+q.Y))/2;
                Check(r>0.9987&&r<1,"chord midpoint outside");
                if(i>0)Check(p.DistanceTo(s[i-1][1])==0,"gap");
            }
        });
        Read("two circles and axial edge",true,129,Solid(Arc(new ExternalCurve3d{IsCircularArc=true}),Arc(),Line()));
        Read("untrimmed closed circle",true,64,Solid(new Edge{Curve=new CircularArc3d()}));
        Read("reverse quarter",true,16,Solid(Arc(new CircularArc3d{Rx=80,Ry=80},Math.PI/2,true)),s=>Check(s.Count==16,"quarter"));
        Read("ellipse",true,128,Solid(Arc(new EllipticalArc3d{Rx=5,Ry=2})));
        Read("external half ellipse",true,128,Solid(Arc(new ExternalCurve3d{Rx=5,Ry=2,IsEllipticalArc=true},Math.PI)));
        Read("circle budget",false,63,Solid(Arc()));
        Read("partial budget",false,64,Solid(Line(),Arc()));
        var wrong=Arc();wrong.Vertex1.Point=new Point3d(0,2);
        Read("incorrect trim",false,96,Solid(wrong));
        var bad=Arc();bad.Curve.Bad=true;
        Read("nonfinite midpoint",false,96,Solid(bad));
        var loose=Arc();loose.Curve.Range.IsBounded=false;
        Read("unbounded",false,96,Solid(loose));
        var half=Arc(new CircularArc3d(),Math.PI);half.Vertex2=null;
        Read("missing open end",false,96,Solid(half));
        foreach(string release in new[]{"Brep","edge","curve","range","vertex"}){
            var e=Arc();var s=Solid(e);s.Fail=release=="Brep";e.Fail=release=="edge";
            e.Curve.Fail=release=="curve";e.Curve.Range.Fail=release=="range";e.Vertex2.Fail=release=="vertex";
            Read(release+" cleanup",false,65,s);
        }
        Console.WriteLine("Passed "+n+" outline checks");
    }
}
