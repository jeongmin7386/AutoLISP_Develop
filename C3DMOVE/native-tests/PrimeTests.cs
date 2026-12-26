#if COLLISION_R19B
using System;
using System.Linq;
using System.Threading;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    static string PrimeKey(ResultBuffer request)
    {
        string key = Collision2022.Prime(request);
        Check(key.Length == 38 && key.StartsWith("TRACK:",StringComparison.Ordinal) &&
              key.Skip(6).All(c=>"0123456789ABCDEF".IndexOf(c)>=0), "not a preview key: "+key);
        return key;
    }

    static ResultBuffer AtArgs(string key, double angle) => new ResultBuffer(
        new TypedValue((int)LispDataType.Text,key), new TypedValue((int)LispDataType.Double,angle));

    static double[] AtValues(string key, double angle)
    {
        var reply = Collision2022.SampleAt(AtArgs(key,angle));
        var row = reply as ResultBuffer;
        Check(row!=null && row.Count==12 && row[0].TypeCode==(int)LispDataType.ListBegin &&
              row[1].TypeCode==(int)LispDataType.Text && (string)row[1].Value=="TRACK" &&
              row[11].TypeCode==(int)LispDataType.ListEnd,"SAMPLEAT reply "+reply);
        return row.Skip(2).Take(9).Select(field=>{
            Check(field.TypeCode==(int)LispDataType.Double,"non-numeric field");
            return (double)field.Value;
        }).ToArray();
    }

    static void StaleKey(ResultBuffer args)
    {
        var reply = Collision2022.SampleAt(args);
        Check((reply as string)=="CI22_ERROR TRACK_STALE","unexpected stale-key reply "+reply);
    }

    static void CasesPrime()
    {
        foreach (var shape in new[]{TrackCurve(12,10,7),TrackLobes(),
                                     TrackHalfCosine(10,4,140,40),TrackCurve(720,14,9)})
        foreach (double r in new[]{0.0,3.0})
            Run("SAMPLEAT equals TRACK n="+shape.Length+" x0="+shape[0].X+" r="+r,()=>{
                var key=PrimeKey(TrackRequest(shape,r,0,shape.Length==720));
                foreach(double angle in new[]{0.0,-1e6,1e6,-1e-10,1e-10,TrackTurn,-TrackTurn,13.8,-.123})
                {
                    var expected=TrackRead(shape,r,angle);
                    var actual=AtValues(key,angle);
                    Check(actual.SequenceEqual(expected),"changed numeric result");
                    TrackCertificate(shape,r,angle,actual);
                }
                Check(db.Read.Count==0 && db.WriteOpens==0 && db.Closed==0 && Solid3d.Kernel==0,
                      "CAD access from numeric preview");
            });

        Run("PRIME replaces even an identical request and never revives a stale key",()=>{
            var args=TrackRequest(TrackCurve(360,14,9),3,0);
            string first=PrimeKey(args), second=PrimeKey(args);
            Check(first!=second,"key reused");
            StaleKey(AtArgs(first,0));
            AtValues(second,0);
            var third=PrimeKey(TrackRequest(TrackLobes(),0,0));
            StaleKey(AtArgs(second,0));
            StaleKey(AtArgs(first,0));
            AtValues(third,0);
        });
        Run("SAMPLEAT owns a detached profile and full TRACK never replaces it",()=>{
            var shape=TrackCurve(360,14,9);
            var args=TrackRequest(shape,3,0);
            var key=PrimeKey(args);
            var expected=TrackRead(shape,3,.7);
            args.Clear();
            var reply=(ResultBuffer)Collision2022.SampleAt(AtArgs(key,.7));
            reply.Clear();
            shape[90]=new Point3d(0,9.000001,0);
            TrackNear(TrackRead(shape,3,0)[0],12.000001,"changed full profile");
            TrackNear(AtValues(key,0)[0],12,"primed profile mutated");
            TrackRead(TrackLobes(),0,-3.5);
            FailClosed(Collision2022.Track(null));
            Check(AtValues(key,.7).SequenceEqual(expected),"full call changed primed sample");
        });
        Run("PRIME refuses invalid profiles, nonzero phase, and clears prior key on failure",()=>{
            var shape=TrackCurve(360,14,9);
            var nonplanar=(Point3d[])shape.Clone();
            nonplanar[1]=new Point3d(1,2,.001);
            foreach(var bad in new[]{null,new ResultBuffer(),TrackRequest(shape,3,1e-12),
                TrackRequest(shape,-1,0),TrackRequest(shape,0,double.NaN),TrackRequest(shape,double.NaN,0),
                TrackRequest(TrackCurve(11,10,7),0,0),TrackRequest(TrackCurve(721,10,7),3,0),
                TrackRequest(nonplanar,3,0),TrackRequest(shape.Reverse().ToArray(),3,0),
                TrackRequest(TrackCurve(20,10,9,0,11),3,0)})
            {
                string key=PrimeKey(TrackRequest(shape,3,0));
                FailClosed(Collision2022.Prime(bad));
                StaleKey(AtArgs(key,0));
            }
        });
        Run("SAMPLEAT rejects missing, malformed and forged keys with no fallback",()=>{
            string key=PrimeKey(TrackRequest(TrackCurve(360,14,9),3,0));
            StaleKey(null);
            StaleKey(new ResultBuffer());
            foreach(var bad in new[]{null,"",key.ToLowerInvariant(),key+" ",key.Substring(1),
                                      "TRACK:00000000000000000000000000000000"})
                StaleKey(AtArgs(bad,0));
            var wrongType=AtArgs(key,0);
            wrongType[0]=new TypedValue((int)LispDataType.Double,key);
            StaleKey(wrongType);
            AtValues(key,.2);
        });
        Run("SAMPLEAT exact arity and finite angle range",()=>{
            string key=PrimeKey(TrackRequest(TrackCurve(360,14,9),3,0,true));
            var args=AtArgs(key,0);
            FailClosed(Collision2022.SampleAt(new ResultBuffer(args[0])));
            args.Add(args[1]);
            FailClosed(Collision2022.SampleAt(args));
            foreach(double bad in new[]{double.PositiveInfinity,double.NegativeInfinity,double.NaN,
                                         -1000000.01,1000000.01})
                FailClosed(Collision2022.SampleAt(AtArgs(key,bad)));
            args=AtArgs(key,0);
            foreach(var bad in new[]{new TypedValue((int)LispDataType.Text,"0"),
                                     new TypedValue((int)LispDataType.Double,"0"),
                                     new TypedValue((int)LispDataType.Double,null)})
                FailClosed(Collision2022.SampleAt(new ResultBuffer(args[0],bad)));
            foreach(var number in new[]{new TypedValue((int)LispDataType.Int16,(short)-3),
                                        new TypedValue((int)LispDataType.Int32,33)})
                Check(Collision2022.SampleAt(new ResultBuffer(args[0],number)) is ResultBuffer,"integer angle");
            AtValues(key,0);
        });
        Run("PRIME belongs to exactly one thread",()=>{
            var shape=TrackCurve(360,14,9);
            var owner=PrimeKey(TrackRequest(shape,0,0));
            string other=null;
            System.Exception error=null;
            var worker=new Thread(()=>{
                try {
                    StaleKey(AtArgs(owner,0));
                    other=PrimeKey(TrackRequest(shape,3,0));
                    StaleKey(AtArgs(owner,0));
                    TrackNear(AtValues(other,0)[0],12,"other thread");
                } catch(System.Exception ex) { error=ex; }
            });
            worker.Start();
            worker.Join();
            if(error!=null) throw error;
            Check(other!=null && other!=owner,"cross-thread key");
            StaleKey(AtArgs(other,0));
            TrackNear(AtValues(owner,0)[0],9,"owner thread");
        });
        Run("SAMPLEAT avoids per-sample vertex and edge allocations",()=>{
            var request=TrackRequest(TrackCurve(360,14,9),3,0);
            string key=PrimeKey(request);
            var pair=AtArgs(key,.3);
            request[request.Count-1]=pair[1];
            Check(Collision2022.Track(request) is ResultBuffer &&
                  Collision2022.SampleAt(pair) is ResultBuffer,"warmup");
            long start=GC.GetAllocatedBytesForCurrentThread();
            for(int i=0;i<128;i++) Check(Collision2022.Track(request) is ResultBuffer,"full measurement");
            long split=GC.GetAllocatedBytesForCurrentThread();
            for(int i=0;i<128;i++) Check(Collision2022.SampleAt(pair) is ResultBuffer,"preview");
            long end=GC.GetAllocatedBytesForCurrentThread();
            Console.Write(" 128 calls managed bytes TRACK="+(split-start)+" SAMPLEAT="+(end-split));
            Check(request.Count==364 && pair.Count==2 && end-split<(split-start)/4,"profile rebuilt per call");
        });
    }
}
#endif
