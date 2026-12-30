"""R19J and R19K on the complete drawing of the profile cam: nothing changes there.

The profile cam already confirmed with one publication. R19K opens the same way
for the other mechanisms, so the profile cam must keep every result, every
outside call, the seven places without a full read and its field names. The
start, the click and Esc run on functions that R19K did not touch; see
test_profile_every. One case of each is repeated here on the complete drawing.
"""
import os
from unittest import TestSuite

import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from onevery import OnEveryCore


class EveryDrawing(OnEveryCore, steady.Drawing):
    pass


class EveryDriving(clicking.Driving, EveryDrawing):
    pass


class Pairs:
    old, new = canceling.CancelDrawing, EveryDrawing


class Drives:
    old, new = canceling.CancelDriving, EveryDriving


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19J."""
    new = EveryDrawing
    counts = opening.GapTests.counts


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = EveryDrawing


class CommitChangeTests(Pairs, opening.CommitChangeTests):
    """The commit refuses the same changes at the same places."""


class ClickChangeTests(Drives, clicking.ClickChangeTests):
    SELECTED = (("confirm 1", "ledger type"), ("close 1", "integer as real"))
    SELECTED_ORBIT = (("orbit 1", "ledger value"),)


class CancelChangeTests(Drives, canceling.CancelChangeTests):
    SELECTED = (("close 1", "ledger type"), ("blocktypes 6", "solid text"))
    SELECTED_ORBIT = (("close 1", "integer as real"),)


class OrbitTests(Drives, clicking.OrbitTests):
    pass


class FieldTests(Drives, steady.DrawingPair):
    """C3DRESULT keeps all names and their order. The size of the drawing is new."""
    ADDED = ["blocks", "ledger-rows"]

    def names(self, kind):
        def play(case):
            case.cam_rows = 34
            case.open_drawing()
            out = []
            for angles, end in (((.05, .1), "CLICK"), (None, "CLICK"), ((.05,), "ESC")):
                status = case.run_drag(angles or (case.pose()[0],), end)[0]
                rows = case.g["*c3d-if-profile*"]
                names = [str(x[0] if isinstance(x, list) else x.car) for x in rows]
                known = [x for x in ("commit-path", "kind", "facets", *self.ADDED) if x in names]
                out.append((status, names, {k: case.field(rows, k) for k in known}))
            return out, len(case.record_rows())
        return self.one(kind, play)

    def test_names_and_order(self):
        (old, _), (new, rows) = self.names(self.old), self.names(self.new)
        self.assertEqual([x[0] for x in new], ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])
        for (_, before, values), (_, after, fields) in zip(old, new, strict=True):
            at = before.index("facets") + 1
            self.assertEqual(after, before[:at] + self.ADDED + before[at:])
            self.assertEqual(fields, {**values, "blocks": 2, "ledger-rows": rows})
        self.assertEqual([x[2].get("commit-path") for x in new], ["PROFILE_SINGLE_PUBLISH", "PROFILE_NO_CHANGE", None])


def load_tests(loader, tests, pattern):
    # EveryDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    cases = (EveryDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, OrbitTests, FieldTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    tables = (CommitChangeTests, ClickChangeTests, CancelChangeTests)
    if os.environ.get("RUN_ALL"):
        suite.addTests(loader.loadTestsFromTestCase(table) for table in tables)
        return suite
    suite.addTest(ClickChangeTests("test_the_next_drag_after_a_refusal"))
    for table in tables:
        suite.addTests(table(steady._case(*pair)) for pair in table.SELECTED)
    for table in tables[1:]:
        suite.addTests(table(steady._case("orbit " + step, name)) for step, name in table.SELECTED_ORBIT)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
