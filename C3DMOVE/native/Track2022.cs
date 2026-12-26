#if COLLISION_R19
using System;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;

namespace C3DMove
{
    public static partial class Collision2022
    {
        // Coordinates are relative to the pivot. Only immutable numbers are
        // cached, never drawing objects, owner paths or topology receipts.
#if COLLISION_R19B
        sealed class PrimedTrack
        {
            public readonly string Token;
            public readonly CamTrack Profile;

            public PrimedTrack(CamTrack profile)
            {
                Token = "TRACK:" + Guid.NewGuid().ToString("N").ToUpperInvariant();
                Profile = profile;
            }
        }

        [ThreadStatic] static PrimedTrack previewTrack;
#else
        [ThreadStatic] static CamTrack lastTrack;
#endif

        sealed class CamTrack
        {
            const double Tau = 2 * Math.PI;
            struct Edge
            {
                public double X, Y;       // outward unit normal
                public double Length, Turn;
                public double Station;    // CCW distance on the offset boundary
                public double Bearing;    // unwrapped clockwise angle of normal from +Y
            }

            struct Hit
            {
                public double Y, CX, CY, NX, NY;
                public double Station, Turns;
            }

#if COLLISION_R19B
            readonly System.Collections.ObjectModel.ReadOnlyCollection<Point3d> points;
#else
            readonly List<Point3d> points;
#endif
            readonly Edge[] edges;
            readonly double radius, minY, maxRadius, perimeter;
            readonly Hit home;

#if !COLLISION_R19B
            public bool Matches(List<Point3d> vertices, double r)
            {
                if (r != radius || vertices.Count != points.Count) return false;
                for (int i = 0; i < points.Count; ++i)
                    if (vertices[i].X != points[i].X || vertices[i].Y != points[i].Y)
                        return false;
                return true;
            }

#endif
            public CamTrack(List<Point3d> vertices, double r)
            {
#if COLLISION_R19B
                // ReadTrack owns this list. All coordinates are copied values,
                // with no references back to the Lisp packet or CAD database.
                points = vertices.AsReadOnly();
#else
                points = vertices;
#endif
                radius = r;
                edges = new Edge[points.Count];
                foreach (var p in points)
                    maxRadius = Math.Max(maxRadius, Math.Sqrt(p.X*p.X + p.Y*p.Y));
                double resolution = 1e-13 * maxRadius;
                Require(maxRadius > 1e-12 && (r == 0 || r > resolution), "TRACK_SCALE");
                minY = double.PositiveInfinity;
                for (int i = 0; i < points.Count; ++i)
                {
                    var p = points[i];
                    var q = points[(i+1) % points.Count];
                    double dx = q.X-p.X, dy = q.Y-p.Y;
                    double length = Math.Sqrt(dx*dx + dy*dy);
                    Require(length > resolution, "TRACK_EDGE");
                    double nx = dy/length, ny = -dx/length;
                    double h = p.X*nx + p.Y*ny;
                    Require(h > resolution, "TRACK_PIVOT_OR_WINDING");
                    minY = Math.Min(minY, h + r);
                    edges[i] = new Edge { X = nx, Y = ny, Length = length };
                }

                // Positive turns alone would admit a star or a repeated loop.
                // Require exactly one turn and the pivot inside every half-plane.
                double first = Math.Atan2(edges[0].X, edges[0].Y);
                double total = 0, lengthSum = 0;
                for (int i = 0; i < edges.Length; ++i)
                {
                    var e = edges[i];
                    var f = edges[(i+1) % edges.Length];
                    double turn = Math.Atan2(e.X*f.Y - e.Y*f.X, e.X*f.X + e.Y*f.Y);
                    Require(turn > 1e-12 && turn < Math.PI, "TRACK_CONVEXITY");
                    edges[i].Turn = turn;
                    edges[i].Station = lengthSum + radius*total;
                    edges[i].Bearing = first - total;
                    lengthSum += e.Length;
                    total += turn;
                }
                Require(Math.Abs(total-Tau) < 1e-9, "TRACK_WINDING");
                perimeter = lengthSum + radius*Tau;
                if (radius > 0) home = Roller(0, 1, 0);
            }

            Hit Flat(double c, double s)
            {
                int top = 0;
                double y = double.NegativeInfinity;
                for (int i = 0; i < points.Count; ++i)
                {
                    var p = points[i];
                    double h = s*p.X + c*p.Y;
                    if (h > y) { y = h; top = i; }
                }
                var v = points[top];
                double x = c*v.X - s*v.Y;
                // A horizontal support edge has infinitely many contact points.
                // Use its midpoint even when the end heights differ by a few ulps.
                for (int k = 0; k < 2; ++k)
                {
                    int j = (top + (k == 0 ? 1 : points.Count-1)) % points.Count;
                    var w = points[j];
                    if (y - (s*w.X + c*w.Y) <= 8e-15*maxRadius)
                    {
                        x = 0.5*(x + c*w.X - s*w.Y);
                        break;
                    }
                }
                return new Hit { Y = y, CX = x, CY = y, NY = 1 };
            }

            // The roller center follows the boundary of polygon + radius disk.
            // Moving CCW on that convex curve, the unique crossing from +X to
            // -X is on +Y. A piece is either a shifted edge or a circular join.
            Hit Roller(double angle, double c, double s)
            {
                for (int i = 0; i < edges.Length; ++i)
                {
                    int j = (i+1) % edges.Length;
                    var p = points[i];
                    var q = points[j];
                    var e = edges[i];
                    var f = edges[j];
                    double nx = c*e.X - s*e.Y, ny = s*e.X + c*e.Y;
                    double qx = c*q.X - s*q.Y;
                    double start = (c*p.X - s*p.Y) + radius*nx;
                    double end = qx + radius*nx;
                    double turn = 0, station, cx, cy;
                    if (start >= 0 && end <= 0 && start > end)
                    {
                        double u = start/(start-end);
                        cx = -radius*nx;
                        cy = (1-u)*(s*p.X + c*p.Y) + u*(s*q.X + c*q.Y);
                        station = e.Station + u*e.Length;
                    }
                    else if (end >= 0 && qx + radius*(c*f.X - s*f.Y) <= 0)
                    {
                        cx = qx;
                        cy = s*q.X + c*q.Y;
                        double vx = Math.Max(-1, Math.Min(1, -cx/radius));
                        double vy = Math.Sqrt((1-vx)*(1+vx));
                        turn = Math.Atan2(nx*vy - ny*vx, nx*vx + ny*vy);
                        Require(turn >= -1e-10 && turn <= e.Turn+1e-10, "TRACK_JOIN");
                        turn = Math.Max(0, Math.Min(e.Turn, turn));
                        station = e.Station + e.Length + radius*turn;
                        nx = vx;
                        ny = vy;
                    }
                    else continue;

                    // The outward normal is less than a quarter turn from the
                    // radial direction. It uniquely identifies the current lap
                    // even at the station seam, in reverse, and across many turns.
                    Require(ny > 0, "TRACK_NORMAL");
                    return new Hit {
                        Y = cy + radius*ny, CX = cx, CY = cy, NX = nx, NY = ny,
                        Station = station, Turns = Math.Round((angle - (e.Bearing-turn))/Tau)
                    };
                }
                throw new InvalidOperationException("TRACK_CROSSING");
            }

            public ResultBuffer Evaluate(double angle)
            {
                double c = Math.Cos(angle), s = Math.Sin(angle);
                var h = radius == 0 ? Flat(c,s) : Roller(angle,c,s);
                // In the rotating cam frame the no-slip roller turns by -s/r,
                // where s is clockwise travel of its center on the offset curve.
                double travel = home.Station - h.Station + (h.Turns-home.Turns)*perimeter;
                double spin = radius == 0 ? 0 : angle - travel/radius;
                var row = new TypedValue[12];
                row[0] = new TypedValue((int)LispDataType.ListBegin);
                row[1] = new TypedValue((int)LispDataType.Text, "TRACK");
                int i = 2;
                foreach (double value in new[] { h.Y, h.CX, h.CY, h.NX, h.NY, spin,
                                                  minY, maxRadius+radius, maxRadius })
                {
                    Require(!double.IsInfinity(value) && !double.IsNaN(value), "TRACK_NUMERIC");
                    row[i++] = new TypedValue((int)LispDataType.Double, value);
                }
                row[i] = new TypedValue((int)LispDataType.ListEnd);
                return new ResultBuffer(row);
            }
        }

        static double TrackNumber(TypedValue value)
        {
#if COLLISION_R19B
            if (value.TypeCode == (int)LispDataType.Double && value.Value is double d) return d;
            if (value.TypeCode == (int)LispDataType.Int16 && value.Value is short s) return s;
            if (value.TypeCode == (int)LispDataType.Int32 && value.Value is int i) return i;
            throw new InvalidOperationException("TRACK_NUMBER");
#else
            Require(value.Value != null && (value.TypeCode == (int)LispDataType.Double ||
                value.TypeCode == (int)LispDataType.Int16 || value.TypeCode == (int)LispDataType.Int32),
                "TRACK_NUMBER");
            return Convert.ToDouble(value.Value, CultureInfo.InvariantCulture);
#endif
        }

        static CamTrack ReadTrack(ResultBuffer args, out double angle)
        {
            Require(args != null, "TRACK_ARGUMENTS");
            var data = new List<TypedValue>();
            foreach (TypedValue value in args)
            {
                Require(data.Count < 5*720+4, "TRACK_ARGUMENTS");
                data.Add(value);
            }
            int end = data.Count - 3;
            Require(end >= 13 && data[0].TypeCode == (int)LispDataType.ListBegin &&
                data[end].TypeCode == (int)LispDataType.ListEnd, "TRACK_ARGUMENTS");
            double r = TrackNumber(data[end+1]);
            angle = TrackNumber(data[end+2]);
            Require(r >= 0 && r <= Limit && Math.Abs(angle) <= 1e6, "TRACK_RANGE");
            var vertices = new List<Point3d>(Math.Min(end-1,720));
            for (int i = 1; i < end; ++i)
            {
                Require(vertices.Count < 720, "TRACK_POINT_COUNT");
                Point3d p;
                if (data[i].TypeCode == (int)LispDataType.Point3d)
                    p = (Point3d)data[i].Value;
                else
                {
                    // Accept an explicit list of three reals as well as an
                    // ADS 3D point. A pair of numbers is never a 3D point.
                    Require(i+4 < end && data[i].TypeCode == (int)LispDataType.ListBegin &&
                        data[i+4].TypeCode == (int)LispDataType.ListEnd, "TRACK_POINT");
                    p = new Point3d(TrackNumber(data[i+1]), TrackNumber(data[i+2]), TrackNumber(data[i+3]));
                    i += 4;
                }
                Require(Math.Abs(p.X) <= Limit && Math.Abs(p.Y) <= Limit && p.Z == 0, "TRACK_XY");
                vertices.Add(p);
            }
            Require(vertices.Count >= 12, "TRACK_POINT_COUNT");
#if COLLISION_R19B
            // Full TRACK requests are independent measurements. Neither read
            // nor update the preview slot, even for numerically equal profiles.
            return new CamTrack(vertices,r);
#else
            if (lastTrack == null || !lastTrack.Matches(vertices,r))
                lastTrack = new CamTrack(vertices,r);
            return lastTrack;
#endif
        }

        [LispFunction("C3D_CI22_TRACK" + Abi)]
        public static object Track(ResultBuffer args)
        {
            try
            {
                var track = ReadTrack(args,out double angle);
                return track.Evaluate(angle);
            }
            catch (System.Exception ex) { return Error(ex); }
        }

#if COLLISION_R19B
        [LispFunction("C3D_CI22_PRIME" + Abi)]
        public static string Prime(ResultBuffer args)
        {
            // A failed replacement must not leave an older preview active.
            previewTrack = null;
            try
            {
                var track = ReadTrack(args,out double angle);
                Require(angle == 0.0,"TRACK_PRIME_ANGLE");
                var current = new PrimedTrack(track);
                previewTrack = current;
                return current.Token;
            }
            catch (System.Exception ex) { return Error(ex); }
        }

        [LispFunction("C3D_CI22_SAMPLEAT" + Abi)]
        public static object SampleAt(ResultBuffer args)
        {
            try
            {
                var current = previewTrack;
                Require(current != null && args != null,"TRACK_STALE");
                int count = 0;
                double angle = 0;
                foreach (TypedValue value in args)
                {
                    if (count == 0)
                        Require(value.TypeCode == (int)LispDataType.Text &&
                                string.Equals(value.Value as string,current.Token,StringComparison.Ordinal),
                                "TRACK_STALE");
                    else if (count == 1)
                        angle = TrackNumber(value);
                    else throw new InvalidOperationException("TRACK_ARGUMENTS");
                    count++;
                }
                Require(count > 0,"TRACK_STALE");
                Require(count == 2,"TRACK_ARGUMENTS");
                Require(Math.Abs(angle) <= 1e6,"TRACK_RANGE");
                return current.Profile.Evaluate(angle);
            }
            catch (System.Exception ex) { return Error(ex); }
        }
#endif
    }
}
#endif
