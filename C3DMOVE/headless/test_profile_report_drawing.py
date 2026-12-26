"""R19M on complete drawings, R19L beside it: the same calls in the same order, but for four after the check of an Esc.

The commit, the click, the start and the check after Esc run on functions that R19M did not touch; see
test_profile_report.py. One case of each is repeated here on the profile cam. An Esc that AutoCAD breaks off
is in test_profile_report_escape.py.
"""
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_report
import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_every_drawing as mechanisms
import test_profile_first_drawing as first
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from lisp import Runtime
from onreport import OnReportCore, report_core
from test_profile_first_undo import NEW as OLD, kept, native
from test_profile_quick import exact
from test_profile_report import DRIVE, KEPT

NEW = SimpleNamespace(release=build_profile_report, core=staticmethod(report_core))


class ReportDrawing(OnReportCore, steady.Drawing):
    pass


class ReportDriving(clicking.Driving, ReportDrawing):
    pass


class ReportOpening(opening.Opening, ReportDrawing):
    new_fields = True


class Pairs:
    old, new = first.FirstDrawing, ReportDrawing


class Drives:
    old, new = first.FirstDriving, ReportDriving


class Openings:
    old, new = first.FirstOpening, ReportOpening


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19L."""
    new = ReportDrawing
    counts = opening.GapTests.counts


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = ReportDrawing


class CommitChangeTests(Pairs, first.CommitChangeTests):
    pass


class ClickChangeTests(Drives, first.ClickChangeTests):
    pass


class CancelChangeTests(Drives, first.CancelChangeTests):
    pass


class StartChangeTests(Openings, first.StartChangeTests):
    """R19M refuses each change of the first start with the words of R19L, after the same reading."""


class FailedStartTests(Openings, first.FailedStartTests):
    pass


class UndoTests(Pairs, first.UndoTests):
    """The steps of the guide, with U and REDO, give the values of R19L."""


class Calls:
    """The names of all functions that a command calls, in order. R19M may add MORE, once, after the check of an Esc."""
    MORE = ["vl-catch-all-apply", "c3d-r19m-report", "assoc", "not"]

    def traced(self, case, *args):
        """What the command answers and shows, the drawing after it, and its calls."""
        plain, calls = Runtime._apply, []

        def apply(vm, name, given):
            if isinstance(name, (str, list)):
                calls.append(str(name) if isinstance(name, str) else "lambda")
            return plain(vm, name, given)

        with patch.object(Runtime, "_apply", apply):
            answer = case.run_drag(*args)
        shown = case.field(case.g["*c3d-ux-last*"], "performance") or case.g["*c3d-if-profile*"]
        self.assertFalse([x for x in (*KEPT, DRIVE) if x in case.g], "a value that outlived the command")
        return answer[0], (answer, exact(shown), case.state()), calls

    def compare(self, old, new, statuses):
        self.assertEqual([x[0] for x in new], statuses)
        for i, ((status, before, calls), (_, after, now)) in enumerate(zip(old, new, strict=True)):
            with self.subTest(command=i+1, status=status):
                self.assertTrue(after == before, "the answer, the values shown or the drawing")
                if status == "NO_APPLY":
                    at = now.index("c3d-r19m-report") - 1
                    self.assertEqual(now[at:at+4], self.MORE)
                    self.assertGreater(at, len(now) - 1 - now[::-1].index("c3d-r19j-unwritten"))
                    del now[at:at+4]
                self.assertTrue(now == calls, "the calls")


@mechanisms.each("same")
class MechanismTests(Calls, mechanisms.MechanismCase):
    """Six commands on each other mechanism: commits, a click without a move, an Esc, and both after U."""
    SELECTED = ("slider", "push", "lever", "cam", "linked")

    def same(self, name):
        def play(case):
            case.open_drawing()
            out = [self.traced(case)]
            drawing = kept(case)    # Not before: examples 01 and 06 get their ledger in the first CMOVE.
            for values, end in ((case.back(), "CLICK"), ((), "CLICK"), (case.back(), "ESC")):
                out.append(self.traced(case, values, end))
            for end in ("ESC", "CLICK"):
                native(case, drawing)
                out.append(self.traced(case, None, end))
            return out

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.compare(old, new, ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "NO_APPLY", "DRAG_COMMITTED"])


class ProfileCamTests(Calls, Pairs, steady.DrawingPair):
    def play(self, case):
        case.cam_rows = 6
        case.open_drawing(light=True)
        drawing, out = kept(case), []
        for angles, end in (((.05, .1), "CLICK"), ((), "CLICK"), ((.05,), "ESC")):
            out.append(self.traced(case, angles, end))
        for end in ("ESC", "CLICK"):
            native(case, drawing)
            out.append(self.traced(case, (.05,), end))
        return out

    def test_the_calls(self):
        old, new = (self.one(kind, self.play) for kind in (self.old, self.new))
        self.compare(old, new, ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "NO_APPLY", "DRAG_COMMITTED"])


def load_tests(loader, tests, pattern):
    # ReportDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    everything = bool(os.environ.get("RUN_ALL"))
    cases = (ReportDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, FailedStartTests,
             UndoTests, ProfileCamTests)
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
