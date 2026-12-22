#if COLLISION_R19
using System;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using C3DMove;

partial class Harness
{
    const double TrackTurn = 2*Math.PI;

    static Point3d[] TrackCurve(int n, double a, double b, double phase = 0, double offset = 0)
    {
        return Enumerable.Range(0,n).Select(i => {
            double t = phase + TrackTurn*i/n;
            return new Point3d(offset+a*Math.Cos(t),b*Math.Sin(t),0);
        }).ToArray();
    }

    static Point3d[] TrackLobes()
    {
        return Enumerable.Range(0,360).Select(i => {
            double t = TrackTurn*i/360;
            double r = 12-1.1*Math.Cos(3*(t-Math.PI/2));
            return new Point3d(r*Math.Cos(t),r*Math.Sin(t),0);
        }).ToArray();
    }

    static Point3d[] TrackHalfCosine(double low, double lift, int ramp, int high)
    {
        return Enumerable.Range(0,360).Select(i => {
            int k = (360-i)%360;
            int u = k <= ramp ? k : Math.Max(0, Math.Min(ramp,2*ramp+high-k));
            double a = TrackTurn*k/360, t = Math.PI*u/ramp;
            double h = low + lift*(1-Math.Cos(t))/2;
            double dh = (k <= ramp ? 1 : -1)*lift*90/ramp*Math.Sin(t);
            return new Point3d(dh*Math.Cos(a)+h*Math.Sin(a),h*Math.Cos(a)-dh*Math.Sin(a),0);
        }).ToArray();
    }

    static ResultBuffer TrackRequest(Point3d[] pts, double r, double angle, bool triples = false)
    {
        var args = new ResultBuffer(new TypedValue((int)LispDataType.ListBegin));
        foreach (var p in pts)
        {
            if (triples)
            {
                args.Add(new TypedValue((int)LispDataType.ListBegin));
                args.Add(new TypedValue((int)LispDataType.Double,p.X));
                args.Add(new TypedValue((int)LispDataType.Double,p.Y));
                args.Add(new TypedValue((int)LispDataType.Int16,(short)0));
                args.Add(new TypedValue((int)LispDataType.ListEnd));
            }
            else args.Add(new TypedValue((int)LispDataType.Point3d,p));
        }
        args.Add(new TypedValue((int)LispDataType.ListEnd));
        args.Add(new TypedValue((int)LispDataType.Double,r));
        args.Add(new TypedValue((int)LispDataType.Double,angle));
        return args;
    }

    static double[] TrackRead(Point3d[] pts, double r, double angle, bool triples = false)
    {
        var result = Collision2022.Track(TrackRequest(pts,r,angle,triples));
        var rb = result as ResultBuffer;
        Check(rb != null && rb.Count == 12 && rb[0].TypeCode == (int)LispDataType.ListBegin &&
              rb[1].TypeCode == (int)LispDataType.Text && (string)rb[1].Value == "TRACK" &&
              rb[11].TypeCode == (int)LispDataType.ListEnd, "TRACK receipt "+result+" at "+angle);
        var row = new double[9];
        for (int i = 0; i < row.Length; ++i)
        {
            Check(rb[i+2].TypeCode == (int)LispDataType.Double, "non-real track field");
            row[i] = (double)rb[i+2].Value;
        }
        return row;
    }

    static void TrackNear(double actual, double expected, string what, double tolerance = 1e-9)
    {
        Check(Math.Abs(actual-expected) <= tolerance, what+" "+actual+" expected "+expected);
    }

    // Independent contact certificate: contact on a finite polygon edge, all
    // vertices behind its tangent, and follower through the same point.
    static void TrackCertificate(Point3d[] pts, double r, double angle, double[] h)
    {
        double c = Math.Cos(angle), s = Math.Sin(angle);
        TrackNear(h[3]*h[3]+h[4]*h[4],1,"normal");
        Check(h[4] > 0 && h[0] >= h[6]-1e-9 && h[0] <= h[7]+1e-9,"range");
        TrackNear(h[7],h[8]+r,"radius bound");
        TrackNear(h[2]+r*h[4],h[0],"height");
        if (r > 0) TrackNear(h[1]+r*h[3],0,"roller axis");
        else
        {
            TrackNear(h[4],1,"flat normal");
            TrackNear(h[5],0,"flat spin");
        }
        double x = c*h[1]+s*h[2], y = c*h[2]-s*h[1];
        double nx = c*h[3]+s*h[4], ny = c*h[4]-s*h[3];
        double nearest = double.PositiveInfinity;
        for (int i = 0; i < pts.Length; ++i)
        {
            var p = pts[i];
            var q = pts[(i+1)%pts.Length];
            Check((p.X-x)*nx+(p.Y-y)*ny < 1e-9,"negative surface gap");
            double dx = q.X-p.X, dy = q.Y-p.Y;
            double u = Math.Max(0,Math.Min(1,((x-p.X)*dx+(y-p.Y)*dy)/(dx*dx+dy*dy)));
            double ex = x-p.X-u*dx, ey = y-p.Y-u*dy;
            nearest = Math.Min(nearest,ex*ex+ey*ey);
        }
        Check(nearest < 1e-18,"missing finite contact");
    }

    static void CasesTrack()
    {
        Run("TRACK analytic regular polygon edge, vertex, arc and flat ties", () => {
            var pts = TrackCurve(12,10,10,Math.PI/2);
            double d = Math.PI/12, h = 10*Math.Cos(d);
            foreach (double r in new[] { 0.0, 3.0 })
            {
                var v = TrackRead(pts,r,0,true);
                TrackNear(v[0],10+r,"vertex");
                TrackNear(v[5],0,"zero spin");
                TrackNear(v[6],h+r,"global minimum");
                TrackNear(v[7],10+r,"global maximum");
                foreach (double a in new[] { -d,d,d+TrackTurn })
                {
                    var edge = TrackRead(pts,r,a);
                    TrackNear(edge[0],h+r,"edge");
                    TrackNear(edge[1],0,"edge midpoint");
                    TrackCertificate(pts,r,a,edge);
                }
            }
            var hit = TrackRead(pts,3,0.02);
            double x = -10*Math.Sin(.02);
            TrackNear(hit[1],x,"arc X");
            TrackNear(hit[0],10*Math.Cos(.02)+Math.Sqrt(9-x*x),"arc height");
            TrackNear(hit[5],Math.Asin(x/3),"rolling about fixed vertex");
            Check(db.Read.Count == 0 && db.Closed == 0 && Solid3d.Kernel == 0,"drawing accessed");
        });
        Run("TRACK all 360 sampled heights of half-cosine rise, dwell and fall", () => {
            var standard = TrackHalfCosine(10,4,140,40);
            for (int i = 0; i < 360; ++i)
            {
                double u = Math.Min(140,Math.Max(0,Math.Min(i,320-i)))/140.0;
                double[] row = TrackRead(standard,0,TrackTurn*i/360);
                TrackNear(row[0],12-2*Math.Cos(Math.PI*u),"half-cosine height");
            }
        });
        foreach (var shape in new[] {
            TrackCurve(360,14,9), TrackLobes(), TrackHalfCosine(10,4,140,40),
            TrackHalfCosine(3,2.99899,90,0), TrackCurve(13,10,7,0.03,9.5) })
        {
            Run("TRACK signed sweep contact and no-slip for "+shape.Length+" vertices x0="+shape[0].X, () => {
                foreach (double r in new[] { 0.0, 3.0 })
                for (int i = -180; i <= 180; ++i)
                {
                    double a = TrackTurn*(i+0.031)/173;
                    var row = TrackRead(shape,r,a);
                    TrackCertificate(shape,r,a,row);
                    if (r == 0) continue;
                    // Cam velocity at the point is (-cy,cx) per radian.
                    // Independently match its two components on the roller.
                    const double eps = 1e-6;
                    var plus = TrackRead(shape,r,a+eps);
                    var minus = TrackRead(shape,r,a-eps);
                    double spinRate = (plus[5]-minus[5])/(2*eps);
                    double riseRate = (plus[0]-minus[0])/(2*eps);
                    TrackNear(r*spinRate*row[4],-row[2],"rolling vx",1e-4);
                    TrackNear(riseRate-r*spinRate*row[3],row[1],"rolling vy",1e-4);
                }
            });
        }
        Run("TRACK unwrapped spin and phase survive offset seam and cyclic relabelling", () => {
            var pts = TrackLobes();
            var shifted = pts.Skip(90).Concat(pts.Take(90)).ToArray();
            double perimeter = 0;
            for (int i = 0; i < pts.Length; ++i)
            {
                var p = pts[i];
                var q = pts[(i+1)%pts.Length];
                double dx = q.X-p.X, dy = q.Y-p.Y;
                perimeter += Math.Sqrt(dx*dx+dy*dy);
            }
            foreach (double phi in new[] { -1e-10,0,1e-10,0.174,5.44 })
            foreach (int n in new[] { -159000,-4,0,8,159000 })
            {
                double a = phi+n*TrackTurn;
                var row = TrackRead(pts,3,a);
                var home = TrackRead(pts,3,phi);
                TrackNear(row[5],home[5]-n*perimeter/3,"unwrapped spin",5e-9);
                var rotated = TrackRead(shifted,3,a);
                for (int k = 0; k < row.Length; ++k)
                    TrackNear(rotated[k],row[k],"cyclic index "+k,1e-8);
            }
        });
        Run("TRACK cache distinguishes submillimetre changes, radius, 720 triples and integer arguments", () => {
            var pts = TrackCurve(720,14,9);
            TrackNear(TrackRead(pts,0,0,true)[0],9,"ellipse flat");
            TrackNear(TrackRead(pts,3,0)[0],12,"ellipse roller");
            pts[180] = new Point3d(0,9.000001,0);
            TrackNear(TrackRead(pts,3,0)[0],12.000001,"edited vertex");
            var args = TrackRequest(pts,0,0);
            args[args.Count-2] = new TypedValue((int)LispDataType.Int32,3);
            args[args.Count-1] = new TypedValue((int)LispDataType.Int16,(short)0);
            Check(Collision2022.Track(args) is ResultBuffer,"integer request");
            pts[180] = new Point3d(0,9.000001,0.01);
            FailClosed(Collision2022.Track(TrackRequest(pts,3,0)));
        });
        Run("TRACK rejects malformed, out-of-plane, invalid profile, winding and pivot", () => {
            var pts = TrackCurve(13,10,10);
            FailClosed(Collision2022.Track(null));
            FailClosed(Collision2022.Track(TrackRequest(pts,-1,0)));
            FailClosed(Collision2022.Track(TrackRequest(pts,0,double.NaN)));
            FailClosed(Collision2022.Track(TrackRequest(pts,0,1000000.01)));
            FailClosed(Collision2022.Track(TrackRequest(pts,double.PositiveInfinity,0)));
            FailClosed(Collision2022.Track(TrackRequest(TrackCurve(11,5,5),0,0)));
            FailClosed(Collision2022.Track(TrackRequest(TrackCurve(721,5,5),0,0)));
            FailClosed(Collision2022.Track(TrackRequest(TrackCurve(12,5,5,0,5),0,0)));
            FailClosed(Collision2022.Track(TrackRequest(pts.Reverse().ToArray(),3,0)));
            FailClosed(Collision2022.Track(TrackRequest(pts.Concat(pts).ToArray(),3,0)));
            FailClosed(Collision2022.Track(TrackRequest(pts.Select((p,i)=>pts[2*i%13]).ToArray(),3,0)));
            var args = TrackRequest(pts,0,0);
            args.Add(new TypedValue((int)LispDataType.Double,0.0));
            FailClosed(Collision2022.Track(args));
            pts[0] = pts[1];
            FailClosed(Collision2022.Track(TrackRequest(pts,3,0)));
            pts[0] = new Point3d(5,0,0);
            FailClosed(Collision2022.Track(TrackRequest(pts,3,0)));
            pts[0] = new Point3d(double.NaN,0,0);
            FailClosed(Collision2022.Track(TrackRequest(pts,3,0)));
        });
    }
}
#endif
