#if JOG_R18
using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.AutoCAD.DatabaseServices;
using C3DMove.Jog;

static partial class Tests
{
    static object[] Spring(double bottom = 15, double roller = 3, double spin = 0) =>
        new object[] { "SPRING", 0.0, bottom, 23.0, 5.0, 2.0, roller, spin, 10.0 };

    static void CheckMesh(SubDMesh mesh, double bottom)
    {
        const double tolerance = 1e-8;
        Assert(mesh.ColorIndex == 40 && mesh.Points.Length > 100);
        Assert(Math.Abs(mesh.Points.Min(p => p.Y) - bottom) < tolerance);
        Assert(Math.Abs(mesh.Points.Max(p => p.Y) - 23) < tolerance);
        Assert(mesh.Points.All(p => Math.Abs(p.X) <= 2.25 && Math.Abs(p.Z - 5) <= 2.25));
        Assert(mesh.Points.Min(p => p.Z) < 3 && mesh.Points.Max(p => p.Z) > 7);
        var edges = new HashSet<(int, int)>();
        for (int i = 0; i < mesh.Faces.Length; )
        {
            int count = mesh.Faces[i++];
            Assert(count >= 3);
            for (int j = 0; j < count; ++j)
            {
                int a = mesh.Faces[i+j], b = mesh.Faces[i+(j+1)%count];
                Assert(a >= 0 && a < mesh.Points.Length && a != b);
                Assert(edges.Add((a, b)));
            }
            i += count;
        }
        Assert(edges.All(e => edges.Contains((e.Item2, e.Item1))), "open tube or reversed face");
    }

    static void CheckSpoke(Polyline line, double bottom, double spin)
    {
        Assert(line.Points.Count == 2 && line.ConstantWidth > 0);
        Assert(line.Elevation > 10 && line.Elevation < 10.01);
        var a = line.Points[0];
        var b = line.Points[1];
        Assert(a.X == 0 && a.Y == bottom - 3);
        Assert(Math.Abs(b.X - a.X - 2.55 * Math.Cos(spin)) < 1e-8);
        Assert(Math.Abs(b.Y - a.Y - 2.55 * Math.Sin(spin)) < 1e-8);
    }

    static void SpringTests()
    {
        Test("roller spring contracts, reverses signed spin and hides on plain SHOW", () => {
            ReadyPair();
            double[] values = { Math.PI/2, -Math.PI/2, 3340000.0 };
            for (int i = 0; i < values.Length; ++i)
            {
                double bottom = 15 + i*3;
                Expect(Bridge.Show(Args(token, i+1, 0, TwoRows(), Spring(bottom, 3, values[i]))),
                       "PREVIEW_SHOWN", token, i+1);
                Assert(Preview.Live.Count == 2 && Preview.Live.All(x => x.Displays == i+1));
                CheckMesh(Preview.Live.OfType<SubDMesh>().Single(), bottom);
                CheckSpoke(Preview.Live.OfType<Polyline>().Single(), bottom, values[i]);
                Poll("TICK");
            }
            var drawables = Preview.Live.ToArray();
            Expect(Bridge.Show(Args(token, 4, 0, TwoRows())), "PREVIEW_SHOWN", token, 4);
            Assert(Preview.Live.Count == 0 && drawables.All(x => x.Disposed));
            Click(4); End();
        });
        Test("flat spring has no spoke and orbit keeps the same WCS mesh", () => {
            ReadyPair();
            Expect(Bridge.Show(Args(token, 1, 0, TwoRows(), Spring(14, 0))), "PREVIEW_SHOWN", token, 1);
            var mesh = (SubDMesh)Preview.Live.Single();
            CheckMesh(mesh, 14);
            Input.Current = new Sample { Inside = true, Middle = true, Mask = 4 };
            Poll("PAUSE"); Poll("PAUSE");
            Assert(mesh.Displays > 1 && Preview.Live.Single() == mesh);
            CheckMesh(mesh, 14);
            End();
            Assert(mesh.Disposed);
        });
        Test("interrupted flat frame restores roller spoke and pitch with prior poses", () => {
            ReadyPair();
            Expect(Bridge.Show(Args(token, 1, 0, TwoRows(4), Spring(15, 3, -1.1))), "PREVIEW_SHOWN");
            var old = Preview.Live.OfType<Polyline>().Single();
            Input.Current = HeldArrow(2);
            Poll("TICK");
            Input.Queue.Enqueue(Input.Current);
            Input.Current = Input.Idle;
            Expect(Bridge.Show(Args(token, 2, 2, TwoRows(7), Spring(19, 0))), "STOP", "INPUT_CHANGED");
            Assert(old.Disposed && Preview.Last[0].Matrix.ToArray()[3] == 4);
            CheckMesh(Preview.Live.OfType<SubDMesh>().Single(), 15);
            CheckSpoke(Preview.Live.OfType<Polyline>().Single(), 15, -1.1);
            Click(1); End();
        });
        foreach (bool spoke in new[] { false, true })
        Test("failed " + (spoke ? "spoke" : "coil") + " erase retains ownership for retry", () => {
            ReadyPair();
            Expect(Bridge.Show(Args(token, 1, 0, TwoRows(), Spring())), "PREVIEW_SHOWN");
            var retained = Preview.Live.Single(item => (item is Polyline) == spoke);
            Preview.BlockErase = retained;
            Expect(Bridge.End(Args(token)), "CANCEL", "PV_CLEANUP_PENDING");
            Assert(Preview.Live.Single() == retained && !retained.Disposed);
            Expect(Bridge.Start(null), "CANCEL");
            Preview.BlockErase = null;
            End();
            Assert(retained.Disposed);
        });
        Test("malformed spring packets are rejected before display", () => {
            foreach (var item in new (int index, object value)[] {
                (0, "FAKE"), (1, 0), (2, 23.0), (3, 12.0), (4, double.NaN),
                (5, 0.0), (6, -1.0), (7, double.PositiveInfinity), (8, 1e20) })
            {
                var packet = Spring();
                packet[item.index] = item.value;
                ReadyPair();
                Expect(Bridge.Show(Args(token, 1, 0, TwoRows(), packet)), "CANCEL");
                Assert(Preview.ShowCount == 0);
                End();
            }
            ReadyPair();
            Expect(Bridge.Show(Args(token, 1, 0, TwoRows(), Spring(), Spring())), "CANCEL");
            End();
            Ready();
            Expect(Bridge.Show(Args(token, 1, 0, Rows(), Spring())), "CANCEL", "SPRING_PARTS");
            End();
            token = (string)Expect(Bridge.Start(null), "READY")[1];
            Expect(Bridge.Begin(Args(token, TwoRows(), Spring())), "CANCEL", "TRAILING_ARGUMENTS");
            End();
        });
    }
}
#endif
