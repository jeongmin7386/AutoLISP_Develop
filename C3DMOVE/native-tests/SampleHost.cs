#if COLLISION_R17
// Small transaction fixture for the SAMPLE writer. No real drawing I/O.
using System;
using System.Linq;
using System.Collections.Generic;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.BoundaryRepresentation;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Colors;

namespace Autodesk.AutoCAD.Colors {
    public class Color {
        public int Rgb;
        public static Color FromRgb(byte r,byte g,byte b)=>new Color { Rgb=(r<<16)+(g<<8)+b };
    }
}
namespace Autodesk.AutoCAD.DatabaseServices {
    public enum UnitsValue { Undefined, Millimeters=4 }
    public static class HostApplicationServices {
        public static Database WorkingDatabase=>Application.DocumentManager.MdiActiveDocument.Database;
    }
    public partial class Database {
        public bool TileMode=true, IsPartiallyOpened;
        public UnitsValue Insunits=UnitsValue.Millimeters;
        public ObjectId CurrentSpaceId=new ObjectId(2);
        public ObjectId LayerTableId=>new ObjectId(5);
        public Transaction StartTransaction()=>new Transaction(this);
        long next=0x30000;
        public ObjectId Register(DBObject obj) {
            obj.ObjectId=new ObjectId(next++);
            Objects.Add(obj.ObjectId.Value,obj);
            return obj.ObjectId;
        }
    }
    public partial class Transaction {
        readonly List<DBObject> created=new List<DBObject>();
        public void AddNewlyCreatedDBObject(DBObject obj,bool register) {
            if (!register || obj.ObjectId.IsNull) throw new InvalidOperationException("registration");
            created.Add(obj);
        }
        void AbortPendingWrites(){
            for(int i=created.Count-1;i>=0;i--) {
                var obj=created[i];
                if (!obj.OwnerId.IsNull && db.Objects[obj.OwnerId.Value] is BlockTableRecord owner)
                    owner.Ids.Remove(obj.ObjectId);
                db.Objects.Remove(obj.ObjectId.Value);
            }
        }
    }
    public partial class Entity {
        public ObjectId LayerId;
        public Color Color;
        public void SetDatabaseDefaults(Database db) {}
    }
    public partial class BlockReference : IDisposable {
        public BlockReference() {}
        public BlockReference(Point3d p, ObjectId id) {
            BlockTableRecord=id;
            BlockTransform=Matrix3d.Displacement(new Vector3d(p.X,p.Y,p.Z));
        }
        public void Dispose() {}
    }
    public partial class BlockTableRecord : IDisposable {
        public UnitsValue Units;
        public Point3d Origin;
        public ObjectId AppendEntity(Entity e) {
            var id=HostApplicationServices.WorkingDatabase.Register(e);
            e.OwnerId=ObjectId;
            Ids.Add(id);
            if (e is Solid3d solid) solid.SampleOwned=true;
            return id;
        }
        public void Dispose() {}
    }
    public partial class BlockTable {
        public bool Has(string key)=>HostApplicationServices.WorkingDatabase.Objects.Values
            .OfType<BlockTableRecord>().Any(b=>b.Name==key);
        public ObjectId Add(BlockTableRecord record)=>HostApplicationServices.WorkingDatabase.Register(record);
    }
    public class LayerTable : DBObject {
        LayerTableRecord Find(string key)=>HostApplicationServices.WorkingDatabase.Objects.Values
            .OfType<LayerTableRecord>().FirstOrDefault(b=>string.Equals(b.Name,key,StringComparison.OrdinalIgnoreCase));
        public bool Has(string key)=>Find(key)!=null;
        public ObjectId this[string key]=>Find(key).ObjectId;
        public ObjectId Add(LayerTableRecord record)=>HostApplicationServices.WorkingDatabase.Register(record);
    }
    public class LayerTableRecord : DBObject, IDisposable {
        public string Name;
        public Color Color;
        public bool IsOff,IsLocked,IsFrozen,IsDependent;
        public void Dispose() {}
    }
    public partial class Solid3d {
        public bool SampleOwned;
        double sampleRadius;
        public void CreateFrustum(double h,double rx,double ry,double top) {
            if(rx!=ry || rx!=top)throw new InvalidOperationException("not circular");
            sampleRadius=rx;
            MassProperties.Volume=Math.PI*rx*rx*h;
            Area=2*Math.PI*rx*(rx+h);
            GeometricExtents=new Extents3d(new Point3d(-rx,-rx,-h/2),new Point3d(rx,rx,h/2));
        }
        void UpdateSampleCylinder() {
            if(sampleRadius==0)return;
            var a=GeometricExtents.MinPoint;
            var b=GeometricExtents.MaxPoint;
            var p=MassProperties.Centroid=new Point3d((a.X+b.X)/2,(a.Y+b.Y)/2,(a.Z+b.Z)/2);
            var mesh=Brep.Attach(this);
            mesh.Faces.Add(new Face{Surface=new Plane{PointOnPlane=a}});
            mesh.Faces.Add(new Face{Surface=new Plane{PointOnPlane=b}});
            mesh.Faces.Add(new Face{Surface=new Cylinder{Radius=sampleRadius,Origin=p}});
        }
    }
}
#endif
