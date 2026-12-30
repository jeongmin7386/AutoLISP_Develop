"""R19F and R19G on the same complete drawing: same results, one approved difference.

A ledger record is read many times in one commit. R19G compares every code and
value each time, but the TYPE of each value only once per record: for the first
one it reads and for the one it stores. The user approved that difference.
AutoCAD fixes the type of a value by its group code, so no known edit can cause
it. TYPE_ONLY below lists it completely; everything else stays as in R19F.
"""
import os
from unittest import TestSuite
from unittest.mock import patch

import test_profile_steady_drawing as steady
from full_drawing import Ename
from lisp import Pair, Runtime
from once import OnOnceCore

STEPS = steady.OutsideChangeTests.STEPS
TYPE_ONLY = ("ledger type", "ledger code type")


class OnceDrawing(OnOnceCore, steady.Drawing):
    pass


class Pairs:
    old, new = steady.SteadyDrawing, OnceDrawing


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The seven approved places and all other counts of R19F, against R19D."""
    new = OnceDrawing


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = OnceDrawing


class WorkTests(steady.DrawingPair):
    def watch(self, case):
        """The large ledger comparisons of one commit: did they take every TYPE?"""
        log, apply = [], Runtime._apply

        def wrap(vm, name, args):
            if case.closed and name in ("c3d-r19c-rows-p", "c3d-r19c-row-match") and len(args[0] or []) > 1000:
                if name == "c3d-r19c-rows-p":
                    log.append([])
                else:
                    log[-1].append("types")
            if case.closed and name == "vla-setxrecorddata":
                log.append("store")
            return apply(vm, name, args)

        with patch.object(Runtime, "_apply", wrap):
            return case.run_drag(), log, case.calls()

    def test_types_are_taken_for_the_first_and_for_the_stored_record_only(self):
        def play(case):
            case.follower_rows = 34
            case.open_drawing()
            # As after reopening a prepared drawing: nothing was encoded yet.
            case.g["*r19g-defs*"] = None
            return self.watch(case), case.state(), self.watch(case)

        first, state, second = self.one(OnceDrawing, play)
        for (output, log, calls), reused in ((first, None), (second, 2)):
            self.assertEqual(output[0], "DRAG_COMMITTED")
            store = log.index("store")
            self.assertEqual([i for i, x in enumerate(log) if x == ["types"]], [0, store+1])
            self.assertEqual(len(log)-1, 18)
            self.assertEqual((calls["record-types"], calls.get("encode-same")), (2, reused))
        (output, old, _), before, _ = self.one(steady.SteadyDrawing, play)
        self.assertEqual((first[0], state), (output, before))
        # R19F took every TYPE for all 15 equal records. The other three differ in a value.
        self.assertEqual(old.count(["types"]), 15)
        self.assertEqual(len(old)-1, 18)

    def test_a_definition_holds_no_entity_name(self):
        """The kept canonical form and tokens would otherwise depend on the drawing."""
        def names(value):
            if isinstance(value, Ename):
                return 1
            if isinstance(value, Pair):
                return names(value.car) + names(value.cdr)
            return sum(map(names, value)) if isinstance(value, list) else 0

        def play(case):
            case.open_drawing()
            self.assertEqual([x[2] is not None for x in case.g["*r19g-defs*"]], [True]*2, "C3DPROFILEPREP encodes both")
            case.run_drag()
            return [x[0] for x in case.g["*r19g-defs*"]], [x[2] is not None for x in case.g["*r19g-defs*"]], \
                names(case.g["*c3d-g6b-context*"] or case.insert("34"))

        definitions, encoded, elsewhere = self.one(OnceDrawing, play)
        self.assertEqual(len(definitions), 2)
        self.assertTrue(all(encoded))
        self.assertEqual(names(definitions), 0)
        self.assertGreater(elsewhere, 0)


class OutsideChangeTests(Pairs, steady.OutsideChangeTests):
    SELECTED = (("scan 1", "integer as real"), ("scan 2", "ledger value"), ("scan 2", "ledger type"),
                ("undo begin 1", "solid text"), ("undo begin 1", "ledger code type"), ("entmod 1", "ledger value"),
                ("entmod 2", "ledger type"), ("entmod 2", "extra solid row"), ("store 1", "ledger type"),
                ("store 1", "ledger code type"), ("undo end 1", "ledger value"), ("undo end 1", "ledger type"))

    def check(self, step, name):
        if name not in TYPE_ONLY or step == "store 1":
            # Also the first read of the stored record: its types are taken in full.
            return super().check(step, name)

        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return output, case.state()

        def plain(case):
            case.cam_rows = 6
            case.open_drawing()
            return case.run_drag(), case.state()

        old, new = self.one(self.old, play)[0], self.one(self.new, play)
        self.assertEqual(old[0], "RECOVERY_BLOCKED")
        self.assertIn("BIND_LEDGER_CHANGED", old[1])
        if step == "undo end 1":
            # Only reads after the last write differ, and only by type. What was
            # written is what an undisturbed commit writes.
            self.assertEqual(new, self.one(self.new, plain))
            self.assertEqual(new[0][0], "DRAG_COMMITTED")
        else:
            # The new record is still refused before the Undo group closes.
            self.assertEqual(new[0][0], "RECOVERY_BLOCKED")
            self.assertIn("NATIVE_LEDGER_WRITE_FAILED", new[0][1])
            self.assertEqual(new[0][3:5], (["34", "3B", "record"], ["_BEGIN"]))


for _step in STEPS:
    for _name in OutsideChangeTests.edits():
        setattr(OutsideChangeTests, steady._case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))


def load_tests(loader, tests, pattern):
    # OnceDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    cases = (OnceDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, WorkTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    if os.environ.get("RUN_ALL"):
        suite.addTests(loader.loadTestsFromTestCase(OutsideChangeTests))
    else:
        suite.addTests(OutsideChangeTests(steady._case(*pair)) for pair in OutsideChangeTests.SELECTED)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
