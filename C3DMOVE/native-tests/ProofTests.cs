#if COLLISION_R6 || COLLISION_R8 || COLLISION_R10
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using C3DMove;

partial class Harness
{
    // Even when a geometric test could settle the question, this endpoint
    // must only apply the lower bound to the read-only source pair.
    static string Diagnostic(ResultBuffer request)
    {
        Solid3d.FailClone = Solid3d.FailTransform = Solid3d.ForceKernelFailure = true;
        string answer = Collision2022.Proof(request);
        Check(Solid3d.Clones == 0 && Solid3d.Transforms == 0 && Solid3d.Kernel == 0 &&
              Solid3d.Created == 0 && Solid3d.Disposed == 0, "unexpected solid operation");
        return answer;
    }

    static void CasesR6()
    {
        foreach (double x in new[] { 8, 10, 10.01, 11, 34 })
        {
            Run("PROOF 36/35 + 38 at X=" + x, () => {
                Slider();
                var answer = Diagnostic(Request("36/35", "38", Move(x)));
                Check(answer == (x == 11 ? "YES_VOLUME" : "UNPROVEN"), answer);
                R5Clean();
            });
        }

        // The host represents irregular shapes by source mass and extents.
        Run("large voids consume all apparent overlap", () => {
            Slider(350, 490);
            Check(Diagnostic(Request("36/35", "38", Move(20))) == "UNPROVEN", "empty overlap possible");
            R5Clean();
        });
        Run("overlap still proven after deducting two small voids", () => {
            Slider(960, 970);
            Check(Diagnostic(Request("36/35", "38", Move(11))) == "YES_VOLUME", "missing proof");
            R5Clean();
        });
        Run("both diagnostic transforms are applied in WCS", () => {
            Slider();
            Check(Diagnostic(Request("36/35", "38", Move(8), Move(-3))) == "YES_VOLUME", "second delta");
            R5Clean();
        });
        Run("nested rotation followed by world translation", () => {
            Check(Diagnostic(Request(leaf, "2A", Move(2))) == "YES_VOLUME", "wrong transform order");
            R5Clean();
        });
        Run("placed volume accounts for uniform scale", () => {
            Slider();
            var insert = (BlockReference)db.Objects[0x36];
            insert.ScaleFactors = new Vector3d(2, 2, 2);
            insert.BlockTransform = new Matrix3d(new double[] { 2,0,0,0, 0,2,0,0, 0,0,2,0, 0,0,0,1 });
            Check(Diagnostic(Request("36/35", "38", Move(1))) == "YES_VOLUME", "unscaled mass");
            R5Clean();
        });
        Run("each diagnostic re-reads source placement and mass", () => {
            Slider();
            var args = Request("36/35", "38", Move(8));
            Check(Diagnostic(args) == "UNPROVEN", "initial clearance");
            ((BlockReference)db.Objects[0x36]).BlockTransform = Move(3);
            Check(Diagnostic(args) == "YES_VOLUME", "stale placement");
            ((Solid3d)db.Objects[0x35]).MassProperties.Volume = 100;
            Check(Diagnostic(args) == "UNPROVEN", "stale mass");
            Check(db.Commits == 3 && db.Closed == 3, "incomplete read transactions");
        });
        Run("invalid owner path stays an error", () => {
            Slider();
            FailClosed(Diagnostic(Request("36/38", "38", Move(11))));
            R5Clean(0, 0, 0);
        });
        Run("invalid transforms fail before reading", () => {
            Slider();
            FailClosed(Diagnostic(Request("36/35", "38", Move(double.NaN))));
            FailClosed(Diagnostic(Request(leaf, "18A34/1B/1D", Move(1))));
            Check(db.Closed == 0 && db.Read.Count == 0, "unexpected read");
        });
        foreach (bool close in new[] { false, true })
        foreach (int x in new[] { 8, 11 })
        {
            Run("PROOF " + (close ? "dispose" : "commit") + " failure at X=" + x, () => {
                Slider();
                db.FailClose = close;
                db.FailCommit = !close;
                string answer = Diagnostic(Request("36/35", "38", Move(x)));
                FailClosed(answer);
                Check(answer.Contains("36/35 + 38") && answer.Contains("STAGE=READ_COMMIT"), answer);
                R5Clean();
            });
        }
    }
}
#endif
