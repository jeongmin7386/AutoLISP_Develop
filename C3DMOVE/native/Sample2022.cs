#if COLLISION_R17
using System;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.Colors;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;

namespace C3DMove
{
    public static partial class Collision2022
    {
        // The only drawing writer in this assembly. Never replace a drawing
        // object, redefine a block or modify an existing layer.
        static ObjectId SampleLayer(Transaction tx, LayerTable table, string name, Color color)
        {
            if (table.Has(name))
            {
                var layer = (LayerTableRecord)tx.GetObject(table[name],OpenMode.ForRead);
                Require(!layer.IsOff && !layer.IsLocked && !layer.IsFrozen && !layer.IsDependent,
                        "SAMPLE_LAYER_UNAVAILABLE " + name);
                return layer.ObjectId;
            }
            using (var layer = new LayerTableRecord { Name = name, Color = color })
            {
                var id = table.Add(layer);
                tx.AddNewlyCreatedDBObject(layer,true);
                return id;
            }
        }

        static void SampleAppend(Transaction tx, Database db, BlockTableRecord owner,
                                 Entity entity, ObjectId layer, Color color)
        {
            entity.SetDatabaseDefaults(db);
            entity.LayerId = layer;
            entity.Color = color;
            owner.AppendEntity(entity);
            tx.AddNewlyCreatedDBObject(entity,true);
        }

        static bool SamplePoint(Point3d a, Point3d b) =>
            Math.Abs(a.X-b.X) <= 1e-8 && Math.Abs(a.Y-b.Y) <= 1e-8 && Math.Abs(a.Z-b.Z) <= 1e-8;

        static void SampleSolid(Transaction tx, Database db, BlockTableRecord owner, ObjectId layer,
                                Color color, double x, double y, double width, double radius,
                                double thickness = 4)
        {
            using (var body = new Solid3d())
            {
                if (radius > 0) body.CreateFrustum(10,radius,radius,radius);
                else body.CreateBox(width,thickness,10);
                // Locate primitives by their actual bounds rather than relying
                // on the origin convention of a particular modeler release.
                var lo = body.GeometricExtents.MinPoint;
                body.TransformBy(Matrix3d.Displacement(new Vector3d(x-lo.X,y-lo.Y,-lo.Z)));
                SampleAppend(tx,db,owner,body,layer,color);
                var bounds = body.GeometricExtents;
                double volume = ValidateSolid(body);
                Require(SamplePoint(bounds.MinPoint,new Point3d(x,y,0)) &&
                        SamplePoint(bounds.MaxPoint,new Point3d(x+width,y+(radius > 0 ? width : thickness),10)),
                        "SAMPLE_SOLID_EXTENTS");
                if (radius > 0)
                {
                    Require(new CylinderShape().Verify(body,Matrix3d.Identity,bounds,volume,
                                                       out Point3d p,out Point3d q,out double r) &&
                            SamplePoint(p,new Point3d(x+radius,y+radius,0)) &&
                            SamplePoint(q,new Point3d(x+radius,y+radius,10)) && Math.Abs(radius-r) <= 1e-8,
                            "SAMPLE_CYLINDER_UNPROVEN");
                }
                else Require(BoxFill(bounds,volume,true),"SAMPLE_BOX_UNPROVEN");
            }
        }

        static void SamplePart(Transaction tx, Database db, BlockTable table, BlockTableRecord model,
                               string name, double offset, ObjectId layer, Color color, double radius,
                               double centerX = 0)
        {
            using (var definition = new BlockTableRecord {
                Name = name, Origin = new Point3d(0,0,0), Units = UnitsValue.Millimeters })
            {
                ObjectId id = table.Add(definition);
                tx.AddNewlyCreatedDBObject(definition,true);
                if (radius > 0)
                    SampleSolid(tx,db,definition,layer,color,centerX-radius,-radius,2*radius,radius);
                else SampleSolid(tx,db,definition,layer,color,-8,0,16,0);
                using (var insert = new BlockReference(new Point3d(0,offset,0),id))
                {
                    SampleAppend(tx,db,model,insert,layer,color);
                    var m = insert.BlockTransform;
                    Require(SamplePoint(new Point3d(0,0,0).TransformBy(m),new Point3d(0,offset,0)) &&
                            SamplePoint(new Point3d(1,0,0).TransformBy(m),new Point3d(1,offset,0)) &&
                            SamplePoint(new Point3d(0,1,0).TransformBy(m),new Point3d(0,offset+1,0)) &&
                            SamplePoint(new Point3d(0,0,1).TransformBy(m),new Point3d(0,offset,1)),
                            "SAMPLE_INSERT_TRANSFORM");
                }
            }
        }

        [LispFunction("C3D_CI22_SAMPLE" + Abi)]
        public static string Sample(ResultBuffer args)
        {
            string stage = "INPUT";
            try
            {
                string kind = null;
                bool spring = false;
                if (args != null)
                    foreach (TypedValue arg in args)
                    {
                        Require(kind == null && arg.TypeCode == (int)LispDataType.Text,"SAMPLE_ARGUMENTS");
                        kind = arg.Value as string;
#if COLLISION_R18
                        spring = kind == "SPRING_FLAT" || kind == "SPRING_ROLLER";
                        if (spring) kind = kind.Substring("SPRING_".Length);
#endif
                        Require(kind == "FLAT" || kind == "ROLLER","SAMPLE_KIND");
                    }
                Require(kind != null,"SAMPLE_ARGUMENTS");
                bool roller = kind == "ROLLER";
                string prefix = spring ? "C3DEX17_" : "C3DEX16_";
                double followerY = spring ? (roller ? 12 : 10) : (roller ? 14 : 11);
                double stopY = spring ? 23 : (roller ? 19 : 17);
                stage = "SAMPLE_CONTEXT";
                Database db = ActiveDatabase();
                Require(db == HostApplicationServices.WorkingDatabase && db.TileMode && !db.IsPartiallyOpened &&
                        Convert.ToInt32(Application.GetSystemVariable("CVPORT")) > 1 &&
                        Convert.ToInt32(Application.GetSystemVariable("BLOCKEDITOR")) == 0 &&
                        string.IsNullOrEmpty((string)Application.GetSystemVariable("REFEDITNAME")),
                        "SAMPLE_MODEL_TAB_REQUIRED");
                Require(db.Insunits == UnitsValue.Millimeters,"SAMPLE_INSUNITS_4_REQUIRED");
                using (var tx = db.TransactionManager.StartTransaction())
                {
                    var blocks = (BlockTable)tx.GetObject(db.BlockTableId,OpenMode.ForWrite);
                    Require(blocks[BlockTableRecord.ModelSpace] == db.CurrentSpaceId,"SAMPLE_MODEL_TAB_REQUIRED");
                    var model = (BlockTableRecord)tx.GetObject(db.CurrentSpaceId,OpenMode.ForWrite);
                    foreach (ObjectId entity in model)
                        throw new InvalidOperationException("SAMPLE_MODEL_NOT_EMPTY");
                    foreach (string name in new[] {prefix+"CAM",prefix+"FLAT",prefix+"ROLLER"})
                        Require(!blocks.Has(name),"SAMPLE_BLOCK_EXISTS " + name);
                    stage = "SAMPLE_LAYERS";
                    var layers = (LayerTable)tx.GetObject(db.LayerTableId,OpenMode.ForWrite);
                    var cyan = Color.FromRgb(26,184,226);
                    var green = Color.FromRgb(65,192,103);
                    var orange = Color.FromRgb(248,119,53);
                    var cam = SampleLayer(tx,layers,"C3D_MOVE",cyan);
                    var follower = SampleLayer(tx,layers,"C3D_FOLLOW",green);
                    var stop = SampleLayer(tx,layers,"C3D_STOP",orange);
                    stage = "SAMPLE_CAM";
                    SamplePart(tx,db,blocks,model,prefix+"CAM",0,cam,cyan,10,spring ? 5 : 4);
                    stage = "SAMPLE_FOLLOWER";
                    SamplePart(tx,db,blocks,model,prefix+kind,followerY,
                               follower,green,roller ? 3 : 0);
                    stage = "SAMPLE_STOP";
                    SampleSolid(tx,db,model,stop,orange,-9,stopY,18,0,spring ? 2 : 4);
                    stage = "SAMPLE_COMMIT";
                    tx.Commit();
                }
                return "BUILT";
            }
            catch (System.Exception ex) { return Error(ex) + " STAGE=" + stage; }
        }
    }
}
#endif
