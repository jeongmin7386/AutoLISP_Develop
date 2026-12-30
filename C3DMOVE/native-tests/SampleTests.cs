#if COLLISION_R17
using System;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static string BuildSample(string kind) =>
        Collision2022.Sample(new ResultBuffer(new TypedValue((int)LispDataType.Text,kind)));

    static void BlankModel()
    {
        root.Ids.Clear();
        Add(5,new LayerTable());
        Solid3d.FailClone=Solid3d.ForceKernelFailure=true;
    }

    static void CheckLayer(Entity e, string name, int rgb)
    {
        var layer = (LayerTableRecord)db.Objects[e.LayerId.Value];
        Check(layer.Name==name && e.Color.Rgb==rgb,"sample style "+name);
    }

    static void CheckPart(int i, string name, string layer, int rgb, double y, double radius, double eccentricity=4)
    {
        var insert=(BlockReference)db.Objects[root.Ids[i].Value];
        CheckLayer(insert,layer,rgb);
        Check(SamePoint(new Point3d(0,0,0).TransformBy(insert.BlockTransform),new Point3d(0,y,0)),"pivot");
        var def=(BlockTableRecord)db.Objects[insert.BlockTableRecord.Value];
        Check(def.Name==name && def.Ids.Count==1 && def.Units==UnitsValue.Millimeters,"definition "+name);
        var solid=(Solid3d)db.Objects[def.Ids[0].Value];
        CheckLayer(solid,layer,rgb);
        string path=insert.Handle+"/"+solid.Handle;
        var args=new ResultBuffer(new TypedValue((int)LispDataType.Text,path));
        if (radius==0) {
            Check(Collision2022.Box(args)=="BOX","follower box");
            Check(SamePoint(solid.GeometricExtents.MinPoint,new Point3d(-8,0,0)) &&
                  SamePoint(solid.GeometricExtents.MaxPoint,new Point3d(8,4,10)),"follower bounds");
        } else {
            var row=Collision2022.Cylinder(args) as ResultBuffer;
            double x=i==0?eccentricity:0;
            Check(row!=null && (double)row[4].Value==radius &&
                  SamePoint((Point3d)row[2].Value,new Point3d(x,y,0)) &&
                  SamePoint((Point3d)row[3].Value,new Point3d(x,y,10)),"cylinder placement");
        }
    }

    static void CasesSample()
    {
#if COLLISION_R18
        CasesSpringSample();
#else
        Run("SAMPLE earlier version rejects spring variants before touching database",()=>{
            FailClosed(BuildSample("SPRING_FLAT"));
            FailClosed(BuildSample("SPRING_ROLLER"));
            Check(db.Read.Count==0 && db.Commits==0,"cross-version request");
        });
#endif
        foreach(string kind in new[]{"FLAT","ROLLER"})
            Run("SAMPLE "+kind+" exact drawing and repeat refusal",()=>{
                BlankModel();
                bool roller=kind=="ROLLER";
                var result=BuildSample(kind);
                Check(result=="BUILT",result);
                Check(db.Closed==1 && db.Commits==1 && root.Ids.Count==3,"single transaction");
                CheckPart(0,"C3DEX16_CAM","C3D_MOVE",0x1AB8E2,0,10);
                CheckPart(1,"C3DEX16_"+kind,"C3D_FOLLOW",0x41C067,roller ? 14 : 11,roller ? 3 : 0);
                var wall=(Solid3d)db.Objects[root.Ids[2].Value];
                CheckLayer(wall,"C3D_STOP",0xF87735);
                Check(SamePoint(wall.GeometricExtents.MinPoint,new Point3d(-9,roller?19:17,0)) &&
                      SamePoint(wall.GeometricExtents.MaxPoint,new Point3d(9,roller?23:21,10)),"wall");
                Rows(Collision2022.Scan(null),0,3);
                FailClosed(BuildSample(kind));
                Check(root.Ids.Count==3 && Solid3d.Created==3 && Solid3d.Kernel==0,"repeat edit");
            });
        Run("SAMPLE refuses bad arguments and nonempty drawing",()=>{
            FailClosed(Collision2022.Sample(null));
            FailClosed(BuildSample("roller"));
            FailClosed(BuildSample("F"));
            FailClosed(Collision2022.Sample(new ResultBuffer(new TypedValue((int)LispDataType.Text,"FLAT"),
                                                           new TypedValue((int)LispDataType.Text,"FLAT"))));
            Check(db.Read.Count==0,"bad request read");
            FailClosed(BuildSample("FLAT"));
            Check(root.Ids.Count==3 && db.Commits==0,"nonempty");
        });
        Run("SAMPLE refuses wrong units or space",()=>{
            BlankModel();
            db.Insunits=UnitsValue.Undefined;
            FailClosed(BuildSample("FLAT"));
            db.Insunits=UnitsValue.Millimeters;
            db.TileMode=false;
            FailClosed(BuildSample("ROLLER"));
            db.TileMode=true;
            db.CurrentSpaceId=child.ObjectId;
            FailClosed(BuildSample("ROLLER"));
            Check(root.Ids.Count==0 && db.Commits==0,"context");
        });
        Run("SAMPLE duplicate block name",()=>{
            BlankModel();
            Def(0x41,"C3DEX16_CAM");
            FailClosed(BuildSample("FLAT"));
            Check(root.Ids.Count==0 && db.Commits==0,"name");
        });
        Run("SAMPLE preserves existing layers",()=>{
            BlankModel();
            var original=Add(0x51,new LayerTableRecord{Name="C3D_STOP",IsLocked=true});
            int count=db.Objects.Count;
            FailClosed(BuildSample("ROLLER"));
            Check(db.Objects.Count==count && original.IsLocked,"locked layer modified");
            original.IsLocked=false;
            Check(BuildSample("ROLLER")=="BUILT","reuse");
            Check(original.Color==null && ((Entity)db.Objects[root.Ids[2].Value]).LayerId==original.ObjectId,"existing layer");
        });
        foreach(bool failCommit in new[]{false,true})
            Run("SAMPLE rollback on "+(failCommit?"commit":"geometry")+" failure",()=>{
                BlankModel();
                int count=db.Objects.Count;
                db.FailCommit=failCommit;
                Solid3d.FailTransform=!failCommit;
                FailClosed(BuildSample("ROLLER"));
                Check(db.Closed==1 && db.Objects.Count==count && root.Ids.Count==0,"partial drawing");
            });
    }

#if COLLISION_R18
    static void CasesSpringSample()
    {
        foreach(string name in new[]{"FLAT","ROLLER"})
            Run("SAMPLE SPRING_"+name+" contact at home and upper plate",()=>{
                BlankModel();
                bool roller=name=="ROLLER";
                var answer=BuildSample("SPRING_"+name);
                Check(answer=="BUILT",answer);
                Check(root.Ids.Count==3 && db.Commits==1 && db.Closed==1,"single transaction");
                CheckPart(0,"C3DEX17_CAM","C3D_MOVE",0x1AB8E2,0,10,5);
                CheckPart(1,"C3DEX17_"+name,"C3D_FOLLOW",0x41C067,roller ? 12 : 10,roller ? 3 : 0);
                var wall=(Solid3d)db.Objects[root.Ids[2].Value];
                CheckLayer(wall,"C3D_STOP",0xF87735);
                var rows=Rows(Collision2022.Scan(null),0,3);
                var plate=rows[wall.Handle.ToString()];
                Check(SamePoint(plate.MinPoint,new Point3d(-9,23,0)) &&
                      SamePoint(plate.MaxPoint,new Point3d(9,25,10)) &&
                      wall.MassProperties.Volume==360,"plate");
                var cam=rows.Single(kv=>kv.Key.StartsWith(root.Ids[0].Handle+"/")).Value;
                var follower=rows.Single(kv=>kv.Key.StartsWith(root.Ids[1].Handle+"/")).Value;
                Check(SamePoint(cam.MinPoint,new Point3d(-5,-10,0)) &&
                      SamePoint(cam.MaxPoint,new Point3d(15,10,10)),"eccentric cam extents");
                if (roller) {
                    Check(SamePoint(follower.MinPoint,new Point3d(-3,9,0)) &&
                          SamePoint(follower.MaxPoint,new Point3d(3,15,10)),"roller extents");
                    double dx=(cam.MinPoint.X+cam.MaxPoint.X)/2;
                    double dy=(follower.MinPoint.Y+follower.MaxPoint.Y)/2;
                    Check(dx*dx+dy*dy==13*13,"roller tangency");
                } else {
                    Check(SamePoint(follower.MinPoint,new Point3d(-8,10,0)) &&
                          SamePoint(follower.MaxPoint,new Point3d(8,14,10)) &&
                          follower.MinPoint.Y==cam.MaxPoint.Y,"flat tangency");
                }
                FailClosed(BuildSample("SPRING_"+name));
                FailClosed(BuildSample(name));
                Check(root.Ids.Count==3 && Solid3d.Created==3 && Solid3d.Kernel==0,"repeated edit");
            });
        Run("SAMPLE invalid spring request rejected before transaction",()=>{
            BlankModel();
            foreach(var kind in new[]{"SPRING","SPRING_","SPRING_roller","SPRING_FLAT ","SPRING_SPRING_FLAT"})
                FailClosed(BuildSample(kind));
            Check(db.Read.Count==0 && db.Commits==0 && root.Ids.Count==0,"invalid request edited drawing");
        });
        foreach(string name in new[]{"CAM","FLAT","ROLLER"})
            Run("SAMPLE spring rejects existing C3DEX17_"+name,()=>{
                BlankModel();
                Def(0x41,"C3DEX17_"+name);
                FailClosed(BuildSample("SPRING_FLAT"));
                Check(root.Ids.Count==0 && db.Commits==0,"duplicate name");
            });
        Run("SAMPLE spring preserves existing names and locked layers",()=>{
            BlankModel();
            var old=Def(0x41,"C3DEX16_CAM");
            var layer=Add(0x51,new LayerTableRecord{Name="C3D_FOLLOW",IsLocked=true});
            int count=db.Objects.Count;
            FailClosed(BuildSample("SPRING_FLAT"));
            Check(db.Objects.Count==count && layer.IsLocked,"existing layer changed");
            layer.IsLocked=false;
            Check(BuildSample("SPRING_FLAT")=="BUILT" && old.Ids.Count==0,"legacy definition changed");
        });
        Run("SAMPLE spring rolls back failed commit",()=>{
            BlankModel();
            int count=db.Objects.Count;
            db.FailCommit=true;
            FailClosed(BuildSample("SPRING_ROLLER"));
            Check(db.Closed==1 && db.Objects.Count==count && root.Ids.Count==0,"partial spring drawing");
        });
    }
#endif
}
#endif
