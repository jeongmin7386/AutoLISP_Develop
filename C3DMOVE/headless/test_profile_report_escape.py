"""Esc on complete drawings, R19L beside R19M: C3DRESULT keeps the start values when AutoCAD breaks off.

C3D reads the Esc by itself, between two frames or within one, and ends the drag. AutoCAD 2022 then raises its own
cancel at some later call. R19L lost the start values by that; test_profile_first_undo.py keeps that case. Here the
clock runs: every question for the time is answered one millisecond later than the one before.
"""
from collections import namedtuple
from itertools import count
import os
from types import SimpleNamespace
from unittest import TestSuite

import build_profile_report
import test_profile_every_drawing as mechanisms
import test_profile_first_drawing as first
import test_profile_first_undo as undo
import test_profile_steady_drawing as steady
from lisp import TRUE
from onreport import OnReportCore, report_core
from test_profile_first_undo import kept, native
from test_profile_quick import exact

OLD = undo.NEW
NEW = SimpleNamespace(release=build_profile_report, core=staticmethod(report_core))
BREAK = undo.Escape.BREAK
LOST = "c3d-r19k-report"        # A break here looks like the log of AutoCAD 2022, reference/R19L_measurements.csv.
START = ["drive-start-ms", "start-total-ms", "start-source-ms", "start-open-ms", "start-verify-ms", "start-io"]
MATCH = ["start-reconcile-ms", "reconcile-io"]
MEANS = [f"mean-{x}-ms" for x in ("plan", "input-check", "final-check", "display", "show")]
SIZE = ["blocks", "ledger-rows"]
CANCEL = ["cancel-total-ms", "cancel-check-ms", "cancel-io"]

# SHOWN is PERFORMANCE of C3DRESULT, REST all other fields but the release.
Answer = namedtuple("Answer", "status reason recovery rest shown calls broken")


def names(shown):
    return [name for name, _ in shown]


def key(row):
    return str(row[0] if isinstance(row, list) else row.car)


class Escapes(undo.Escape):
    def running(self, case):
        ask, now = case.g["getvar"], count(1000)
        case.g["getvar"] = lambda name: next(now) if name == "MILLISECS" else ask(name)

    def answer(self, case, *places, drag=None):
        result, calls, broken = self.escape(case, *places, drag=drag)
        if not result:
            return Answer(None, None, None, None, [], calls, broken)
        rows = case.field(result, "performance") or case.g["*c3d-if-profile*"]
        shown = [(key(x), exact(x[1:] if isinstance(x, list) else x.cdr)) for x in rows]
        self.assertEqual(len(set(names(shown))), len(shown), "a value is shown twice")
        rest = exact([x for x in result if key(x) not in ("performance", "product")])
        return Answer(*(case.field(result, x) for x in ("status", "reason", "recovery")), rest, shown, calls, broken)

    def within(self, case, question):
        """C3D reads the Esc while it calculates a frame: the QUESTION-th look at the input tells of it."""
        look, asked = case.g["c3d_jog_check_25"], count(1)
        case.g["c3d_jog_check_25"] = lambda *args: (
            ["CANCEL", "USER_CANCELLED"] if next(asked) >= question else look(*args))
        try:
            return case.drag(*case.steps, end="ESC")
        finally:
            case.g["c3d_jog_check_25"] = look

    def same_but_shown(self, old, new):
        self.assertEqual((new.rest, new.broken), (old.rest, old.broken))

    def pair(self, whole, old, new, lost):
        """Broken off, R19M gives the answer of R19L and shows what the unbroken Esc shows."""
        self.assertEqual((new.status, new.reason, new.recovery), ("NO_APPLY", BREAK, [TRUE]))
        self.same_but_shown(old, new)
        self.assertEqual(new.shown, whole.shown)
        self.assertEqual([x for x in names(new.shown) if x not in names(old.shown)], lost)


class EscapeTests(Escapes, mechanisms.MechanismCase):
    """R19M broken off at each call from the Esc to the end of the command, the check of the drawing as one call.

    RUN_ALL=1 tries every call, otherwise every 40th.
    """
    PARTS = 8

    def check(self, part, step, question=None):
        def play(case):
            self.running(case)
            mechanisms.opened(case)
            drawing = kept(case)

            def one(*places):
                native(case, drawing)
                answer = self.answer(case, *places, drag=question and (lambda: self.within(case, question)))
                self.closed(case, drawing)
                self.assertEqual(case.run_drag()[0], "DRAG_COMMITTED", "the next CMOVE")
                return answer
            one()       # The first match after the drawing was opened reads other things than the later ones.
            whole = one()
            return whole, [(at, one(at)) for at in range(part, whole.calls+1, step)]

        whole, found = self.run_one("slider", play, NEW)
        self.assertGreater(whole.calls, 250)
        self.assertEqual((whole.status, whole.recovery), ("NO_APPLY", [TRUE]))
        expected = START + MATCH + MEANS + ["drawing"] + SIZE + CANCEL
        self.assertEqual(names(whole.shown)[-len(expected):], expected)
        for at, answer in found:
            with self.subTest(call=at, inside=answer.broken):
                self.assertEqual(len(answer.broken), 1)
                self.assertIn(answer.status, ("NO_APPLY", "CANCELLED", "RECOVERY_BLOCKED", None))
                if answer.status == "NO_APPLY":
                    self.assertEqual(answer.recovery, [TRUE])
                    self.assertEqual(names(answer.shown), names(whole.shown))
                    self.assertEqual(answer.shown, whole.shown, "the values of the unbroken Esc")
                elif answer.status:
                    # Broken off before the check was made, or while its result was written.
                    self.assertIn(answer.shown, (whole.shown, whole.shown[:-len(CANCEL)]))
        self.assertIn("NO_APPLY", {answer.status for _, answer in found})

    def test_every_40th_call(self):
        self.check(1, 40)

    def test_every_40th_call_within_a_frame(self):
        """The fourth look at the input comes before the second frame is shown."""
        self.check(1, 40, 4)


@mechanisms.each("same")
class AnswerTests(Escapes, mechanisms.MechanismCase):
    """The place of the real log on each mechanism, after U and without it, R19L beside R19M."""
    SELECTED = ("slider", "push", "lever", "cam", "linked")

    def same(self, name):
        places = (), (LOST,), ("c3d-jm-event-call",), (LOST, "c3d-r19m-report"), (LOST, LOST)

        def play(case):
            self.running(case)
            mechanisms.opened(case)
            drawing, out = kept(case), []
            for undone in (True, False):
                # The first round only brings both releases into the state of the later ones.
                for place in ((), *places):
                    if undone:
                        native(case, drawing)
                    out.append(self.answer(case, *place))
                    self.closed(case, drawing)
            return out, case.run_drag()

        (old, then), (new, now) = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual((now[0], now), ("DRAG_COMMITTED", then))
        for i, match in ((1, MATCH), (len(places)+2, [])):
            (whole, *before), (same, broken, early, *twice) = old[i:i+len(places)], new[i:i+len(places)]
            with self.subTest(after_undo=bool(match)):
                self.assertEqual((same.rest, same.shown), (whole.rest, whole.shown), "the unbroken Esc")
                self.assertEqual(same.calls, whole.calls + 4, "four calls more, all of them after the check")
                start = START + match + MEANS + ["drawing"] + SIZE
                self.assertEqual(names(whole.shown)[-len(start+CANCEL):], start + CANCEL)
                self.pair(whole, before[0], broken, start)
                self.pair(whole, before[1], early, start + CANCEL[:1])
                for second in twice:        # A break in the report itself costs the start values, as in R19L.
                    self.assertEqual((second.rest, second.shown), (before[0].rest, before[0].shown))
                    self.assertEqual(len(second.broken), 2)


class OtherEndTests(Escapes, mechanisms.MechanismCase):
    """The drag ends in another way: what R19L showed stays, and only a lost start is added."""
    def both(self, places, spoil=None, still=False):
        def play(case):
            self.running(case)
            before = mechanisms.opened(case)
            case.run_drag((), "ESC")
            plain = dict(case.g)
            case.g.update(spoil or {})
            answer = self.answer(case, *places, drag=lambda: case.drag(*(() if still else case.steps)))
            case.g.update({name: plain[name] for name in spoil or {}})
            written = case.writes[:]
            return answer, written, case.state() == before, case.run_drag()[0]

        old, new = (self.run_one("slider", play, x) for x in (OLD, NEW))
        self.assertEqual(new[1:], old[1:])
        self.assertEqual(new[3], "DRAG_COMMITTED", "the next CMOVE")
        self.same_but_shown(old[0], new[0])
        return old[0], new[0], new[2]

    def test_a_break_right_after_the_click(self):
        """An Esc after the click. The drawing is not written, and the values of the start are there again."""
        done, _, _ = self.both(())
        old, new, unchanged = self.both((LOST,))
        self.assertEqual((new.status, new.reason, unchanged), ("NO_APPLY", BREAK, True))
        start = START + MEANS + ["drawing"] + SIZE
        self.assertEqual([x for x in names(new.shown) if x not in names(old.shown)], start)
        self.assertEqual(names(new.shown)[-len(CANCEL):], CANCEL)
        self.assertEqual(new.shown[:-len(CANCEL)], done.shown[:len(new.shown)-len(CANCEL)], "as in the commit")

    def test_a_break_in_the_commit(self):
        old, new, unchanged = self.both(("c3d-r19c-publish",))
        self.assertEqual((new.status, unchanged), ("NO_APPLY", True))
        self.assertEqual(new.shown, old.shown)
        self.assertIn("start-total-ms", names(new.shown))

    def test_a_commit_that_fails(self):
        old, new, unchanged = self.both((), spoil={"entmod": lambda data: None})
        self.assertEqual((new.status, unchanged), ("DRAG_ROLLED_BACK", True))
        self.assertEqual(new.shown, old.shown)
        self.assertIn("start-total-ms", names(new.shown))

    def test_a_drag_that_cannot_begin(self):
        old, new, unchanged = self.both((), spoil={"c3d_pv_begin_25": lambda *_: ["ERROR"]})
        self.assertEqual((new.status, unchanged), ("NO_APPLY", True))
        self.assertEqual(new.shown, old.shown)
        self.assertEqual(names(new.shown), CANCEL[1:])

    def test_a_commit_and_a_click_without_a_move(self):
        for still, status in ((False, "DRAG_COMMITTED"), (True, "NO_CHANGE")):
            with self.subTest(status):
                old, new, unchanged = self.both((), still=still)
                self.assertEqual((new.status, unchanged, new.calls), (status, still, old.calls))
                self.assertEqual(new.shown, old.shown)
                self.assertIn("start-total-ms", names(new.shown))


class ReportDrawing(OnReportCore, steady.Drawing):
    pass


class ProfileCamTests(Escapes, steady.DrawingPair):
    """The profile cam also shows its first contact, the counts of the preview and its size."""
    old, new = first.FirstDrawing, ReportDrawing
    EXTRA = ["profile-prime-ms", "preview-sampleat", "preview-track", "preview-reuse"]

    def play(self, case):
        case.cam_rows = 6
        case.open_drawing(light=True)
        self.running(case)
        out, drawing = [], kept(case)
        for undone in (True, False):
            for places in ((), (), (LOST,), (LOST, "c3d-r19m-report")):
                if undone:
                    native(case, drawing)
                out.append(self.answer(case, *places, drag=lambda: case.drag((.05, .1), "ESC")))
                self.closed(case, drawing)
        return out, case.run_drag((.05,))

    def test_the_place_of_the_real_log(self):
        (old, then), (new, now) = (self.one(kind, self.play) for kind in (self.old, self.new))
        self.assertEqual((now[0], now), ("DRAG_COMMITTED", then))
        for i, match in ((1, MATCH), (5, [])):
            (whole, before, _), (same, broken, twice) = old[i:i+3], new[i:i+3]
            with self.subTest(after_undo=bool(match)):
                self.assertEqual((same.rest, same.shown), (whole.rest, whole.shown), "the unbroken Esc")
                start = self.EXTRA + START + match + MEANS + ["drawing", "kind", "facets"] + SIZE
                self.assertEqual(names(whole.shown)[-len(start+CANCEL):], start + CANCEL)
                self.pair(whole, before, broken, start)
                self.assertEqual((twice.rest, twice.shown), (before.rest, before.shown))


for _part in range(1, EscapeTests.PARTS+1):
    setattr(EscapeTests, f"test_every_call_{_part}", lambda self, part=_part: self.check(part, self.PARTS))
    setattr(EscapeTests, f"test_every_call_within_a_frame_{_part}",
            lambda self, part=_part: self.check(part, self.PARTS, 4))


def load_tests(loader, tests, pattern):
    everything = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in (OtherEndTests, ProfileCamTests))
    suite.addTests(EscapeTests(name) for name in loader.getTestCaseNames(EscapeTests)
                   if ("40th" in name) != everything)
    suite.addTests(AnswerTests("test_" + name) for name in (mechanisms.TABLE if everything else AnswerTests.SELECTED))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
