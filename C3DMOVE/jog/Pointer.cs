using System;
using System.Runtime.InteropServices;
using System.Diagnostics;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Acad = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace C3DMove.Jog
{
    // Synchronous, editor-thread only. Accept a new projection exclusively
    // after a verified orbit step in the original full-size model viewport.
    internal sealed class Pointer
    {
        [StructLayout(LayoutKind.Sequential)]
        struct Pixel { public int X, Y; }
        [StructLayout(LayoutKind.Sequential)]
        struct Rect { public int Left, Top, Right, Bottom; }

        [StructLayout(LayoutKind.Sequential)]
        struct ThreadInfo
        {
            public uint Size, Flags;
            public IntPtr Active, Focus, Capture, Menu, MoveSize, Caret;
            public Rect CaretRect;
        }
        [DllImport("user32.dll")] static extern bool GetGUIThreadInfo(uint id, ref ThreadInfo info);
        [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr window);
        [DllImport("user32.dll")] static extern bool GetCursorPos(out Pixel point);
        [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Pixel point);
        [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr window, out Rect rect);
        [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr window, ref Pixel point);
        [DllImport("user32.dll")] static extern bool IsChild(IntPtr parent, IntPtr child);
        [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
        [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr window, uint flags);
        [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] static extern IntPtr GetFocus();

        const uint Root = 2; // GA_ROOT
        readonly Document document;
        readonly IntPtr frame, root;
        readonly ObjectId viewport;
        readonly int number;
        readonly Pixel origin, size;
        readonly Matrix3d ucs;
        Projection current, orbitStart;
        Pixel orbitAnchor, orbitLast;
        Pixel? sample;
        internal IntPtr ViewHandle { get; }
        internal readonly FocusRecovery Recovery = new FocusRecovery();
        readonly Stopwatch clock = Stopwatch.StartNew();
        internal long ElapsedMs => clock.ElapsedMilliseconds;

        static bool Active(Document doc)
        {
            return doc != null && Acad.DocumentManager.MdiActiveDocument == doc &&
                   doc.IsActive && doc.Database.TileMode;
        }

        static Pixel Cursor()
        {
            if (!GetCursorPos(out Pixel p)) throw new InvalidOperationException("NO_CURSOR");
            return p;
        }

        static Pixel Origin(IntPtr window)
        {
            var p = new Pixel();
            if (!ClientToScreen(window, ref p)) throw new InvalidOperationException("NO_VIEW_ORIGIN");
            return p;
        }

        static Pixel Size(IntPtr window)
        {
            if (!GetClientRect(window, out Rect r) || r.Right <= 0 || r.Bottom <= 0)
                throw new InvalidOperationException("NO_VIEW_SIZE");
            return new Pixel { X = r.Right, Y = r.Bottom };
        }

        static void CheckSize(Pixel pixels)
        {
            // Both SCREENSIZE and Win32 client coordinates are in pixels on
            // the CAD thread. Allow a narrow viewport border, never a tiled
            // sub-view or a frame including toolbars. No WPF DIP conversion.
            object value = Acad.GetSystemVariable("SCREENSIZE");
            Point2d s;
            if (value is Point2d xy) s = xy;
            else if (value is Point3d xyz) s = new Point2d(xyz.X, xyz.Y);
            else if (value is double[] a && a.Length >= 2) s = new Point2d(a[0], a[1]);
            else throw new InvalidOperationException("SCREENSIZE_UNAVAILABLE");
            if (!(Math.Abs(s.X - pixels.X) <= 2 && Math.Abs(s.Y - pixels.Y) <= 2))
                throw new InvalidOperationException("SINGLE_VIEW_REQUIRED " + pixels.X + "x" +
                    pixels.Y + " SCREENSIZE=" + s.X + "x" + s.Y);
        }

        internal Pointer(Document doc)
        {
            if (!Active(doc)) throw new InvalidOperationException("ACTIVE_MODEL_REQUIRED");
            document = doc;
            frame = doc.Window.Handle;
            root = GetAncestor(frame, Root);
            if (frame == IntPtr.Zero || root == IntPtr.Zero || GetForegroundWindow() != root)
                throw new InvalidOperationException("DRAWING_NOT_FOREGROUND");

            // The document HWND may be an MDI frame. The window under the
            // pick must belong to that document and fill the model viewport.
            ViewHandle = WindowFromPoint(Cursor());
            if (ViewHandle != frame && !IsChild(frame, ViewHandle))
                throw new InvalidOperationException("PICK_OUTSIDE_VIEW");
            size = Size(ViewHandle);
            origin = Origin(ViewHandle);
            CheckSize(size);
            if (!Focused()) doc.Window.Focus();
            if (!Focused()) throw new InvalidOperationException("DRAWING_FOCUS_REQUIRED");

            number = Convert.ToInt32(Acad.GetSystemVariable("CVPORT"));
            viewport = doc.Database.CurrentViewportTableRecordId;
            if (number <= 1 || viewport.IsNull) throw new InvalidOperationException("NO_MODEL_VIEW");
            ucs = doc.Editor.CurrentUserCoordinateSystem;
            using (var view = doc.Editor.GetCurrentView())
                current = new Projection(view, ucs);
        }

        // Copy values only. Do not retain a native view record between polls.
        sealed class Projection
        {
            internal readonly Point2d Center;
            internal readonly Point3d Pivot;
            internal readonly Vector3d Right, Up, Direction;
            internal readonly double Width, Height, Twist;
            internal readonly Matrix3d DcsToUcs;
            readonly Point3d target;

            internal Projection(ViewTableRecord view, Matrix3d ucs)
            {
                RequireOrthographic(view);
                Center = view.CenterPoint;
                target = view.Target;
                Direction = view.ViewDirection;
                Twist = view.ViewTwist;
                Width = view.Width;
                Height = view.Height;

                // DCS z=0 is the target plane. In an orthographic view the
                // cursor delta is independent of depth, even edge-on to UCS.
                var dcsToWorld = Matrix3d.Rotation(-Twist, Direction, target) *
                    Matrix3d.Displacement(target - Point3d.Origin) *
                    Matrix3d.PlaneToWorld(Direction);
                Right = Vector3d.XAxis.TransformBy(dcsToWorld);
                Up = Vector3d.YAxis.TransformBy(dcsToWorld);
                Pivot = new Point3d(Center.X, Center.Y, 0).TransformBy(dcsToWorld);
                DcsToUcs = ucs.Inverse() * dcsToWorld;
            }

            internal void Verify(ViewTableRecord view)
            {
                RequireOrthographic(view);
                if (view.Width != Width || view.Height != Height || view.ViewTwist != Twist ||
                    !Center.IsEqualTo(view.CenterPoint) || !target.IsEqualTo(view.Target) ||
                    !Direction.IsEqualTo(view.ViewDirection))
                    throw new InvalidOperationException("VIEW_CHANGED");
            }
        }

        static void RequireOrthographic(ViewTableRecord view)
        {
            if (view.PerspectiveEnabled || view.FrontClipEnabled || view.BackClipEnabled ||
                !(view.Width > 0 && view.Height > 0 && view.ViewDirection.Length > 0))
                throw new InvalidOperationException("ORTHOGRAPHIC_VIEW_REQUIRED");
        }

        internal bool IsDrawingOwner(IntPtr owner)
        {
            return owner != IntPtr.Zero && (owner == ViewHandle || IsChild(owner, ViewHandle));
        }

        internal bool Focused()
        {
            return GetForegroundWindow() == root && IsDrawingOwner(GetFocus());
        }

        // Use this exact handle for both validation and keyboard reads.
        // Never direct PeekMessage at an unverified window or at HWND 0.
        internal IntPtr InputOwner(string stage, int mask)
        {
            IntPtr owner = GetFocus();
            if (GetForegroundWindow() != root)
                throw new InvalidOperationException("FOCUS_LOST_FOREGROUND " + stage + " MASK=" + mask);
            if (owner != IntPtr.Zero && GetAncestor(owner, Root) != root)
                throw new InvalidOperationException("FOCUS_LOST_WINDOW " + stage + " MASK=" + mask);
            return owner;
        }

        // AutoCAD can own mouse capture on the actual drawing canvas
        // between samples. Never release it or allow capture by a palette.
        string GuiGate(IntPtr owner)
        {
            if (GetForegroundWindow() != root) return "FOREGROUND";
            if (!IsWindowEnabled(root) || !IsWindowEnabled(frame) ||
                !IsWindowEnabled(ViewHandle)) return "DISABLED";
            var info = new ThreadInfo { Size = (uint)Marshal.SizeOf(typeof(ThreadInfo)) };
            if (!GetGUIThreadInfo(0, ref info)) return "GUI_INFO";
            if (info.Active != root || info.Focus != owner) return "OWNER_CHANGED";
            if (info.Capture != IntPtr.Zero && info.Capture != ViewHandle) return "CAPTURE";
            if (info.Menu != IntPtr.Zero || info.MoveSize != IntPtr.Zero ||
                (info.Flags & 0x1e) != 0) return "MENU";
            return null;
        }

        // PreTranslateMessage must never query AutoCAD, update projections
        // or change the cursor sample belonging to the current Lisp tick.
        internal bool OwnsDrawingKey(IntPtr hwnd)
        {
            if (hwnd == IntPtr.Zero || hwnd != GetFocus() ||
                (hwnd != ViewHandle && hwnd != frame) || GuiGate(hwnd) != null ||
                GetAncestor(ViewHandle, Root) != root || !IsWindowVisible(ViewHandle))
                return false;
            return GetCursorPos(out Pixel p) && OverDrawing(p);
        }

        internal string RestoreGate(IntPtr owner)
        {
            if (!Active(document) || document.Window.Handle != frame) return "DOCUMENT";
            return GuiGate(owner) ?? (Inside() ? null : "OUTSIDE");
        }

        internal string RestoreDrawingFocus(IntPtr owner)
        {
            CheckView();
            string gate = RestoreGate(owner);
            if (gate != null) return gate;
            document.Window.Focus();
            CheckView();
            return null;
        }

        void CheckContext()
        {
            if (!Active(document) || document.Window.Handle != frame ||
                GetAncestor(ViewHandle, Root) != root || !IsWindowVisible(ViewHandle) ||
                (ViewHandle != frame && !IsChild(frame, ViewHandle)))
                throw new InvalidOperationException("DRAWING_CHANGED");
            Pixel p = Origin(ViewHandle), s = Size(ViewHandle);
            CheckSize(size);
            if (p.X != origin.X || p.Y != origin.Y || s.X != size.X || s.Y != size.Y ||
                document.Database.CurrentViewportTableRecordId != viewport ||
                Convert.ToInt32(Acad.GetSystemVariable("CVPORT")) != number)
                throw new InvalidOperationException("VIEWPORT_CHANGED");
            if (!ucs.IsEqualTo(document.Editor.CurrentUserCoordinateSystem))
                throw new InvalidOperationException("UCS_CHANGED");
        }

        internal void CheckView()
        {
            sample = null;
            CheckContext();
            using (var view = document.Editor.GetCurrentView())
                current.Verify(view);
        }

        internal void StopOrbit() { orbitStart = null; }

        // The caller owns the Shift+middle gesture and the preview watcher.
        // Orbit only consumes Inside() samples. No input or command dispatch.
        internal bool OrbitStep()
        {
            if (!sample.HasValue || !Focused()) throw new InvalidOperationException("ORBIT_FOCUS");
            Pixel p = sample.Value;
            sample = null;
            CheckContext();
            Vector3d direction, right;
            using (var view = document.Editor.GetCurrentView())
            {
                current.Verify(view);
                if (orbitStart == null)
                {
                    orbitAnchor = orbitLast = p;
                    orbitStart = current;
                    return false;
                }
                if (p.X == orbitLast.X && p.Y == orbitLast.Y) return false;

                // Use the starting screen basis for the entire gesture.
                // No world-up cross product near a pole, no accumulated roll.
                double rate = Math.PI / Math.Max(size.X, size.Y);
                double yaw = (orbitAnchor.X - p.X) * rate;
                double pitch = (orbitAnchor.Y - p.Y) * rate;
                var rotation = Matrix3d.Rotation(yaw, orbitStart.Up, Point3d.Origin) *
                               Matrix3d.Rotation(pitch, orbitStart.Right, Point3d.Origin);
                direction = orbitStart.Direction.TransformBy(rotation);
                right = orbitStart.Right.TransformBy(rotation);

                // AutoCAD's zero-twist DCS axes can jump as the arbitrary
                // axis convention changes near +/-Z. Preserve the rotated
                // screen right vector, choosing the nearest equivalent twist.
                var zeroRight = Vector3d.XAxis.TransformBy(Matrix3d.PlaneToWorld(direction));
                double angle = Math.Atan2(direction.GetNormal().DotProduct(right.CrossProduct(zeroRight)),
                                          right.DotProduct(zeroRight));
                double delta = angle - current.Twist;
                view.ViewDirection = direction;
                view.ViewTwist = current.Twist + Math.Atan2(Math.Sin(delta), Math.Cos(delta));
                view.Target = orbitStart.Pivot;
                view.CenterPoint = Point2d.Origin;
                view.Width = orbitStart.Width;
                view.Height = orbitStart.Height;
                document.Editor.SetCurrentView(view);
            }

            // Compare physical axes and WCS center, since AutoCAD may
            // normalize twist or represent the pan by a different target.
            CheckContext();
            if (!Focused()) throw new InvalidOperationException("ORBIT_FOCUS");
            Projection actual;
            using (var view = document.Editor.GetCurrentView())
                actual = new Projection(view, ucs);
            double tolerance = Math.Max(1e-9, 1e-8 * orbitStart.Height);
            if (!(Math.Abs(actual.Width - orbitStart.Width) <= 1e-8 * orbitStart.Width &&
                  Math.Abs(actual.Height - orbitStart.Height) <= 1e-8 * orbitStart.Height &&
                  actual.Pivot.DistanceTo(orbitStart.Pivot) <= tolerance &&
                  (actual.Direction.GetNormal() - direction.GetNormal()).Length <= 1e-8 &&
                  (actual.Right - right).Length <= 1e-8))
                throw new InvalidOperationException("ORBIT_VIEW_MISMATCH");
            current = actual;
            orbitLast = p;
            return true;
        }

        bool OverDrawing(Pixel p)
        {
            return p.X >= origin.X && p.X - origin.X < size.X &&
                   p.Y >= origin.Y && p.Y - origin.Y < size.Y &&
                   WindowFromPoint(p) == ViewHandle;
        }

        internal bool Inside()
        {
            // Pair hit testing and coordinates in a single sample. Crossing
            // the edge before UcsPoint() must not cancel an otherwise valid
            // tick or introduce a coordinate from outside the canvas.
            Pixel p = Cursor();
            bool inside = OverDrawing(p);
            sample = inside ? p : (Pixel?)null;
            return inside;
        }

        internal Point3d UcsPoint()
        {
            if (!sample.HasValue && !Inside()) throw new InvalidOperationException("CURSOR_OUTSIDE_VIEW");
            Pixel p = sample.Value;
            sample = null;
            double x = (p.X - origin.X + 0.5) / size.X;
            double y = (p.Y - origin.Y + 0.5) / size.Y;
            return new Point3d(current.Center.X + (x - 0.5) * current.Width,
                               current.Center.Y + (0.5 - y) * current.Height, 0)
                               .TransformBy(current.DcsToUcs);
        }
    }
}
