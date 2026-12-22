// Just the affine operations used by the visual regression cases. No solid kernel.
using System;
using System.Linq;

namespace Autodesk.AutoCAD.Geometry
{
    public sealed class IntegerCollection { }
    public readonly struct Tolerance { public Tolerance(double vector, double point) { } }
    public readonly struct Vector3d
    {
        public readonly double X, Y, Z;
        public Vector3d(double x, double y, double z) { X = x; Y = y; Z = z; }
    }
    public readonly struct Point2d
    {
        public readonly double X, Y;
        public Point2d(double x, double y) { X = x; Y = y; }
    }

    public readonly struct Point3d
    {
        public readonly double X, Y, Z;
        public Point3d(double x, double y, double z) { X = x; Y = y; Z = z; }
        public Point3d TransformBy(Matrix3d matrix)
        {
            var a = matrix.ToArray();
            return new Point3d(a[0]*X + a[1]*Y + a[2]*Z + a[3],
                               a[4]*X + a[5]*Y + a[6]*Z + a[7],
                               a[8]*X + a[9]*Y + a[10]*Z + a[11]);
        }
    }

    public readonly struct Matrix3d
    {
        readonly double[] data;
        public Matrix3d(double[] values) { data = values; }
        public double[] ToArray() => (double[])data.Clone();
        public static Matrix3d Identity => Scaling(1, default);
        static Vector3d Unit(Vector3d v)
        {
            double scale = Math.Max(Math.Abs(v.X), Math.Max(Math.Abs(v.Y), Math.Abs(v.Z)));
            if (!(scale > 0) || double.IsInfinity(scale)) throw new ArgumentException("Invalid plane normal");
            double x = v.X / scale, y = v.Y / scale, z = v.Z / scale;
            double length = Math.Sqrt(x*x + y*y + z*z);
            return new Vector3d(x / length, y / length, z / length);
        }
        // AutoCAD's arbitrary axis algorithm uses world Y near the poles.
        public static Matrix3d WorldToPlane(Vector3d normal)
        {
            var n = Unit(normal);
            var x = Unit(Math.Abs(n.X) < 1.0/64 && Math.Abs(n.Y) < 1.0/64
                ? new Vector3d(n.Z, 0, -n.X) : new Vector3d(-n.Y, n.X, 0));
            var y = new Vector3d(n.Y*x.Z - n.Z*x.Y, n.Z*x.X - n.X*x.Z, n.X*x.Y - n.Y*x.X);
            return new Matrix3d(new[] { x.X,x.Y,x.Z,0, y.X,y.Y,y.Z,0, n.X,n.Y,n.Z,0, 0,0,0,1 });
        }
        public static Matrix3d Scaling(double s, Point3d center) => new Matrix3d(new[] {
            s, 0, 0, (1-s)*center.X,  0, s, 0, (1-s)*center.Y,
            0, 0, s, (1-s)*center.Z,  0, 0, 0, 1
        });
        public static Matrix3d operator *(Matrix3d left, Matrix3d right)
        {
            var result = new double[16];
            for (int i = 0; i < 4; i++)
                for (int j = 0; j < 4; j++)
                    for (int k = 0; k < 4; k++)
                        result[4*i+j] += left.data[4*i+k] * right.data[4*k+j];
            return new Matrix3d(result);
        }
        public Matrix3d Inverse()
        {
            // Only rigid poses and viewing frames are inverted here.
            var inverse = Identity.data;
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 3; j++)
                {
                    inverse[4*i+j] = data[4*j+i];
                    inverse[4*i+3] -= data[4*j+i] * data[4*j+3];
                }
            return new Matrix3d(inverse);
        }
        public double GetDeterminant()
        {
            var a = data;
            return a[0]*(a[5]*a[10] - a[6]*a[9]) - a[1]*(a[4]*a[10] - a[6]*a[8])
                 + a[2]*(a[4]*a[9] - a[5]*a[8]);
        }
        public bool IsEqualTo(Matrix3d other, Tolerance tolerance) => data.SequenceEqual(other.data);
        public bool IsUniscaledOrtho(Tolerance tolerance = default)
        {
            double scale = 0;
            for (int i = 0; i < 3; i++)
                for (int j = 0; j <= i; j++)
                {
                    double dot = 0;
                    for (int k = 0; k < 3; k++) dot += data[4*i+k]*data[4*j+k];
                    if (i == 0) scale = dot;
                    if (Math.Abs(dot - (i == j ? scale : 0)) > 1e-8) return false;
                }
            return scale > 0;
        }
    }
}
