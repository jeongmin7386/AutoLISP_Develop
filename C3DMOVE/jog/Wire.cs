using System;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;

namespace C3DMove.Jog
{
    internal sealed class Pose
    {
        public string Handle;
        public Matrix3d Matrix;
    }

    // The bridge uses a stream of Lisp atoms. Only list arguments carry
    // list markers, including each individual pose inside the outer list.
    internal sealed class Wire
    {
        const int MaxParts = 256;
        const int PoseAtoms = 15; // list markers, handle, translation and 3x3 rotation
        internal const int MaxValues = 5 + PoseAtoms * MaxParts; // PV_SHOW
        internal const int InspectValues = 2 * (2 + PoseAtoms) + 3 + 6;
        readonly List<TypedValue> values = new List<TypedValue>();
        int next;

        internal Wire(ResultBuffer args, int maxValues = MaxValues)
        {
            if (args == null) return;
            foreach (TypedValue item in args)
            {
                Require(values.Count < maxValues, "TOO_MANY_ARGUMENTS");
                values.Add(item);
            }
        }

        static void Require(bool ok, string reason)
        {
            if (!ok) throw new InvalidOperationException(reason);
        }

        internal void End() => Require(next == values.Count, "TRAILING_ARGUMENTS");

        bool At(LispDataType type) => next < values.Count && values[next].TypeCode == (int)type;

        object Take(LispDataType type)
        {
            Require(At(type), "EXPECTED_" + type);
            return values[next++].Value;
        }

        internal string Text()
        {
            string text = Take(LispDataType.Text) as string;
            Require(!string.IsNullOrEmpty(text), "EMPTY_TEXT");
            return text;
        }

        internal int Integer()
        {
            if (At(LispDataType.Int16))
            {
                object value = Take(LispDataType.Int16);
                if (value is short s) return s;
                if (value is int i && i >= short.MinValue && i <= short.MaxValue) return i;
            }
            else if (At(LispDataType.Int32) && Take(LispDataType.Int32) is int n) return n;
            throw new InvalidOperationException("INTEGER_EXPECTED");
        }

        double Number()
        {
            if (!At(LispDataType.Double)) return Integer();
            if (Take(LispDataType.Double) is double d && Math.Abs(d) <= 1e12) return d;
            throw new InvalidOperationException("INVALID_POSE_NUMBER");
        }

        static void CheckHandle(string text)
        {
            Require(text.Length <= 16 && long.TryParse(text, NumberStyles.AllowHexSpecifier,
                    CultureInfo.InvariantCulture, out long value) && value > 0
                && value.ToString("X", CultureInfo.InvariantCulture) == text, "INVALID_HANDLE");
        }

        string ReadHandle(HashSet<string> seen)
        {
            string text = Text();
            CheckHandle(text);
            Require(seen.Count < MaxParts && seen.Add(text), "TOO_MANY_OR_DUPLICATE_HANDLES");
            return text;
        }

        static void CheckPath(string path)
        {
            // Match Collision2022's maximum 24 nested references plus the solid.
            const int maxHandles = 25;
            Require(path.Length <= 17 * maxHandles, "ALERT_PATH_LENGTH");
            string[] handles = path.Split('/');
            Require(handles.Length <= maxHandles, "ALERT_PATH_DEPTH");
            foreach (string handle in handles) CheckHandle(handle);
        }

        internal double[] AlertBounds(string kind, string pathA, string pathB)
        {
            bool clear = kind == "CLEAR";
            if (clear)
                Require(pathA == "-" && pathB == "-", "ALERT_CLEAR_PATH");
            else
            {
                Require(kind == "BOUND_HOLD" || kind == "INTERFERENCE", "ALERT_KIND");
                CheckPath(pathA);
                CheckPath(pathB);
                Require(pathA != pathB, "ALERT_SAME_INSTANCE");
            }
            var bounds = new double[6];
            for (int i = 0; i < bounds.Length; ++i)
            {
                bounds[i] = Number();
                Require(!clear || bounds[i] == 0, "ALERT_CLEAR_BOUNDS");
                if (i >= 3) Require(bounds[i - 3] <= bounds[i], "ALERT_INVERTED_BOUNDS");
            }
            return bounds;
        }

        internal List<Pose> Rows()
        {
            var rows = new List<Pose>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            Take(LispDataType.ListBegin);
            while (!At(LispDataType.ListEnd))
            {
                Take(LispDataType.ListBegin);
                string handle = ReadHandle(seen);
                double x = Number(), y = Number(), z = Number();
                var matrix = new Matrix3d(new[] {
                    Number(), Number(), Number(), x,
                    Number(), Number(), Number(), y,
                    Number(), Number(), Number(), z,
                    0.0, 0.0, 0.0, 1.0
                });
                Take(LispDataType.ListEnd);
                Require(matrix.IsUniscaledOrtho(new Tolerance(1e-8, 1e-8))
                    && Math.Abs(matrix.GetDeterminant() - 1.0) < 1e-8, "RIGID_POSE_EXPECTED");
                rows.Add(new Pose { Handle = handle, Matrix = matrix });
            }
            Take(LispDataType.ListEnd);
            Require(rows.Count > 0, "EMPTY_POSES");
            return rows;
        }

#if JOG_R18
        double SpringNumber()
        {
            if (Take(LispDataType.Double) is double d && Math.Abs(d) <= 1e12) return d;
            throw new InvalidOperationException("INVALID_SPRING_NUMBER");
        }

        // Only PV_SHOW accepts this optional final list. The regular pose
        // reader is also used by BEGIN, BOUNDARY and INSPECT and stays strict.
        internal List<Pose> DisplayRows()
        {
            var rows = Rows();
            if (next == values.Count) return rows;
            Require(rows.Count == 2, "SPRING_PARTS");
            Take(LispDataType.ListBegin);
            Require(Text() == "SPRING", "SPRING_KIND");
            var frame = new SpringFrame(rows, SpringNumber(), SpringNumber(), SpringNumber(),
                SpringNumber(), SpringNumber(), SpringNumber(), SpringNumber(), SpringNumber());
            Take(LispDataType.ListEnd);
            Require(frame.Top > frame.Bottom && frame.Radius > 0 && frame.Roller >= 0, "SPRING_SIZE");
            return frame;
        }
#endif

        internal ResultBuffer BlockTypes(Document doc)
        {
            if (!(Take(LispDataType.ObjectId) is ObjectId token) || token.IsNull)
                throw new InvalidOperationException("MODEL_SPACE_TOKEN_REQUIRED");
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var handles = new List<string>();
            Take(LispDataType.ListBegin);
            while (!At(LispDataType.ListEnd)) handles.Add(ReadHandle(seen));
            Take(LispDataType.ListEnd);
            End();
            Require(handles.Count > 0, "EMPTY_HANDLES");

            Database db = doc.Database;
            var fields = new List<object> { "BLOCKTYPES", token };
            using (var tx = db.TransactionManager.StartOpenCloseTransaction())
            {
                var table = (BlockTable)tx.GetObject(db.BlockTableId, OpenMode.ForRead);
                var modelId = table[BlockTableRecord.ModelSpace];
                // tblobjname may identify the BLOCK begin entity. Verify its
                // identity against this drawing and echo the exact Lisp ename.
                if (token != modelId)
                {
                    var model = (BlockTableRecord)tx.GetObject(modelId, OpenMode.ForRead);
                    Require(token == model.BlockBeginId, "MODEL_SPACE_CHANGED");
                }
                foreach (string text in handles)
                {
                    long handle = long.Parse(text, NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture);
                    var id = db.GetObjectId(false, new Handle(handle), 0);
                    Require(!id.IsNull && id.IsValid && !id.IsErased && !id.IsEffectivelyErased
                        && id.Handle.Value == handle, "INVALID_BLOCK_HANDLE");
                    var block = tx.GetObject(id, OpenMode.ForRead) as BlockReference;
                    Require(block != null && block.OwnerId == modelId
                        && block.GetRXClass().Name == "AcDbBlockReference", "MODEL_SPACE_BLOCK_EXPECTED");
                    fields.Add(text);
                    fields.Add(block.IsDynamicBlock ? "DYNAMIC" : "STATIC");
                }
                tx.Commit();
            }
            return Reply(fields.ToArray());
        }

        internal static ResultBuffer Reply(params object[] fields)
        {
            var result = new TypedValue[fields.Length + 2];
            result[0] = new TypedValue((int)LispDataType.ListBegin);
            for (int i = 0; i < fields.Length; i++)
            {
                LispDataType type;
                switch (fields[i])
                {
                    case string _: type = LispDataType.Text; break;
                    case int _: type = LispDataType.Int32; break;
                    case double _: type = LispDataType.Double; break;
                    case Point3d _: type = LispDataType.Point3d; break;
                    case ObjectId _: type = LispDataType.ObjectId; break;
                    default: throw new InvalidOperationException("INVALID_REPLY_FIELD");
                }
                result[i + 1] = new TypedValue((int)type, fields[i]);
            }
            result[result.Length - 1] = new TypedValue((int)LispDataType.ListEnd);
            return new ResultBuffer(result);
        }
    }
}
