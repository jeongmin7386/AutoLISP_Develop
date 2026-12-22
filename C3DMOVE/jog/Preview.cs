using System;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.GraphicsInterface;
using Application = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace C3DMove.Jog
{
    // One preview belongs to one input token. Only detached copies are
    // transformed. Their source entities remain visible and untouched.
    internal sealed partial class Preview
    {
        sealed class Part
        {
            internal string Handle;
            internal Matrix3d InitialInverse;
            internal Matrix3d Source;
            internal BlockReference Ghost;
            internal bool Displayed;
#if JOG_R10A
            internal List<OutlineEdge> Edges;
            internal Matrix3d OutlinePose;
            internal bool OutlineShown;
#endif
        }

        readonly Document document;
        readonly Database db;
        readonly ObjectId viewport;
        readonly List<Part> parts = new List<Part>();
        readonly List<Action> detach = new List<Action>();
        readonly IntegerCollection viewports = new IntegerCollection();
        TransientManager manager;
        volatile bool dirty;
        volatile int viewThread;
        bool started, ready, closing, drawing, refresh;

        static void Require(bool condition, string code)
        {
            if (!condition) throw new InvalidOperationException(code);
        }

        internal Preview(Document doc)
        {
            Require(doc != null, "PV_NO_DOCUMENT");
            document = doc;
            try
            {
                db = doc.Database;
                viewport = db.CurrentViewportTableRecordId;
            }
            catch (Exception ex) { throw new InvalidOperationException("PV_DATABASE", ex); }
            Check();
        }

        void Modified(object sender, ObjectEventArgs args)
        {
            // A synchronous SetCurrentView may modify the active VPORT.
            // Never suppress another reactor's change to a source or obstacle.
            try
            {
                if (viewThread == Environment.CurrentManagedThreadId && sender is Database owner
                    && owner == db && args.DBObject is ViewportTableRecord record
                    && record.GetType() == typeof(ViewportTableRecord)
                    && record.Database == db && record.ObjectId == viewport
                    && db.CurrentViewportTableRecordId == viewport) return;
            }
            catch (Exception) { /* an unreadable notification invalidates the preview */ }
            dirty = true;
        }

        void Changed(object sender, ObjectEventArgs args) { dirty = true; }
        void Erased(object sender, ObjectErasedEventArgs args) { dirty = true; }
        void Leaving(object sender, DocumentCollectionEventArgs args)
        {
            if (args.Document == document) dirty = true;
        }

        void Watch()
        {
            db.ObjectModified += Modified;
            detach.Add(() => db.ObjectModified -= Modified);
            db.ObjectAppended += Changed;
            detach.Add(() => db.ObjectAppended -= Changed);
            db.ObjectUnappended += Changed;
            detach.Add(() => db.ObjectUnappended -= Changed);
            db.ObjectReappended += Changed;
            detach.Add(() => db.ObjectReappended -= Changed);
            db.ObjectErased += Erased;
            detach.Add(() => db.ObjectErased -= Erased);
            Application.DocumentManager.DocumentToBeDeactivated += Leaving;
            detach.Add(() => Application.DocumentManager.DocumentToBeDeactivated -= Leaving);
        }

        internal void Check()
        {
            try
            {
                Require(!closing && !dirty, "PV_SOURCE_CHANGED");
                Require(document == Application.DocumentManager.MdiActiveDocument
                    && db != null && !db.IsDisposed && db == document.Database
                    && db == HostApplicationServices.WorkingDatabase && db.TileMode,
                    "PV_DOCUMENT_CHANGED");
                Require(!viewport.IsNull && viewport.IsValid && !viewport.IsErased
                    && !viewport.IsEffectivelyErased && db.CurrentViewportTableRecordId == viewport,
                    "PV_VIEWPORT_CHANGED");
            }
            catch (InvalidOperationException) { dirty = true; throw; }
            catch (Exception ex)
            {
                dirty = true;
                throw new InvalidOperationException("PV_CONTEXT", ex);
            }
        }

        internal void ViewChange(Action applyView)
        {
            Check();
            Require(ready && !drawing && applyView != null, "PV_NOT_READY");
            drawing = true;
            try
            {
                // The exemption ends before any redraw, including when the
                // orbit callback throws. All other notifications stay armed.
                viewThread = Environment.CurrentManagedThreadId;
                try { applyView(); }
                finally { viewThread = 0; }
                Check();
                foreach (Part p in parts)
                    if (p.Displayed) manager.UpdateTransient(p.Ghost, viewports);
#if JOG_R10A
                ReadOutlineView();
                foreach (Part p in parts)
                    if (p.Displayed) DrawOutline(p, p.Ghost.BlockTransform, true);
#endif
#if JOG_R18
                RefreshSpring();
#if JOG_R19
                if (profileVisible) DrawProfile(true, true);
#endif
#endif
                RefreshAlert();
                Check();
                document.Editor.UpdateScreen();
                refresh = false;
                Check();
            }
            catch (Exception ex)
            {
                dirty = true;
                if (ex is InvalidOperationException) throw;
                throw new InvalidOperationException("PV_VIEW_CHANGE", ex);
            }
            finally { drawing = false; }
        }

        static void CheckMatrix(Matrix3d matrix)
        {
            var a = matrix.ToArray();
            foreach (double v in a) Require(Math.Abs(v) <= 1e12, "PV_POSE_RANGE");
            Require(a[12] == 0 && a[13] == 0 && a[14] == 0 && a[15] == 1
                && matrix.IsUniscaledOrtho(new Tolerance(1e-8, 1e-8))
                && Math.Abs(matrix.GetDeterminant() - 1) < 1e-8, "PV_NONRIGID_POSE");
        }

        ObjectId ResolveHandle(string handle)
        {
            long value;
            Require(long.TryParse(handle, NumberStyles.AllowHexSpecifier,
                    CultureInfo.InvariantCulture, out value) && value > 0
                    && handle == value.ToString("X", CultureInfo.InvariantCulture),
                    "PV_HANDLE");
            ObjectId id = db.GetObjectId(false, new Handle(value), 0);
            Require(!id.IsNull && id.IsValid && !id.IsErased && !id.IsEffectivelyErased
                && id.Handle.Value == value, "PV_SOURCE_ID");
            return id;
        }

        void Capture(Transaction tx, ObjectId model, Pose row, HashSet<ObjectId> seen)
        {
            Require(row != null, "PV_ROW");
            CheckMatrix(row.Matrix);
            ObjectId id = ResolveHandle(row.Handle);
            Require(seen.Add(id), "PV_SOURCE_ID");
            var source = tx.GetObject(id, OpenMode.ForRead) as BlockReference;
            Require(source != null && source.GetRXClass().Name == "AcDbBlockReference"
                && source.ObjectId == id && source.OwnerId == model && source.Visible
                && source.AttributeCollection.Count == 0 && !source.IsDynamicBlock,
                "PV_UNSUPPORTED_INSERT");
            var definition = (BlockTableRecord)tx.GetObject(source.BlockTableRecord, OpenMode.ForRead);
            Require(!definition.IsLayout && !definition.IsFromExternalReference
                && !definition.IsFromOverlayReference && !definition.IsDependent
                && !definition.IsDynamicBlock, "PV_UNSUPPORTED_DEFINITION");
            var scale = source.ScaleFactors;
            Matrix3d initial = source.BlockTransform;
            Require(scale.X == 1 && scale.Y == 1 && scale.Z == 1
                && initial.IsEqualTo(row.Matrix, new Tolerance(1e-8, 1e-7)),
                "PV_START_POSE_MISMATCH");
            var part = new Part { Handle = row.Handle, InitialInverse = row.Matrix.Inverse(),
                                  Source = initial };
            var ghost = (BlockReference)source.Clone();
            Require(ghost != null && ghost != source && ghost.ObjectId.IsNull, "PV_CLONE");
            part.Ghost = ghost;
            parts.Add(part);
            Require(ghost.BlockTableRecord == source.BlockTableRecord, "PV_CLONE_DEFINITION");
#if JOG_R10A
            CaptureOutline(tx, source, definition, part);
#endif
        }

        internal void Begin(List<Pose> rows)
        {
            Check();
            Require(!started && rows != null && rows.Count > 0 && rows.Count <= 256, "PV_BEGIN");
            started = true;
            try
            {
                Watch();
                Check();
                manager = TransientManager.CurrentTransientManager;
                Require(manager != null, "PV_NO_GRAPHICS");
                using (var tx = db.TransactionManager.StartOpenCloseTransaction())
                {
                    var table = (BlockTable)tx.GetObject(db.BlockTableId, OpenMode.ForRead);
                    ObjectId model = table[BlockTableRecord.ModelSpace];
                    Require(db.CurrentSpaceId == model, "PV_MODEL_SPACE");
                    var seen = new HashSet<ObjectId>();
                    foreach (var row in rows) Capture(tx, model, row, seen);
                    tx.Commit();
                }
                Check();
#if JOG_R10A
                ReadOutlineView();
                Check();
#endif
                ready = true;
            }
            catch (Exception ex)
            {
                Close();
                if (ex is InvalidOperationException) throw;
                throw new InvalidOperationException("PV_CAPTURE", ex);
            }
        }

        void Display(Entity item, ref bool displayed)
        {
            if (displayed) manager.UpdateTransient(item, viewports);
            else
            {
                // A throw leaves registration uncertain. Retain ownership
                // until an erase succeeds. Never fall back to a foreground layer.
                displayed = true;
                displayed = manager.AddTransient(item, TransientDrawingMode.Main, 128, viewports);
                Require(displayed, "PV_ADD");
            }
        }

        bool Release(Entity item, ref bool displayed)
        {
            try
            {
                if (displayed)
                {
                    if (!manager.EraseTransient(item, viewports)) return false;
                    displayed = false;
                    refresh = true;
                }
                if (!item.IsDisposed) item.Dispose();
                return true;
            }
            catch (Exception) { return false; } // still owned for retry
        }

        internal void Show(List<Pose> rows) => Show(rows, false);

        internal bool ShowBoundary(List<Pose> rows, string pathA, string pathB, double[] bounds)
        {
            // Stage the accepted pose first so the red copy uses its new
            // transform. Alert flushes the pending redraw once, even if it
            // cannot build the optional marker and has to remove it.
            Show(rows, true);
            return Alert("BOUND_HOLD", pathA, pathB, bounds);
        }

        void Show(List<Pose> rows, bool deferRedraw)
        {
            Check();
            Require(ready && !drawing, "PV_NOT_READY");
            drawing = true;
            try
            {
                Require(rows != null && rows.Count == parts.Count, "PV_COUNT");
                for (int i = 0; i < parts.Count; ++i)
                {
                    Require(rows[i] != null && rows[i].Handle == parts[i].Handle, "PV_ORDER");
                    CheckMatrix(rows[i].Matrix);
                }
                Require(ClearAlert(), "PV_CLEANUP_PENDING");
                for (int i = 0; i < parts.Count; ++i)
                {
                    Part p = parts[i];
                    // Apply the absolute world displacement to the original
                    // transform every frame, avoiding accumulated motion drift.
                    Matrix3d delta = rows[i].Matrix * p.InitialInverse;
                    Matrix3d target = delta * p.Source;
                    p.Ghost.BlockTransform = target;
                    Require(p.Ghost.BlockTransform.IsEqualTo(target, new Tolerance(1e-8, 1e-7)),
                            "PV_TRANSFORM_MISMATCH");
                    Display(p.Ghost, ref p.Displayed);
                }
#if JOG_R10A
#if JOG_R19
                DrawProfile(rows is SpringFrame, false);
#endif
                foreach (Part p in parts) DrawOutline(p, p.Ghost.BlockTransform, false);
#endif
#if JOG_R18
                DrawSpring(rows as SpringFrame);
#endif
                Check();
                refresh = true;
                if (deferRedraw) return;
                document.Editor.UpdateScreen();
                refresh = false;
                Check();
            }
            catch (Exception ex)
            {
                dirty = true;
                if (ex is InvalidOperationException) throw;
                throw new InvalidOperationException("PV_DISPLAY", ex);
            }
            finally { drawing = false; }
        }

        internal void Close()
        {
            Require(!drawing, "PV_BUSY");
            bool wasClean = !closing && !dirty;
            closing = true;
            ready = false;
            // Never dispose a drawable while the graphics system still owns
            // a reference. A later END retries only the incomplete cleanup.
            bool alertCleared = ClearAlert();
#if JOG_R18
            alertCleared &= ClearSpring();
#if JOG_R19
            alertCleared &= ClearProfile();
#endif
#endif
            for (int i = parts.Count - 1; i >= 0; --i)
            {
                Part p = parts[i];
#if JOG_R10A
                bool outlined = ReleaseOutline(p);
                if (Release(p.Ghost, ref p.Displayed) && outlined) parts.RemoveAt(i);
#else
                if (Release(p.Ghost, ref p.Displayed)) parts.RemoveAt(i);
#endif
            }
            if (refresh)
            {
                try { document.Editor.UpdateScreen(); refresh = false; }
                catch (Exception) { /* retry after erasing the remaining ghosts */ }
            }
            for (int i = detach.Count - 1; i >= 0; --i)
            {
                try { detach[i](); detach.RemoveAt(i); }
                catch (Exception) { /* still subscribed for retry */ }
            }
            Require(alertCleared && parts.Count == 0 && detach.Count == 0 && !refresh, "PV_CLEANUP_PENDING");
            Require(!wasClean || !dirty, "PV_SOURCE_CHANGED");
        }
    }
}
