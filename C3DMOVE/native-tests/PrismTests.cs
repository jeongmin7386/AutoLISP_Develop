#if COLLISION_R19
using System;
using System.Linq;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static Brep.Topology PrismFixture(Point3d[] ring, Matrix3d? world=null)
    {
        double sum=0;
        for(int i=0;i<ring.Length;i++) {
            var p=ring[i]; var q=ring[(i+1)%ring.Length];
            sum+=p.X*q.Y-q.X*p.Y;
        }
        return Prism(ring.SelectMany(p=>new[]{p.X,p.Y}).ToArray(),5*Math.Abs(sum),world);
    }

    static object ReadProfile(Brep.Topology mesh, string path=RampPath)
    {
        Solid3d.FailClone=Solid3d.FailTransform=Solid3d.ForceKernelFailure=true;
        var row=Collision2022.Prism(new ResultBuffer(new TypedValue((int)LispDataType.Text,path)));
        Check(Solid3d.Kernel==0 && Solid3d.Transforms==0 && Solid3d.Clones==0 && Solid3d.Created==0,
              "unexpected drawing changes");
        Check(mesh.Reads==mesh.Closes && db.Closed==1,"unreleased topology or transaction");
        return row;
    }

    static Point3d[] CheckProfile(Brep.Topology mesh,Point3d[] expected,double low=0,double high=10)
    {
        var result=ReadProfile(mesh);
        var row=result as ResultBuffer;
        int n=expected.Length;
        Check(row!=null && row.Count==n+5 &&
              row[0].TypeCode==(int)LispDataType.ListBegin && row[n+4].TypeCode==(int)LispDataType.ListEnd &&
              row[1].TypeCode==(int)LispDataType.Text && (string)row[1].Value=="PRISM" &&
              row[2].TypeCode==(int)LispDataType.Double && row[3].TypeCode==(int)LispDataType.Double &&
              Math.Abs((double)row[2].Value-low)<1e-9 && Math.Abs((double)row[3].Value-high)<1e-9,
              "bad PRISM reply "+result);
        var pts=new Point3d[n];
        for(int i=0;i<n;i++){
            Check(row[4+i].TypeCode==(int)LispDataType.Point3d,"point type");
            pts[i]=(Point3d)row[4+i].Value;
        }
        int first=Array.FindIndex(pts,p=>SamePoint(p,expected[0]));
        Check(first>=0,"missing first point");
        for(int i=0;i<n;i++) Check(SamePoint(pts[(first+i)%n],expected[i]),"wrong order or projection");
        Check(db.Commits==1,"transaction not committed");
        return pts;
    }

    static void CasesPrism()
    {
        foreach(int count in new[]{12,360,720})
            Run("PRISM ordered CCW, arbitrary enumeration, scan and track "+count,()=>{
                var ring=TrackCurve(count,14,9);
                var mesh=PrismFixture(ring.Reverse().ToArray());
                mesh.Vertices.Reverse();
                mesh.Faces.Reverse();
                foreach(var face in mesh.Faces) {
                    face.Surface=new ExternalBoundedSurface{IsPlane=true};
                    face.Loops[0].Edges.Reverse();
                }
                foreach(var edge in mesh.Edges)edge.Curve=new ExternalCurve3d{IsLine=true};
                var points=CheckProfile(mesh,ring);
                var inventory=Rows(Selected("A2"),0,1);
                Check(inventory.ContainsKey(RampPath),"inventory lost high facet count");
                TrackNear(TrackRead(points,0,0)[0],9,"home contact");
            });
        Run("PRISM scaled rotated translated WCS",()=>{
            var ring=TrackLobes();
            var world=new Matrix3d(new double[]{1.2,-1.6,0,35, 1.6,1.2,0,-15, 0,0,2,-4, 0,0,0,1});
            var mesh=PrismFixture(ring,world);
            ((BlockReference)db.Objects[0xA2]).ScaleFactors=new Vector3d(2,2,2);
            var expected=ring.Select(p=>p.TransformBy(world)).Select(p=>new Point3d(p.X,p.Y,0)).ToArray();
            CheckProfile(mesh,expected,-4,16);
        });
        foreach(int count in new[]{11,721})
            Run("PRISM rejects vertex count "+count,()=>{
                Check(ReadProfile(PrismFixture(TrackCurve(count,14,9)))==null,"count");
            });
        Run("PRISM rejects concavity with correct volume",()=>{
            var ring=TrackCurve(20,14,9);
            ring[2]=new Point3d(1,1,0);
            Check(ReadProfile(PrismFixture(ring))==null,"concavity");
        });
        foreach(string defect in new[]{"void","nonplanar","arc","missing edge","repeat edge","diagonal",
            "hole","repeat face","cap","shell","complex","intermediate z","shifted top","volume","bounds"})
            Run("PRISM rejects "+defect,()=>{
                var mesh=PrismFixture(TrackCurve(20,14,9));
                var solid=(Solid3d)db.Objects[0xA3];
                switch(defect){
                    case "void": mesh.Shells.Add(new Shell{ShellType=ShellType.ShellInterior});break;
                    case "nonplanar":mesh.Faces[3].Surface=new Cylinder();break;
                    case "arc":mesh.Edges[5].Curve=new Curve3d();break;
                    case "missing edge":mesh.Edges.RemoveAt(0);break;
                    case "repeat edge":mesh.Edges[4]=mesh.Edges[5];break;
                    case "diagonal":mesh.Edges[2].Vertex1=mesh.Vertices[5];break;
                    case "hole":mesh.Faces[0].Loops.Add(new BoundaryLoop{LoopType=LoopType.LoopInterior});break;
                    case "repeat face":mesh.Faces[4]=mesh.Faces[3];break;
                    case "cap":mesh.Faces[0].Loops[0].Edges.RemoveAt(2);break;
                    case "shell":mesh.Shells.Clear();break;
                    case "complex":mesh.Complexes.Add(new Complex());break;
                    case "intermediate z":mesh.Vertices[20].Point=new Point3d(14,0,9);break;
                    case "shifted top":mesh.Vertices[20].Point=new Point3d(13.9,0,10);break;
                    case "volume":solid.MassProperties.Volume*=.999;break;
                    case "bounds":solid.GeometricExtents.MaxPoint=new Point3d(13,9,10);break;
                }
                Check(ReadProfile(mesh)==null && db.Commits==1,"bad shape accepted");
            });
        Run("PRISM rejects invalid arguments before transaction",()=>{
            var path=new TypedValue((int)LispDataType.Text,RampPath);
            FailClosed(Collision2022.Prism(null));
            FailClosed(Collision2022.Prism(new ResultBuffer(path,path)));
            Check(db.Read.Count==0 && db.Closed==0,"invalid argument read");
        });
        Run("PRISM requires path owner",()=>{
            var mesh=PrismFixture(TrackCurve(12,14,9));
            FailClosed(ReadProfile(mesh,"A2/2A"));
            Check(mesh.Reads==0 && db.Commits==0,"changed owner");
        });
        foreach (string failure in new[] {"BRep","commit","release"})
            Run("PRISM fails closed on "+failure,()=>{
                var mesh=PrismFixture(TrackCurve(12,14,9));
                mesh.FailClose=failure=="BRep";
                db.FailCommit=failure=="commit";
                db.FailClose=failure=="release";
                var result=ReadProfile(mesh);
                FailClosed(result);
                Check(((string)result).Contains("STAGE="+(mesh.FailClose?"PRISM_TOPOLOGY":"READ_COMMIT")+" "+RampPath),
                      "missing error details");
            });
    }
}
#endif
