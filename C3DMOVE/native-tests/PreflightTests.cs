#if COLLISION_R19A
using System;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static string Preflight() => Collision2022.Preflight(null);

    static string ApprovedBuilder(string consent)
    {
        var args=BuilderArgs();
        if(consent!=null) args.Add(new TypedValue((int)LispDataType.Text,consent));
        return Collision2022.Builder(args);
    }

    static void ContextError(string message,string expected)
    {
        FailClosed(message);
        Check(message.Contains(expected),"missing "+expected+" in "+message);
        Check(db.WriteOpens==0 && Solid3d.Created==0,"opened for write or created a body");
    }

    static void CasesPreflight()
    {
        Run("PREFLIGHT empty read is nonmutating, seven-argument build preserved",()=>{
            BlankModel();
            int before=db.Objects.Count;
            Check(Preflight()=="EMPTY" && Collision2022.Preflight(new ResultBuffer())=="EMPTY","empty reply");
            Check(db.Closed==2 && db.WriteOpens==0 && db.Objects.Count==before,"read-only");
            ContextError(ApprovedBuilder("EMPTY"),"EXPECTED=EMPTY");
            ContextError(ApprovedBuilder("REFS 1"),"EXPECTED=EMPTY");
            Check(ApprovedBuilder(null)=="BUILT" && root.Ids.Count==3,"empty build");
            Rows(Collision2022.Scan(null),0,3);
        });
        Run("PREFLIGHT no arguments, BUILDER accepts at most one additional string",()=>{
            BlankModel();
            var one=new TypedValue((int)LispDataType.Text,"REFS 1");
            ContextError(Collision2022.Preflight(new ResultBuffer(one)),"NO_ARGUMENTS_EXPECTED");
            var args=BuilderArgs();
            args.Add(one);
            args.Add(one);
            ContextError(Collision2022.Builder(args),"BUILDER_ARGUMENTS");
            Check(db.Read.Count==0 && db.Closed==0,"bad request accessed drawing");
        });
        Run("PREFLIGHT all supported reference types survive build and scan",()=>{
            BlankModel();
            Entity[] safe={new Line(),new Arc(),new Circle(),new Polyline(),new DBPoint{TypeName="AcDbPoint"},
                           new DBText{TypeName="AcDbText"},new AttributeDefinition{Constant=true},new MText()};
            for(int i=0;i<safe.Length;i++){
                safe[i].Layer="REFERENCE";
                Add(0xA0+i,safe[i],root);
            }
            var token=Preflight();
            Check(token=="REFS 8" && db.WriteOpens==0,"reference count");
            var result=ApprovedBuilder(token);
            Check(result=="BUILT" && root.Ids.Count==11,result);
            for(int i=0;i<safe.Length;i++) {
                var old=safe[i];
                Check(db.Objects[root.Ids[i].Value]==old && old.Layer=="REFERENCE" &&
                      old.OwnerId==root.ObjectId,"reference was edited");
            }
            Rows(Collision2022.Scan(null),8,3);
            FailClosed(Preflight());
            FailClosed(ApprovedBuilder(token));
            Check(root.Ids.Count==11,"repeat modified model");
        });
        Run("PREFLIGHT exact reference count, no implicit or stale consent",()=>{
            BlankModel();
            Add(0xA0,new Line(),root);
            var token=Preflight();
            Check(token=="REFS 1","single reference");
            foreach(string bad in new[]{null,"","EMPTY","REFS","REFS 0","REFS 2","REFS 01","refs 1","REFS 1 "})
                ContextError(ApprovedBuilder(bad),"BUILDER_REFERENCE_CONSENT EXPECTED=REFS 1");
            Add(0xA1,new MText(),root);
            ContextError(ApprovedBuilder(token),"EXPECTED=REFS 2");
            db.Erased.Add(0xA0);
            db.Erased.Add(0xA1);
            ContextError(ApprovedBuilder(token),"EXPECTED=EMPTY");
        });
        Run("PREFLIGHT safety checked again even when count is unchanged",()=>{
            BlankModel();
            var line=Add(0xAC,new Line{DxfName="LINE",Layer="GUIDES"},root);
            var token=Preflight();
            line.Thickness=.001;
            ContextError(ApprovedBuilder(token),
                "BUILDER_MODEL_NOT_EMPTY TYPE=LINE HANDLE=AC LAYER=GUIDES STAGE=BUILDER_CONTEXT");
            Check(line.Thickness==.001 && root.Ids.Count==1,"bad reference touched");
        });
        foreach (var obj in new Entity[]{
            new Entity{TypeName="AcDbProxyEntity",DxfName="ACAD_PROXY_ENTITY"},
            new BlockReference{DxfName="INSERT"},new Entity{TypeName="AcDbViewport",DxfName="VIEWPORT"},
            new AttributeDefinition{DxfName="ATTDEF"},new Entity{TypeName="AcDbUnknown"},
            new Circle{DxfName="CIRCLE",Thickness=-1},new DBText{TypeName="AcDbText",DxfName="TEXT",Thickness=1},
            new Line{DxfName="LINE",ExtensionDictionary=new ObjectId(0x123)}})
            Run("PREFLIGHT names unsafe "+obj.GetRXClass().Name,()=>{
                BlankModel();
                obj.Layer="TEMPLATE";
                Add(0x1AF,obj,root);
                string expected="TYPE="+(obj.DxfName??obj.TypeName)+" HANDLE=1AF LAYER=TEMPLATE STAGE=BUILDER_CONTEXT";
                ContextError(Preflight(),expected);
                ContextError(ApprovedBuilder("REFS 1"),expected);
            });
        Run("PREFLIGHT existing solid behind safe reference still blocks",()=>{
            BlankModel();
            Add(0x81,new Line(),root);
            Add(0x82,new Solid3d{DxfName="3DSOLID",Layer="PARTS"},root);
            Solid3d.Reset();
            ContextError(Preflight(),"TYPE=3DSOLID HANDLE=82 LAYER=PARTS");
            ContextError(ApprovedBuilder("REFS 2"),"TYPE=3DSOLID HANDLE=82 LAYER=PARTS");
        });
        Run("PREFLIGHT maximum references plus three new roots fit the inventory",()=>{
            BlankModel();
            for(int i=0;i<253;i++) Add(0xA00+i,new Line(),root);
            var token=Preflight();
            Check(token=="REFS 253" && db.WriteOpens==0,"253 references");
            Check(ApprovedBuilder(token)=="BUILT" && root.Ids.Count==256,"boundary build");
            Rows(Collision2022.Scan(null),253,3);
        });
        Run("PREFLIGHT leaves room for the three mechanism roots",()=>{
            BlankModel();
            for(int i=0;i<254;i++)Add(0xA00+i,new Line(),root);
            ContextError(Preflight(),"BUILDER_REFERENCE_BUDGET LIMIT=253");
            ContextError(ApprovedBuilder("REFS 254"),"BUILDER_REFERENCE_BUDGET LIMIT=253");
        });
        Run("PREFLIGHT erased entries skipped only in enumerations",()=>{
            BlankModel();
            Add(0xA0,new BlockReference(),root);
            Add(0xA1,new Entity(),root);
            db.Erased.Add(0xA0);
            db.ErasedOwner.Add(0xA1);
            Check(Preflight()=="EMPTY","erased item counted");
            Check(ApprovedBuilder(null)=="BUILT","erased item blocks construction");
            Rows(Collision2022.Scan(null),0,3);
            Check(!db.Read.Contains(0xA0) && !db.Read.Contains(0xA1),"erased item opened");
            FailClosed(Selected("A0"));
            FailClosed(Selected("A1"));
        });
        Run("PREFLIGHT invalid owner is never skipped",()=>{
            BlankModel();
            var item=Add(0xF1,new Line(),root);
            item.OwnerId=parent.ObjectId;
            ContextError(Preflight(),"SOLID_PATH_OWNER_CHANGED");
            ContextError(ApprovedBuilder("REFS 1"),"SOLID_PATH_OWNER_CHANGED");
        });
        Run("PREFLIGHT validates units, model tab and block names",()=>{
            BlankModel();
            db.Insunits=UnitsValue.Undefined;
            ContextError(Preflight(),"INSUNITS_4_REQUIRED");
            db.Insunits=UnitsValue.Millimeters;
            db.TileMode=false;
            ContextError(Preflight(),"MODEL_TAB_REQUIRED");
            db.TileMode=true;
            db.CurrentSpaceId=child.ObjectId;
            ContextError(Preflight(),"MODEL_TAB_REQUIRED");
            db.CurrentSpaceId=root.ObjectId;
            Check(Preflight()=="EMPTY","valid context");
            Def(0x4A,"C3DEX18_ROLLER");
            ContextError(Preflight(),"BUILDER_BLOCK_EXISTS ROLLER");
            ContextError(ApprovedBuilder(null),"BUILDER_BLOCK_EXISTS ROLLER");
        });
        foreach (string state in new[]{"off","locked","frozen","dependent","spelling"})
            Run("PREFLIGHT layer revalidation "+state,()=>{
                BlankModel();
                Add(0x51,new MText(),root);
                var token=Preflight();
                Add(0x52,new LayerTableRecord{Name=state=="spelling"?"c3d_stop":"C3D_STOP",
                    IsOff=state=="off",IsLocked=state=="locked",IsFrozen=state=="frozen",
                    IsDependent=state=="dependent"});
                ContextError(Preflight(),"SAMPLE_LAYER_UNAVAILABLE C3D_STOP");
                ContextError(ApprovedBuilder(token),"SAMPLE_LAYER_UNAVAILABLE C3D_STOP");
            });
        Run("PREFLIGHT failure on transaction cleanup never returns approval",()=>{
            BlankModel();
            db.FailCommit=true;
            ContextError(Preflight(),"STAGE=READ_COMMIT");
            db.FailCommit=false;
            db.FailClose=true;
            ContextError(Preflight(),"STAGE=READ_COMMIT");
        });
        Run("PREFLIGHT failed extrusion preserves consented reference",()=>{
            BlankModel();
            var line=Add(0xB4,new Line(),root);
            var token=Preflight();
            int count=db.Objects.Count;
            Solid3d.FailExtrude=true;
            FailClosed(ApprovedBuilder(token));
            Check(root.Ids.Count==1 && db.Objects.Count==count && db.Objects[0xB4]==line,"rollback");
        });
    }
}
#endif
