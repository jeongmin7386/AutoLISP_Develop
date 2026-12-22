using System;
using System.Linq;
using System.Collections.Generic;
using Autodesk.AutoCAD.ApplicationServices.Core;
using Autodesk.AutoCAD.Runtime;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using C3DMove;

partial class Harness {
    static int run,failed;
    static Database db;
    static BlockTableRecord root,parent,child;
    static BlockReference pin;
    static string leaf = "18A34/1B/1C";
    static Matrix3d Move(double x,double y=0) => Matrix3d.Displacement(new Vector3d(x,y,0));
    static T Add<T>(long id,T objectToAdd,BlockTableRecord owner=null) where T: DBObject {
        objectToAdd.ObjectId=new ObjectId(id);
        db.Objects[id]=objectToAdd;
        if(owner!=null){
            owner.Ids.Add(objectToAdd.ObjectId);
            objectToAdd.OwnerId=owner.ObjectId;
        }
        return objectToAdd;
    }
    static BlockTableRecord Def(long id,string name)=>Add(id,new BlockTableRecord{Name=name});
    static BlockReference Insert(long id,BlockTableRecord owner,BlockTableRecord def,Matrix3d matrix){
        return Add(id,new BlockReference{Name=def.Name,BlockTableRecord=def.ObjectId,BlockTransform=matrix},owner);
    }
    static Solid3d Box(long id,BlockTableRecord owner,double x=0,double y=0) {
        var box=new Solid3d();box.CreateBox(2,2,2);box.TransformBy(Move(x,y));return Add(id,box,owner);
    }
    static void Setup() {
        Solid3d.Reset();
        db=Application.DocumentManager.MdiActiveDocument.Database=new Database();Add(1,new BlockTable());
        root=Def(2,"*Model_Space");root.IsLayout=true;
        parent=Def(3,"TEST");child=Def(4,"NESTED");
        pin=Insert(0x18A34,root,parent,new Matrix3d(new double[]{0,-1,0,10,1,0,0,0,0,0,1,0,0,0,0,1}));
        Insert(0x1B,parent,child,Move(3));
        Box(0x1C,child); Box(0x1D,child,.5); Box(0x2A,root,13,3);
        Add(0x2B,new Line(),root);
        Solid3d.Reset();
    }
    static object Selected(params string[] handles) {
        var method=typeof(Collision2022).GetMethod("ScanSelected");
        return method.Invoke(null,new object[]{new ResultBuffer(handles.Select(h=>new TypedValue((int)LispDataType.Text,h)).ToArray())});
    }
    static string Pair(string a,string b,Matrix3d? ma=null,Matrix3d? mb=null)=>
        Collision2022.Pair(Request(a,b,ma,mb));
    static ResultBuffer Request(string a,string b,Matrix3d? ma=null,Matrix3d? mb=null) {
        var args=new ResultBuffer();
        foreach(var part in new[]{new{Id=a,M=ma??Matrix3d.Identity},new{Id=b,M=mb??Matrix3d.Identity}}) {
            args.Add(new TypedValue((int)LispDataType.Text,part.Id));
            args.Add(new TypedValue((int)LispDataType.ListBegin));
            foreach(double v in part.M.Data)args.Add(new TypedValue((int)LispDataType.Double,v));
            args.Add(new TypedValue((int)LispDataType.ListEnd));
        }
        return args;
    }
    static void Check(bool expected,string message) { if(!expected) throw new System.Exception(message); }
    static void FailClosed(object response){
        Check(response is string text && text.StartsWith("CI22_ERROR"),"expected refusal but got "+response);
        Console.Write(" "+response);
    }
    static Dictionary<string,Extents3d> Rows(object reply,int refs,int count) {
        var rb=reply as ResultBuffer;
        Check(rb!=null,"expected success got "+reply);
        Check(rb.Count==4+count*5,"unexpected result length "+rb.Count);
        Check(rb[0].TypeCode==(int)LispDataType.ListBegin && (string)rb[1].Value=="OK" && Convert.ToInt32(rb[2].Value)==refs &&
            rb[rb.Count-1].TypeCode==(int)LispDataType.ListEnd,"result header or references");
        var rows=new Dictionary<string,Extents3d>();
        for(int i=3;i+4<rb.Count;i+=5){
            Check(rb[i].TypeCode==(int)LispDataType.ListBegin && rb[i+4].TypeCode==(int)LispDataType.ListEnd,"row list");
            rows.Add((string)rb[i+1].Value,new Extents3d((Point3d)rb[i+2].Value,(Point3d)rb[i+3].Value));
        }
        return rows;
    }
    static void Run(string label,Action test){
        run++;
        Console.Write(label+" ...");
        try { Setup(); test(); Console.WriteLine(" PASS"); }
        catch(System.Exception ex){ failed++;Console.WriteLine(" FAILED: "+ex.Message); }
    }
    static Solid3d Cube(long id,BlockTableRecord owner,double x,double side=10) {
        var s=new Solid3d();
        s.CreateBox(side,side,side);
        s.TransformBy(Move(x));
        return Add(id,s,owner);
    }
    static void Exploded(double spacing=8,double va=1000,double vb=1000,double offset=5) {
        Cube(0x18026,root,offset).MassProperties.Volume=va;
        Cube(0x18027,root,offset+spacing).MassProperties.Volume=vb;
        Solid3d.Reset();
    }
    static string ExplodedPair(Matrix3d? ma=null,Matrix3d? mb=null)=>Pair("18026","18027",ma,mb);
    static void Proof(string result) {
        Check(result=="YES_VOLUME","predicted YES_VOLUME got "+result);
        Check(Solid3d.Kernel==0,"kernel called despite volume proof");
        Check(Solid3d.Clones==Solid3d.Disposed,"clone leak");
    }
    static void Unresolved(string result,string a="18026",string b="18027") {
        FailClosed(result);
        Check(result.Contains("GeneralModelingFailure") && result.Contains(a) && result.Contains(b),"missing path/status");
        Check(Solid3d.Kernel>0 && Solid3d.Clones==Solid3d.Disposed,"kernel error clone cleanup");
    }
    static void Cases27() {
        Run("C3DMOTIONTEST moved left solid by -1 to leave 1 unit of overlap",()=>{
            Exploded();
            Proof(ExplodedPair(Move(-1)));
        });
        Run("volume proof vs. exact occupancy of 4096 independent integer-grid pairs",()=>{
            var method=typeof(Collision2022).GetMethod("VolumeProvesOverlap",
                System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Static);
            var prove=(Func<Extents3d,double,Extents3d,double,bool>)method.CreateDelegate(
                typeof(Func<Extents3d,double,Extents3d,double,bool>));
            var random=new Random(719);
            int proofs=0, disjoint=0;
            for(int trial=0;trial<4096;trial++){
                // Each solid occupies some unit cells in a box. The occupancy oracle
                // does not use the inclusion-exclusion formula under test.
                var occupancy=new HashSet<int>[2]; var bounds=new Extents3d[2];
                for(int i=0;i<2;i++){
                    var cells=occupancy[i]=new HashSet<int>();
                    int x=i*random.Next(5),y=i*random.Next(5),z=i*random.Next(5);
                    int u=x+random.Next(2,7),v=y+random.Next(2,7),w=z+random.Next(2,7);
                    bounds[i]=new Extents3d(new Point3d(x,y,z),new Point3d(u,v,w));
                    double density=trial%3==0?1:random.NextDouble();
                    for(int a=x;a<u;a++)for(int b=y;b<v;b++)for(int c=z;c<w;c++)
                        if(random.NextDouble()<density)cells.Add(a*100+b*10+c);
                }
                int va=occupancy[0].Count,vb=occupancy[1].Count;
                bool overlap=occupancy[0].Overlaps(occupancy[1]);
                bool proven=prove(bounds[0],va,bounds[1],vb);
                Check(proven==prove(bounds[1],vb,bounds[0],va),"asymmetric verdict");
                Check(!proven || overlap,"incorrect overlap at trial "+trial);
                if(proven)proofs++;
                if(!overlap)disjoint++;
            }
            Check(proofs>100 && disjoint>100,"insufficient coverage");
            Console.Write(" ("+proofs+" proven; "+disjoint+" disjoint)");
        });
        Run("exploded shared-face fixture: 200 mm3 overlap bypasses kernel",()=>{
            Exploded(); Solid3d.ForceKernelFailure=true;
            Proof(ExplodedPair());
        });
        Run("local nested shared-definition fixture",()=>{
            var cube=Def(0x31,"C3D_CUBE_10");
            var asm=Def(0x35,"*U1"); asm.IsAnonymous=true;
            Cube(0x34,cube,5);
            Insert(0x38,asm,cube,Matrix3d.Identity);
            Insert(0x3A,asm,cube,Move(8));
            Insert(0x3C,root,asm,Matrix3d.Identity);
            Solid3d.Reset(); Solid3d.ForceKernelFailure=true;
            Proof(Pair("3C/38/34","3C/3A/34"));
        });
        Run("inclusion-exclusion still positive with two deficits",()=>{
            Exploded(8,935,895);Solid3d.ForceKernelFailure=true;
            Proof(ExplodedPair());
        });
        Run("overlap bound equals zero: no proof",()=>{
            Exploded(8,900,900);Solid3d.ForceKernelFailure=true;
            Unresolved(ExplodedPair());
        });
        Run("two poor fills consume overlap despite each deficit being smaller than overlap",()=>{
            Exploded(8,875,875);Solid3d.KernelAnswer=false;
            Check(ExplodedPair()=="NO" && Solid3d.Kernel==1,"both deficits must be included");
        });
        Run("hollow pair with modeler failure is unresolved and identity skipped",()=>{
            Exploded(8,100,100);Solid3d.ForceKernelFailure=true;
            Unresolved(ExplodedPair());
            Check(Solid3d.Transforms==0,"unnecessary identity transform");
        });
        Run("modeler positive on low fill boxes",()=>{
            Exploded(8,100,100);
            Solid3d.KernelAnswer=true;
            Check(ExplodedPair()=="YES" && Solid3d.Kernel==1,"expected modeler positive");
            Check(Solid3d.Clones==Solid3d.Disposed,"clone leak");
        });
        Run("modeler negative on low fill boxes",()=>{
            Exploded(8,100,100);
            Solid3d.KernelAnswer=false;
            Check(ExplodedPair()=="NO" && Solid3d.Kernel==1,"expected modeler negative");
        });
        Run("translated failure includes full nested paths",()=>{
            ((Solid3d)db.Objects[0x1C]).MassProperties.Volume=1;
            Solid3d.ForceKernelFailure=true;
            Unresolved(Pair(leaf,"2A",Move(2)),leaf,"2A");
            Check(Solid3d.Transforms==1,"only non-identity applied");
        });
        Run("face contact falls through",()=>{
            Exploded(10);
            Check(ExplodedPair()=="NO","contact incorrectly classified");
        });
        Run("touch under forced kernel failure does not prove a positive",()=>{
            Exploded(10);Solid3d.ForceKernelFailure=true;
            Unresolved(ExplodedPair());
        });
        Run("tiny overlap under numerical tolerance does not prove a positive",()=>{
            Exploded(10-1e-13);Solid3d.ForceKernelFailure=true;
            Unresolved(ExplodedPair());
        });
        Run("impossible source mass never authorizes shortcut",()=>{
            Exploded(8,2500,800);Solid3d.ForceKernelFailure=true;FailClosed(ExplodedPair());
        });
        Run("exactly one nonidentity WCS translation",()=>{
            Exploded(8,1,1);
            Check(ExplodedPair(Move(-1))=="YES","expected positive");
            Check(Solid3d.Transforms==1,"incorrect transform dispatch");
        });
        Run("both candidate translations applied",()=>{
            Exploded(12);Solid3d.ForceKernelFailure=true;
            Proof(ExplodedPair(Move(2),Move(-2)));
        });
        Run("both owner translations separate close boxes",()=>{
            Exploded(8);
            Check(ExplodedPair(Move(-2),Move(2))=="NO","translation omitted");
        });
        Run("coincident full boxes",()=>{
            Exploded(0);Solid3d.ForceKernelFailure=true;
            Proof(ExplodedPair());
        });
        foreach(double scale in new[]{0.25,2.0}) {
            Run("uniform scale "+scale+" and determinant",()=>{
                var cubes=Def(0x31,"SCALED");
                Cube(0x34,cubes,0);
                var scaleMatrix=new Matrix3d(new double[]{scale,0,0,0, 0,scale,0,0, 0,0,scale,0,0, 0,0,0,1});
                var insert=Insert(0x38,root,cubes,scaleMatrix);
                insert.ScaleFactors=new Vector3d(scale,scale,scale);
                Cube(0x3A,root,8*scale,10*scale);
                Solid3d.Reset();Solid3d.ForceKernelFailure=true;
                Proof(Pair("38/34","3A"));
            });
        }
    }
    static int Main(){
        bool updated=typeof(Collision2022).GetMethod("ScanSelected")!=null;
        Run("synthetic probe",()=>{
            var result=Collision2022.Test(null);
            Check(result=="PASS","synthetic "+result);
            Check(Solid3d.Disposed==Solid3d.Clones+Solid3d.Created,"synthetic disposal");
        });
        Cases27();
#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
        CasesR5();
#endif
#if COLLISION_R6 || COLLISION_R8 || COLLISION_R10
        CasesR6();
#endif
#if COLLISION_R8 || COLLISION_R10
        CasesR8();
#endif
#if COLLISION_R10
        CasesR10();
#if COLLISION_R14
        CasesR14();
#if COLLISION_R17
        CasesCylinder();
        CasesSample();
#if COLLISION_R19
        CasesPrism();
        CasesTrack();
        CasesBuilder();
#if COLLISION_R19A
        CasesPreflight();
#if COLLISION_R19B
        CasesPrime();
#endif
#endif
#endif
#endif
#endif
#endif
        Run("nested world bounds",()=>{
            var rows=Rows(Collision2022.Scan(null),1,3);
            var a=rows[leaf];
            Check(a.MinPoint.Equals(new Point3d(9,2,-1))&&a.MaxPoint.Equals(new Point3d(11,4,1)),"wrong composed transform");
            Check(rows.ContainsKey("18A34/1B/1D")&&rows.ContainsKey("2A"),"other paths");
        });
        Run("scan static anonymous",()=>{
            parent.IsAnonymous=true;parent.Name="*U1";
            if(updated)Rows(Collision2022.Scan(null),1,3);else FailClosed(Collision2022.Scan(null));
        });
        Run("nested + top-level reference-only blocks",()=>{
            var guides=Def(0x61,"GUIDE");Add(0x62,new Line(),guides);Insert(0x63,parent,guides,Move(6));Insert(0x64,root,guides,Move(7));
            if(updated)Rows(Collision2022.Scan(null),3,3);else FailClosed(Collision2022.Scan(null));
        });
        Run("xref",()=>{parent.IsFromExternalReference=true;FailClosed(Collision2022.Scan(null));FailClosed(Pair(leaf,"2A"));});
        Run("overlay",()=>{parent.IsFromOverlayReference=true;FailClosed(Collision2022.Scan(null));});
        Run("dependent",()=>{child.IsDependent=true;FailClosed(Collision2022.Scan(null));});
        Run("layout",()=>{parent.IsLayout=true;FailClosed(Collision2022.Scan(null));});
        Run("dynamic insert",()=>{pin.IsDynamicBlock=true;FailClosed(Collision2022.Scan(null));});
        Run("dynamic definition",()=>{parent.IsDynamicBlock=true;FailClosed(Collision2022.Scan(null));});
        Run("attributes",()=>{pin.AttributeCollection.Add(new ObjectId(0x89)); FailClosed(Collision2022.Scan(null));});
        Run("constant flat ATTDEF",()=>{parent.HasAttributeDefinitions=true;Add(0x2C,new AttributeDefinition{Constant=true},parent);Rows(Collision2022.Scan(null),2,3);});
        Run("nonconstant ATTDEF",()=>{parent.HasAttributeDefinitions=true;Add(0x2C,new AttributeDefinition(),parent);FailClosed(Collision2022.Scan(null));});
        Run("constant thick ATTDEF",()=>{parent.HasAttributeDefinitions=true;Add(0x2C,new AttributeDefinition{Constant=true,Thickness=2},parent);FailClosed(Collision2022.Scan(null));});
        Run("unloaded XREF",()=>{parent.IsFromExternalReference=true;parent.IsUnloaded=true;FailClosed(Collision2022.Scan(null));});
        Run("unexpected unloaded flag on local definition",()=>{parent.IsUnloaded=true;Rows(Collision2022.Scan(null),1,3);});
        Run("zero volume leaf",()=>{((Solid3d)db.Objects[0x1C]).MassProperties.Volume=0;FailClosed(Collision2022.Scan(null));});
        Run("missing shape",()=>{((Solid3d)db.Objects[0x1C]).IsNull=true;FailClosed(Collision2022.Scan(null));});
        Run("selected nested unsupported",()=>{Add(0x9A,new Entity{TypeName="AcDbProxyEntity"},child);FailClosed(Selected("18A34","2A"));});
        Run("selected two instances",()=>{Insert(0xAB,root,parent,Move(3));Rows(Selected("18A34","AB"),0,4);});
        Run("selected same root distinct leaf, both moved",()=>FailClosed(Pair(leaf,"18A34/1B/1D",Move(1),Move(1))));
        Run("selected mirrored",()=>{pin.ScaleFactors=new Vector3d(-1,1,1);FailClosed(Selected("18A34"));});
        Run("inventory cap and scope",()=>{for(int i=0;i<260;i++)Box(0xA00+i,root);FailClosed(Collision2022.Scan(null));Rows(Selected("18A34","2A"),0,3);});
        Run("clip",()=>{pin.ExtensionDictionary=new ObjectId(0x12);FailClosed(Collision2022.Scan(null));});
        Run("mirror",()=>{pin.ScaleFactors=new Vector3d(-1,1,1);FailClosed(Collision2022.Scan(null));});
        Run("nonuniform",()=>{pin.ScaleFactors=new Vector3d(1,1,2);FailClosed(Collision2022.Scan(null));});
        Run("thick reference",()=>{Add(0x8E,new Line{Thickness=1},root);FailClosed(Collision2022.Scan(null));});
        Run("unsupported nested entity",()=>{Add(0x8E,new Entity{TypeName="AcDbProxyEntity"},child);FailClosed(Collision2022.Scan(null));});
        Run("cyclic nested insert",()=>{Insert(0x7A,child,parent,Move(0));FailClosed(Collision2022.Scan(null));});
        Run("two instances of one definition",()=>{
            Insert(0x3A,root,parent,Move(7,3));
            var rows=Rows(Collision2022.Scan(null),1,5);
            Check(rows.ContainsKey("3A/1B/1C"),"second instance skipped");
            Proof(Pair(leaf,"3A/1B/1C"));
        });
        Run("pair WCS delta and disposal",()=>{
            Check(Pair(leaf,"2A")=="NO","not separate");
            Check(Pair(leaf,"2A",Move(2))=="YES_VOLUME","delta in wrong frame");
            Check(Pair(leaf,"2A")=="NO","source mutated");
            Check(Solid3d.Kernel==2 && Solid3d.Clones==Solid3d.Disposed,"resource or kernel invocation");
        });
        Run("pair same owner distinct leaf static",()=>{
            var reply=Pair(leaf,"18A34/1B/1D");
            if(updated)Proof(reply);else FailClosed(reply);
        });
        Run("pair same leaf",()=>FailClosed(Pair(leaf,leaf)));
        Run("pair same owner moved",()=>FailClosed(Pair(leaf,"18A34/1B/1D",Move(1))));
        Run("pair path owner mismatch",()=>FailClosed(Pair("18A34/1C","2A")));
        Run("pair forged handle",()=>FailClosed(Pair("18A34/1B/999","2A")));
        Run("pair nonfinite delta",()=>FailClosed(Pair(leaf,"2A",Move(double.NaN))));
        Run("pair shear",()=>{var m=Move(0);m.Data[4]=.7;FailClosed(Pair(leaf,"2A",m));});
        if(updated){
            var open = new TypedValue((int)LispDataType.ListBegin);
            var close = new TypedValue((int)LispDataType.ListEnd);
            var handle = new TypedValue((int)LispDataType.Text,"18A34");
            Run("single list",()=>Rows(Collision2022.ScanSelected(new ResultBuffer(open,handle,close)),0,2));
            Run("unbalanced list",()=>FailClosed(Collision2022.ScanSelected(new ResultBuffer(open,handle))));
            Run("nested list",()=>FailClosed(Collision2022.ScanSelected(new ResultBuffer(open,open,handle,close,close))));
            Run("extra args",()=>FailClosed(Collision2022.ScanSelected(new ResultBuffer(open,handle,close,handle))));
            Run("selected roots only, unselected xref",()=>{
                var x=Def(0x8A,"XREF");x.IsFromExternalReference=true;Insert(0x8B,root,x,Move(0));
                FailClosed(Collision2022.Scan(null));
                db.Read.Clear();
                var rows=Rows(Selected("18A34","2A"),0,3);
                Check(rows.ContainsKey(leaf)&&rows.ContainsKey("2A"),"missing selected");
                Check(!db.Read.Contains(0x8A),"visited unrelated xref");
            });
            Run("selected xref",()=>{parent.IsFromExternalReference=true;FailClosed(Selected("18A34","2A"));});
            Run("selected nested leaf refused",()=>FailClosed(Selected("1C","2A")));
            Run("selected missing root refused",()=>FailClosed(Selected("18A34","BADA55")));
            Run("selected malformed handle",()=>FailClosed(Selected("18A34/1B","2A")));
            Run("selected empty",()=>FailClosed(Selected()));
            Run("selected duplicate",()=>FailClosed(Selected("2A","2A")));
        }
        Console.WriteLine((updated?"Patched":"Baseline")+" tests: "+run+", failures: "+failed);
        return failed;
    }
}
