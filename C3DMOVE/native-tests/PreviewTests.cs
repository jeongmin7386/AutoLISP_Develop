#if COLLISION_R5 || COLLISION_R6 || COLLISION_R8 || COLLISION_R10
using System;
using System.Linq;
using System.Reflection;
using Autodesk.AutoCAD.Runtime;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using C3DMove;

partial class Harness {
    static string Live(double shift=0)=>Collision2022.Preview(Request("36/35","38", Move(shift)));
    static void Slider(double va=1000,double vb=1000){
        var b=Def(0x34,"SLIDER");
        Cube(0x35,b,5).MassProperties.Volume=va;
        Insert(0x36,root,b,Move(0));
        Cube(0x38,root,25).MassProperties.Volume=vb;
        Solid3d.Reset();
    }
    static void R5Clean(int clones=0,int kernels=0,int commits=1){
        Check(Solid3d.Kernel==kernels, "kernel count "+Solid3d.Kernel);
        Check(Solid3d.Clones==clones && Solid3d.Disposed==clones,"clones "+Solid3d.Clones+" disposed "+Solid3d.Disposed);
        Check(db.Closed==1 && db.Commits==commits,"commit or disposal "+db.Commits+"/"+db.Closed);
    }
    static void CasesR5(){
        Run("exact collision function registrations",()=>{
            var actual=typeof(Collision2022).GetMethods().SelectMany(m=>m.GetCustomAttributes<LispFunctionAttribute>()).Select(a=>a.Name).OrderBy(a=>a);
#if COLLISION_R19B
            Check(actual.SequenceEqual(new[]{"BOX","BUILDER","CYLINDER","LEVER","PAIR","PREFLIGHT","PREVIEW","PRIME","PRISM","PROOF","RAMP","SAMPLE","SAMPLEAT","SCAN","SELECTED","TEST","TRACK"}.Select(a=>"C3D_CI22_"+a+"_13")),"exports");
#elif COLLISION_R19A
            Check(actual.SequenceEqual(new[]{"BOX","BUILDER","CYLINDER","LEVER","PAIR","PREFLIGHT","PREVIEW","PRISM","PROOF","RAMP","SAMPLE","SCAN","SELECTED","TEST","TRACK"}.Select(a=>"C3D_CI22_"+a+"_12")),"exports");
#elif COLLISION_R19
            Check(actual.SequenceEqual(new[]{"BOX","BUILDER","CYLINDER","LEVER","PAIR","PREVIEW","PRISM","PROOF","RAMP","SAMPLE","SCAN","SELECTED","TEST","TRACK"}.Select(a=>"C3D_CI22_"+a+"_11")),"exports");
#elif COLLISION_R18
            Check(actual.SequenceEqual(new[]{"BOX","CYLINDER","LEVER","PAIR","PREVIEW","PROOF","RAMP","SAMPLE","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_10")),"exports");
#elif COLLISION_R17
            Check(actual.SequenceEqual(new[]{"BOX","CYLINDER","LEVER","PAIR","PREVIEW","PROOF","RAMP","SAMPLE","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_9")),"exports");
#elif COLLISION_R14
            Check(actual.SequenceEqual(new[]{"BOX","LEVER","PAIR","PREVIEW","PROOF","RAMP","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_8")),"exports");
#elif COLLISION_R10
            Check(actual.SequenceEqual(new[]{"BOX","PAIR","PREVIEW","PROOF","RAMP","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_7")),"exports");
#elif COLLISION_R8
            Check(actual.SequenceEqual(new[]{"BOX","PAIR","PREVIEW","PROOF","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_6")),"exports");
#elif COLLISION_R6
            Check(actual.SequenceEqual(new[]{"PAIR","PREVIEW","PROOF","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_5")),"exports");
#else
            Check(actual.SequenceEqual(new[]{"PAIR","PREVIEW","SCAN","SELECTED","TEST"}.Select(a=>"C3D_CI22_"+a+"_4")),"exports");
#endif
        });
        foreach(double dx in new[]{10,10-1e-9,10+1e-9,10.001,10.01,10.02}){
            Run("36/35 + 38 bounds fallback, X="+dx,()=>{
                Slider();Solid3d.ForceKernelFailure=true;
                string result=Live(dx);
                Check(result=="BOUND_TOUCH",result);
                R5Clean();
            });
        }
        Run("36/35 + 38 volume wins ahead of full-bound fallback",()=>{
            Slider();Solid3d.ForceKernelFailure=true;
            Proof(Live(10.03)); R5Clean();
        });
        Run("36/35 + 38 strict PAIR retains model failure",()=>{
            Slider(); Solid3d.ForceKernelFailure=true;
            var result=Pair("36/35","38",Move(10.01));Unresolved(result,"36/35","38");
            Check(result.Contains("STAGE=CHECK_INTERFERENCE"),result);
            R5Clean(2,1,0);
        });
        Run("36/35 + 38 strict PAIR still detects thin penetration",()=>{
            Slider();
            Check(Pair("36/35","38",Move(10.001))=="YES","strict thin failed");
            R5Clean(2,1);
        });
        Run("separate slider in direct preview probe still uses kernel",()=>{
            Slider();
            Check(Live(8)=="NO","disjoint");
            R5Clean(2,1);
        });
        Run("thin overlap with nearly filled boxes",()=>{
            Slider(999.5,999.2);Solid3d.ForceKernelFailure=true;
            Check(Live(10.02)=="BOUND_TOUCH","near fill");
            R5Clean();
        });
        Run("one low fill and one full box retains modeler",()=>{
            Slider(999.5,998.9);Solid3d.KernelAnswer=false;
            Check(Live(10.01)=="NO","asymmetric fill");
            R5Clean(2,1);
        });
        Run("very thin overlap on poor fill uses positional tolerance",()=>{
            Slider(150,500);Solid3d.ForceKernelFailure=true;
            Check(Live(10.00000001)=="BOUND_TOUCH","positional");
            R5Clean();
        });
        Run("Y contact with poor fills and X penetration",()=>{
            Slider(100,100);
            Check(Collision2022.Preview(Request("36/35","38",Move(12,10)))=="BOUND_TOUCH","y contact");
            R5Clean();
        });
        Run("Z contact with poor fills and X penetration",()=>{
            Slider(100,100);
            Check(Collision2022.Preview(Request("36/35","38",Matrix3d.Displacement(new Vector3d(12,0,10))))=="BOUND_TOUCH","z contact");
            R5Clean();
        });
        Run("large WCS increases positional uncertainty",()=>{
            Slider(100,100);Solid3d.ForceKernelFailure=true;
            Check(Collision2022.Preview(Request("36/35","38",Move(1e9+10.001),Move(1e9)))=="BOUND_TOUCH","far coordinates");
            R5Clean();
        });
        Run("actual kernel GeneralModelingFailure only",()=>{
            Slider(100,100);Solid3d.ForceKernelFailure=true;
            var result=Live(12);
            Check(result=="BOUND_MODEL",result);
            R5Clean(2,1);
        });
        foreach(bool hit in new[]{false,true}){
            Run("poor fills use normal preview modeler verdict "+hit,()=>{
                Slider(110,95);Solid3d.KernelAnswer=hit;
                var result=Live(12);
                Check(result==(hit?"YES":"NO"),result);
                R5Clean(2,1);
            });
        }
        Run("preview clone failure is strict",()=>{
            Slider(100,100);Solid3d.FailClone=true;
            var result=Live(12);FailClosed(result);
            Check(result.Contains("STAGE=CLONE"),result);
            R5Clean(0,0,0);
        });
        Run("preview transform error with same status code is strict",()=>{
            Slider(100,100);Solid3d.FailTransform=true;
            var result=Live(12);FailClosed(result);
            Check(result.Contains("STAGE=TRANSFORM_A"),result);
            R5Clean(2,0,0);
        });
        Run("non-AutoCAD exception with same error text is strict",()=>{
            Slider(100,100);Solid3d.FailNonCad=true;
            var result=Live(12);FailClosed(result);
            Check(result.Contains("STAGE=CHECK_INTERFERENCE"),result);
            R5Clean(2,1,0);
        });
        Run("different AutoCAD kernel error is strict",()=>{
            Slider(100,100);Solid3d.FailOtherCad=true;
            var result=Live(12);FailClosed(result);
            Check(result.Contains("InvalidInput STAGE=CHECK_INTERFERENCE"),result);
            R5Clean(2,1,0);
        });
        Run("clone disposal failure supersedes model failure",()=>{
            Slider(100,100);Solid3d.ForceKernelFailure=true;Solid3d.FailDispose=true;
            var result=Live(12);FailClosed(result);
            Check(result.Contains("STAGE=DISPOSE"),result);
            R5Clean(2,1,0);
        });
        foreach(bool partial in new[]{true,false}) foreach(bool dispose in new[]{true,false}){
            Run((dispose?"dispose":"commit")+" failure suppresses "+(partial?"BOUND_MODEL":"BOUND_TOUCH"),()=>{
                if(partial)Slider(100,100);else Slider();
                Solid3d.ForceKernelFailure=true;db.FailCommit=!dispose;db.FailClose=dispose;
                var result=Live(partial?12:10.01);FailClosed(result);
                Check(result.Contains("36/35 + 38"),result);
                R5Clean(partial?2:0,partial?1:0);
            });
        }
        Run("preview forged handle never a hold",()=>{
            Slider();FailClosed(Collision2022.Preview(Request("36/38","38", Move(10))));
            R5Clean(0,0,0);
        });
        Run("preview invalid matrix never a hold",()=>{
            Slider();FailClosed(Live(double.NaN));
            Check(db.Closed==0 && Solid3d.Kernel==0,"invalid matrix");
        });
        Run("preview identical path never a hold",()=>{
            Slider();FailClosed(Collision2022.Preview(Request("36/35","36/35")));
            Check(db.Closed==0 && Solid3d.Kernel==0,"same instance");
        });
    }
}
#endif
