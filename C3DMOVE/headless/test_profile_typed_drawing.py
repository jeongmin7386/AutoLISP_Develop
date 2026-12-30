"""R19O on complete drawings, R19N beside it: without U, UNDO, REDO or MREDO before it, a CMOVE makes the same calls.

The commit, the click, the check after Esc and all other parts run on functions that R19O did not touch; see
test_profile_typed.py. One case of each is repeated here on the profile cam. The match with the drawing after U
is in test_profile_typed_undo.py for the other mechanisms, and here for the profile cam with solids of full length.
"""
import os
from unittest import TestSuite

import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_every_drawing as mechanisms
import test_profile_first_drawing as first
import test_profile_match_drawing as matched
import test_profile_report_drawing as report
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from ontyped import OnTypedCore
from test_profile_first_undo import Counted, kept, native
from test_profile_typed_undo import NEW, OLD, compared, of


class TypedDrawing(OnTypedCore, steady.Drawing):
    pass


class TypedDriving(clicking.Driving, TypedDrawing):
    pass


class TypedOpening(opening.Opening, TypedDrawing):
    new_fields = True


class Pairs:
    old, new = matched.MatchDrawing, TypedDrawing


class Drives:
    old, new = matched.MatchDriving, TypedDriving


class Openings:
    old, new = matched.MatchOpening, TypedOpening


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19N."""
    new = TypedDrawing
    counts = opening.GapTests.counts


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = TypedDrawing


class CommitChangeTests(Pairs, first.CommitChangeTests):
    pass


class ClickChangeTests(Drives, first.ClickChangeTests):
    pass


class CancelChangeTests(Drives, first.CancelChangeTests):
    pass


class StartChangeTests(Openings, first.StartChangeTests):
    """R19O refuses each change of the first start with the words of R19N, after the same reading."""


class FailedStartTests(Openings, first.FailedStartTests):
    pass


class UndoTests(Pairs, first.UndoTests):
    """The steps of the guide, with U and REDO, give the answers and the drawings of R19N."""


class SameCallsTests(report.Calls, Pairs, steady.DrawingPair):
    """Commits, a click without a move and an Esc, each without a match: every call of R19N in the same order."""
    @staticmethod
    def same(test, old, new, statuses):
        test.assertEqual([x[0] for x in new], statuses)
        for i, ((status, before, calls), (_, after, now)) in enumerate(zip(old, new, strict=True)):
            with test.subTest(command=i+1, status=status):
                test.assertTrue(after == before, "the answer, the values shown or the drawing")
                test.assertTrue(now == calls, "the calls")
                test.assertNotIn("c3d-r19o-typed", now)

    def test_the_profile_cam(self):
        def play(case):
            case.cam_rows = 6
            case.open_drawing(light=True)
            return [self.traced(case, *x) for x in (((.05, .1), "CLICK"), ((), "CLICK"), ((.05,), "ESC"), ((.15,), "CLICK"))]
        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        self.same(self, old, new, ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "DRAG_COMMITTED"])


@mechanisms.each("same")
class MechanismTests(report.Calls, mechanisms.MechanismCase):
    SELECTED = ("slider", "push", "cam", "linked")

    def same(self, name):
        def play(case):
            case.open_drawing()
            return [self.traced(case, *x) for x in ((), (case.back(),), ((),), (case.back(), "ESC"))]
        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        SameCallsTests.same(self, old, new, ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])


class LongSolidTests(Pairs, steady.DrawingPair):
    """From 32 rows on a solid is compared like the stored record. Behind the proof of that record it keeps its types."""
    def test_a_change_of_types_only_during_the_match(self):
        for count in (1, 2, 3, 4):              # Three readings by the match, then the first one by the start.
            def play(case):
                case.cam_rows = case.follower_rows = 34
                case.open_drawing(light=True)
                native(case, kept(case))
                before, watch = case.state(), Counted(case, None, "solids", count)
                watch.edit = steady.OutsideChangeTests.edits()["integer as real"]
                try:
                    answer = case.run_drag()
                except ValueError as refused:   # The part of CMOVE that makes a HOLD of it is not in this drawing.
                    answer = str(refused)
                return answer, watch.changed, watch.reads["solids"], case.state() == before, case.writes

            with self.subTest(reading=count):
                answer, *rest = self.both(play)
                self.assertRegex(answer, "^[A-Z]+(_[A-Z]+)+$")
                self.assertEqual(rest, [True, count, True, []])


class GuideTests(Pairs, steady.DrawingPair):
    """The steps of the guide, samples/JOG_2022_R19O.txt, on the profile cam with solids that have a type table, too."""
    def play(self, case):
        case.cam_rows = case.follower_rows = 34
        case.open_drawing()
        drawing, out = [kept(case)], []

        def one(angles, end="CLICK"):
            with compared() as (seen, calls):
                status = case.run_drag(angles, end)[0]
            rows = [x for x in case.g["*c3d-if-profile*"] if isinstance(x, list) and str(x[0]).endswith("-io")]
            work = {str(x[0]): {str(k[0]): case.field(k[1:], "calls") for k in x[1:] if isinstance(k, list)} for x in rows}
            names = [str(x[0] if isinstance(x, list) else x.car) for x in case.g["*c3d-if-profile*"]]
            out.append((status, seen, work, names, case.state(), calls))
            drawing.append(kept(case))

        one((.05, .1))                      # Steps 6 and 7.
        native(case, drawing[0])
        one((.05,))                         # Steps 9 and 10.
        one((.1,), "ESC")                   # Steps 11 and 12.
        native(case, drawing[0])
        native(case, drawing[2], "REDO")
        one((.1,))                          # Steps 15 and 16.
        return out

    def test_the_steps(self):
        old, new = (self.one(kind, self.play) for kind in (self.old, self.new))
        self.assertEqual([x[0] for x in new], ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_APPLY", "DRAG_COMMITTED"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            self.assertEqual((b[0], b[3:5]), (a[0], a[3:5]), f"answer, names shown and drawing of part {i+1}")
        for i in (0, 2):
            self.assertTrue(new[i] == old[i], "without a match nothing differs")
        # After U the record is decoded, which checks its types. After U and REDO this session has decoded it already,
        # so the first read is compared with all types. Behind it R19N took the types of ten more reads.
        for i, count, known in ((1, 18, False), (3, 17, True)):
            with self.subTest(part=i+1):
                (_, seen, before, *_), (_, now, after, *_) = old[i], new[i]
                refused = {} if known else {("values", False): 2}
                self.assertEqual(of(seen, "match"), {("new", True): 1, ("there", True): 10 if known else 9, **refused})
                self.assertEqual(of(now, "match"), {**({("new", True): 1} if known else refused),
                                                    ("values", True): 10, ("relied", True): 10})
                was, start = (of(x, "start") for x in (seen, now))
                self.assertEqual((was.pop(("there", True)), start.pop(("there" if known else "new", True))), (1, 1))
                self.assertEqual(start, was)
                for part in ("click", "commit"):
                    self.assertEqual(of(now, part), of(seen, part), part)
                # C3DRESULT: every number of R19N, and the one proof of the types.
                self.assertEqual(after["reconcile-io"].pop("record-types"), 1)
                self.assertEqual(after, before)
                self.assertEqual({k: after["reconcile-io"].get(k) for k in
                                  ("ledger-read", "compare", "all-bodies", "decode", "decode-exact")},
                                 {"ledger-read": 11, "compare": count, "all-bodies": 3, "decode": 3,
                                  "decode-exact": None if known else 1})
        # Part 3 is the Esc. Its start and its check are shown together, and it matches nothing.
        self.assertTrue({"start-total-ms", "cancel-total-ms"} < set(new[2][3]))
        self.assertFalse({"start-reconcile-ms", "reconcile-io"} & set(new[2][3]))
        self.assertNotIn("decode-exact", new[2][2]["start-io"])


def load_tests(loader, tests, pattern):
    # TypedDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    everything = bool(os.environ.get("RUN_ALL"))
    cases = (TypedDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, FailedStartTests,
             UndoTests, SameCallsTests, LongSolidTests, GuideTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    suite.addTests(MechanismTests("test_" + name)
                   for name in (mechanisms.TABLE if everything else MechanismTests.SELECTED))
    tables = (StartChangeTests, CommitChangeTests, ClickChangeTests, CancelChangeTests)
    if everything:
        suite.addTests(loader.loadTestsFromTestCase(table) for table in tables)
        return suite
    for table in tables:
        suite.addTests(table(steady._case(*pair)) for pair in table.SELECTED)
    for table in tables[2:]:
        suite.addTests(table(steady._case("orbit " + step, name)) for step, name in table.SELECTED_ORBIT)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
