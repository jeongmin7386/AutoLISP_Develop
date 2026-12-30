using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;

// Pure isolated test doubles. Geometry is limited to boxes transformed by quarter turns and translations.
namespace Autodesk.AutoCAD.Runtime {
    public class CommandClassAttribute : Attribute { public CommandClassAttribute(Type type) {} }
    public class LispFunctionAttribute : Attribute {
        public string Name;
        public LispFunctionAttribute(string name) { Name=name; }
    }
    public enum ErrorStatus { GeneralModelingFailure, InvalidInput }
    public class Exception : System.Exception {
        public ErrorStatus ErrorStatus { get; }
        public Exception(ErrorStatus status=ErrorStatus.GeneralModelingFailure) : base(status.ToString()) { ErrorStatus=status; }
    }
    public enum LispDataType { ListBegin=5016, ListEnd=5017, Double=5001, Text=5005, Point3d=5009, Int16=5003, Int32=5010 }
    public class RXClass { public string Name, DxfName; }
}
namespace Autodesk.AutoCAD.ApplicationServices.Core {
    public class Doc { public Database Database; }
    public class Manager { public Doc MdiActiveDocument = new Doc(); }
    public static class Application {
        public static Manager DocumentManager = new Manager();
        public static object GetSystemVariable(string key) {
            if (key=="ACADVER") return "24.1s";
            if (key=="CVPORT") return 2;
            if (key=="BLOCKEDITOR") return 0;
            if (key=="REFEDITNAME") return "";
            throw new ArgumentException(key);
        }
    }
}
namespace Autodesk.AutoCAD.Geometry {
    public struct Point3d {
        public readonly double X,Y,Z;
        public Point3d(double x,double y,double z){ X=x;Y=y;Z=z; }
        public Point3d TransformBy(Matrix3d m) {
            var a=m.Data;
            return new Point3d(a[0]*X+a[1]*Y+a[2]*Z+a[3], a[4]*X+a[5]*Y+a[6]*Z+a[7], a[8]*X+a[9]*Y+a[10]*Z+a[11]);
        }
    }
    public struct Vector3d {
        public readonly double X,Y,Z;
        public Vector3d(double x,double y,double z){ X=x;Y=y;Z=z; }
    }
    public struct Tolerance { public Tolerance(double a,double b) {} }
    public struct Matrix3d {
        public readonly double[] Data;
        public Matrix3d(double[] data){ Data=data; }
        public double[] ToArray() => (double[])Data.Clone();
        public static Matrix3d Identity => new Matrix3d(new double[]{1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1});
        public static Matrix3d Displacement(Vector3d v) { var m=Identity; m.Data[3]=v.X;m.Data[7]=v.Y;m.Data[11]=v.Z;return m; }
        public static Matrix3d operator *(Matrix3d a,Matrix3d b) {
            var x=new double[16];
            for(int i=0;i<4;i++)for(int j=0;j<4;j++)for(int k=0;k<4;k++)x[4*i+j]+=a.Data[4*i+k]*b.Data[4*k+j];
            return new Matrix3d(x);
        }
        public double GetDeterminant(){
            var a=Data;return a[0]*(a[5]*a[10]-a[6]*a[9])-a[1]*(a[4]*a[10]-a[6]*a[8])+a[2]*(a[4]*a[9]-a[5]*a[8]);
        }
        public bool IsUniscaledOrtho(Tolerance t = default(Tolerance)){
            double norm=0;
            for(int i=0;i<3;i++)for(int j=0;j<=i;j++){
                double dot=0;for(int k=0;k<3;k++)dot+=Data[4*i+k]*Data[4*j+k];
                if(i==0)norm=dot;
                if(Math.Abs(dot-(i==j?norm:0))>1e-8)return false;
            }
            return true;
        }
    }
}
namespace Autodesk.AutoCAD.DatabaseServices {
    public struct TypedValue {
        public int TypeCode;
        public object Value;
        public TypedValue(int c,object v=null){ TypeCode=c;Value=v; }
    }
    public class ResultBuffer : List<TypedValue> {
        public ResultBuffer(params TypedValue[] args) : base(args){}
        public ResultBuffer AsArray()=>this;
    }
    public struct Handle {
        public long Value;
        public Handle(long n){Value=n;}
        public override string ToString()=>Value.ToString("X");
    }
    public struct ObjectId {
        public long Value;
        public ObjectId(long n){ Value=n; }
        public bool IsNull => Value==0;
        public bool IsValid => !IsNull;
#if COLLISION_R19A
        public bool IsErased => HostApplicationServices.WorkingDatabase.Erased.Contains(Value);
        public bool IsEffectivelyErased => IsErased || HostApplicationServices.WorkingDatabase.ErasedOwner.Contains(Value);
#else
        public bool IsErased => false;
        public bool IsEffectivelyErased => false;
#endif
        public Handle Handle => new Handle(Value);
        public static bool operator ==(ObjectId a,ObjectId b)=>a.Value==b.Value;
        public static bool operator !=(ObjectId a,ObjectId b)=>a.Value!=b.Value;
        public override bool Equals(object obj)=>obj is ObjectId id && this==id;
        public override int GetHashCode()=>Value.GetHashCode();
    }
    public class DBObject {
        public ObjectId ObjectId, OwnerId, ExtensionDictionary;
        public Handle Handle => ObjectId.Handle;
    }
    public partial class Entity : DBObject {
        public string TypeName, DxfName;
        public string Layer="0";
        public RXClass GetRXClass()=>new RXClass{Name=TypeName??"AcDb"+GetType().Name,DxfName=DxfName};
    }
    public partial class BlockReference : Entity {
        public string Name;
        public bool IsDynamicBlock;
        public List<ObjectId> AttributeCollection=new List<ObjectId>();
        public ObjectId BlockTableRecord;
        public Matrix3d BlockTransform = Matrix3d.Identity;
        public Vector3d ScaleFactors = new Vector3d(1,1,1);
    }
    public enum XrefStatus { NotAnXref,Resolved,Unloaded }
    public partial class BlockTableRecord : DBObject, IEnumerable<ObjectId> {
        public const string ModelSpace="*Model_Space";
        public string Name;
        public bool IsLayout, IsAnonymous, IsDynamicBlock, IsFromExternalReference, IsFromOverlayReference,
                    IsDependent, IsUnloaded, HasAttributeDefinitions;
        public XrefStatus XrefStatus= XrefStatus.NotAnXref;
        public List<ObjectId> Ids=new List<ObjectId>();
        public IEnumerator<ObjectId> GetEnumerator()=>Ids.GetEnumerator();
        IEnumerator IEnumerable.GetEnumerator()=>GetEnumerator();
    }
    public enum OpenMode {ForRead,ForWrite}
    public partial class BlockTable : DBObject { public ObjectId this[string key] => new ObjectId(2); }
    public partial class Transaction : IDisposable {
        Database db;
        public Transaction(Database db){this.db=db;}
        public DBObject GetObject(ObjectId id,OpenMode mode){
            if(mode==OpenMode.ForWrite)db.WriteOpens++;
            db.Read.Add(id.Value);
            return db.Objects[id.Value];
        }
        public void Commit(){
            db.Commits++;
            if(db.FailCommit)throw new Autodesk.AutoCAD.Runtime.Exception();
#if COLLISION_R17
            created.Clear();
#endif
        }
        public void Dispose(){
#if COLLISION_R17
            AbortPendingWrites();
#endif
            db.Closed++;
            if(db.FailClose)throw new Autodesk.AutoCAD.Runtime.Exception();
        }
    }
    public partial class Database {
        public bool FailCommit, FailClose;
        public int Commits, Closed, WriteOpens;
#if COLLISION_R19A
        public readonly HashSet<long> Erased=new HashSet<long>(), ErasedOwner=new HashSet<long>();
#endif
        public Dictionary<long,DBObject> Objects=new Dictionary<long,DBObject>();
        public List<long> Read=new List<long>();
        public ObjectId BlockTableId=>new ObjectId(1);
        public ObjectId GetObjectId(bool create,Handle h,int ignored){
            if(create)throw new InvalidOperationException("No writes");
            return new ObjectId(Objects.ContainsKey(h.Value)?h.Value:0);
        }
        public Database TransactionManager => this;
        public Transaction StartOpenCloseTransaction()=>new Transaction(this);
    }
    public struct Extents3d {
        public Point3d MinPoint,MaxPoint;
        public Extents3d(Point3d min,Point3d max){MinPoint=min;MaxPoint=max;}
        public void AddPoint(Point3d p){
            var a=MinPoint; var b=MaxPoint;
            MinPoint=new Point3d(Math.Min(a.X,p.X),Math.Min(a.Y,p.Y),Math.Min(a.Z,p.Z));
            MaxPoint=new Point3d(Math.Max(b.X,p.X),Math.Max(b.Y,p.Y),Math.Max(b.Z,p.Z));
        }
    }
    public class Arc:Entity { public double Thickness; }
    public class Circle:Entity { public double Thickness; }
    public class Line:Entity { public double Thickness; }
    public partial class Polyline:Entity { public double Thickness; }
    public class DBPoint:Entity { public double Thickness; }
    public class DBText:Entity { public double Thickness; }
    public class AttributeDefinition:DBText { public bool Constant; public AttributeDefinition(){TypeName="AcDbAttributeDefinition";} }
    public class MText:Entity {}
    public class Mass { public double Volume=8; public Point3d Centroid; }
    public partial class Solid3d : Entity, IDisposable {
        public Mass MassProperties = new Mass();
        public double Area;
        public bool IsNull;
        public Extents3d GeometricExtents;
        public static int Clones,Disposed,Kernel,Transforms,Created;
        public static bool ForceKernelFailure;
        public static bool FailTransform, FailDispose, FailClone, FailNonCad, FailOtherCad;
        public static bool? KernelAnswer;
        public static void Reset() {
            Created=Clones=Disposed=Kernel=Transforms=0;
#if COLLISION_R19
            FailExtrude=false;
#endif
            ForceKernelFailure=false;
            FailTransform=FailDispose=FailClone=FailNonCad=FailOtherCad=false;
            KernelAnswer=null;
        }
        public Solid3d(){TypeName="AcDb3dSolid"; Created++;}
        public void CreateBox(double x,double y,double z){
            MassProperties.Volume=x*y*z;
            GeometricExtents=new Extents3d(new Point3d(-x/2,-y/2,-z/2),new Point3d(x/2,y/2,z/2));
        }
        public void TransformBy(Matrix3d m){
            if(!ObjectId.IsNull)throw new InvalidOperationException("no source mutation");
            Transforms++;
            if(FailTransform)throw new Autodesk.AutoCAD.Runtime.Exception();
            MassProperties.Volume*=Math.Abs(m.GetDeterminant());
            var p=GeometricExtents.MinPoint.TransformBy(m);
            var q=GeometricExtents.MaxPoint.TransformBy(m);
            GeometricExtents=new Extents3d(p,p);
            GeometricExtents.AddPoint(q);
#if COLLISION_R17
            UpdateSampleCylinder();
#endif
        }
        public Solid3d Clone(){
            if(FailClone)throw new Autodesk.AutoCAD.Runtime.Exception();
            var s=(Solid3d)MemberwiseClone();
            s.MassProperties=new Mass{ Volume=MassProperties.Volume };
            s.ObjectId=default(ObjectId);
            Clones++;
            return s;
        }
        public bool CheckInterference(Solid3d other) {
            Kernel++;
            if(!ObjectId.IsNull || !other.ObjectId.IsNull)throw new InvalidOperationException("resident kernel operand");
            if(ForceKernelFailure)throw new Autodesk.AutoCAD.Runtime.Exception();
            if(FailOtherCad)throw new Autodesk.AutoCAD.Runtime.Exception(ErrorStatus.InvalidInput);
            if(FailNonCad)throw new InvalidOperationException("GeneralModelingFailure");
            if(KernelAnswer.HasValue)return KernelAnswer.Value;
            var a=GeometricExtents.MinPoint;var b=GeometricExtents.MaxPoint;var c=other.GeometricExtents.MinPoint;var d=other.GeometricExtents.MaxPoint;
            return a.X<d.X && c.X<b.X && a.Y<d.Y && c.Y<b.Y && a.Z<d.Z && c.Z<b.Z;
        }
        public void Dispose(){
#if COLLISION_R17
            if (SampleOwned) return;
#endif
            if(!ObjectId.IsNull)throw new InvalidOperationException("no source disposal");
            Disposed++;
            if(FailDispose)throw new Autodesk.AutoCAD.Runtime.Exception();
        }
    }
}
