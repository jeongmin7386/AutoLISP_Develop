"""R19N on complete drawings, R19M beside it: without U, UNDO, REDO or MREDO before it, a CMOVE makes the same calls.

The commit, the click, the check after Esc and all other parts run on functions that R19N did not touch; see
test_profile_match.py. One case of each is repeated here on the profile cam. The match with the drawing after U
is in test_profile_match_undo.py for the other mechanisms, and here for the profile cam with solids of full length.
"""
import os
from unittest import TestSuite

import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_every_drawing as mechanisms
import test_profile_first_drawing as first
import test_profile_report_drawing as report
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from onmatch import OnMatchCore
from test_profile_first_undo import kept, native
from test_profile_match_undo import NEW, OLD, compared, of, served


class MatchDrawing(OnMatchCore, steady.Drawing):
    pass


class MatchDriving(clicking.Driving, MatchDrawing):
    pass


class MatchOpening(opening.Opening, MatchDrawing):
    new_fields = True


class Pairs:
    old, new = report.ReportDrawing, MatchDrawing


class Drives:
    old, new = report.ReportDriving, MatchDriving


class Openings:
    old, new = report.ReportOpening, MatchOpening


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19M."""
    new = MatchDrawing
    counts = opening.GapTests.counts


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = MatchDrawing


class CommitChangeTests(Pairs, first.CommitChangeTests):
    pass


class ClickChangeTests(Drives, first.ClickChangeTests):
    pass


class CancelChangeTests(Drives, first.CancelChangeTests):
    pass


class StartChangeTests(Openings, first.StartChangeTests):
    """R19N refuses each change of the first start with the words of R19M, after the same reading."""


class FailedStartTests(Openings, first.FailedStartTests):
    pass


class UndoTests(Pairs, first.UndoTests):
    """The steps of the guide, with U and REDO, give the answers and the drawings of R19M."""


class SameCallsTests(report.Calls, Pairs, steady.DrawingPair):
    """Commits, a click without a move and an Esc, each without a match: every call of R19M in the same order."""
    @staticmethod
    def same(test, old, new, statuses):
        test.assertEqual([x[0] for x in new], statuses)
        for i, ((status, before, calls), (_, after, now)) in enumerate(zip(old, new, strict=True)):
            with test.subTest(command=i+1, status=status):
                test.assertTrue(after == before, "the answer, the values shown or the drawing")
                test.assertTrue(now == calls, "the calls")
                test.assertNotIn("c3d-r19n-held", now)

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


class GuideTests(Pairs, steady.DrawingPair):
    """The steps of the guide, samples/JOG_2022_R19N.txt, on the profile cam with solids that have a type table, too."""
    def play(self, case):
        case.cam_rows = case.follower_rows = 34
        case.open_drawing()
        drawing, out = [kept(case)], []

        def one(angles, end="CLICK"):
            with compared() as seen:
                status = case.run_drag(angles, end)[0]
            rows = [x for x in case.g["*c3d-if-profile*"] if isinstance(x, list) and str(x[0]).endswith("-io")]
            work = {str(x[0]): {str(k[0]): case.field(k[1:], "calls") for k in x[1:] if isinstance(k, list)} for x in rows}
            names = [str(x[0] if isinstance(x, list) else x.car) for x in case.g["*c3d-if-profile*"]]
            out.append((status, seen, work, names, case.state()))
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
            self.assertEqual((b[0], b[3:]), (a[0], a[3:]), f"the answer, the names shown and the drawing in part {i+1}")
        for i in (0, 2):
            self.assertEqual(new[i], old[i], "without a match nothing differs")
        # After U the record is decoded; after U and REDO this session has decoded it already. R19M collected
        # the types for all typed comparisons but one, once more than on a drawing with short solids: here their
        # tables drove one of the record out.
        for i, count, typed, refused in ((1, (17, 18), 10, 1), (3, (17, 17), 11, 0)):
            with self.subTest(part=i+1):
                (_, seen, before, *_), (_, now, after, *_) = old[i], new[i]
                once, twice = ({"values": refused*n} if refused else {} for n in (1, 2))
                self.assertEqual(of(seen, "match"), {"new": typed-1, "there": 1, **once})
                self.assertEqual(of(now, "match"), {"new": 1, "there": typed-1, **twice})
                for part in ("start", "click"):
                    self.assertEqual(of(now, part), served(of(seen, part)), "the record of the match serves the " + part)
                self.assertEqual(of(now, "commit"), of(seen, "commit"))
                # C3DRESULT: every number of R19M but these. After U there is one comparison more, which ends at a
                # value. After REDO the start has one less, as SERVED tells.
                self.assertEqual((before["reconcile-io"].pop("compare"), after["reconcile-io"].pop("compare")), count)
                self.assertEqual(before["start-io"].pop("compare") - after["start-io"].pop("compare"), int(not refused))
                self.assertEqual(after, before)
                self.assertEqual({k: after["reconcile-io"].get(k) for k in ("ledger-read", "all-bodies", "decode", "decode-exact")},
                                 {"ledger-read": 11, "all-bodies": 3, "decode": 3, "decode-exact": refused or None})
        # Part 3 is the Esc. Its start and its check are shown together, and it matches nothing.
        self.assertTrue({"start-total-ms", "cancel-total-ms"} < set(new[2][3]))
        self.assertFalse({"start-reconcile-ms", "reconcile-io"} & set(new[2][3]))
        self.assertNotIn("decode-exact", new[2][2]["start-io"])


def load_tests(loader, tests, pattern):
    # MatchDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    everything = bool(os.environ.get("RUN_ALL"))
    cases = (MatchDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, FailedStartTests,
             UndoTests, SameCallsTests, GuideTests)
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
