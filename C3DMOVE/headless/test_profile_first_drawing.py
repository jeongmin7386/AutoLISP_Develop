"""The first CMOVE after a preparation command on complete drawings, R19K beside R19L.

R19L decodes the stored record once and no longer encodes the value again. Every
read, every outside call, every refusal and every reason stays as in R19K, also
where only a type differs. The commit, the click and Esc run on functions that
R19L did not touch; see test_profile_first. One case of each is repeated here on
the profile cam, and the first start is repeated on the other mechanisms.
"""
import os
from unittest import TestSuite

import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_every_drawing as mechanisms
import test_profile_every_profile as every
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from onfirst import OnFirstCore
from test_profile_first_undo import NEW, OLD, Watch, kept, native


class FirstDrawing(OnFirstCore, steady.Drawing):
    pass


class FirstDriving(clicking.Driving, FirstDrawing):
    pass


class EveryOpening(opening.Opening, every.EveryDrawing):
    new_fields = True


class FirstOpening(opening.Opening, FirstDrawing):
    new_fields = True


class Pairs:
    old, new = every.EveryDrawing, FirstDrawing


class Drives:
    old, new = every.EveryDriving, FirstDriving


class Openings:
    old, new = EveryOpening, FirstOpening


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19K."""
    new = FirstDrawing
    counts = opening.GapTests.counts


class InsideGuardTests(Pairs, steady.InsideGuardTests):
    pass


class FailedWriteTests(steady.FailedWriteTests):
    new = FirstDrawing


class CommitChangeTests(Pairs, opening.CommitChangeTests):
    """The record that the first start decodes gives the commit the same refusals."""


class ClickChangeTests(Drives, clicking.ClickChangeTests):
    SELECTED = every.ClickChangeTests.SELECTED
    SELECTED_ORBIT = every.ClickChangeTests.SELECTED_ORBIT


class CancelChangeTests(Drives, canceling.CancelChangeTests):
    SELECTED = every.CancelChangeTests.SELECTED
    SELECTED_ORBIT = every.CancelChangeTests.SELECTED_ORBIT


class StartChangeTests(Openings, opening.StartChangeTests):
    """R19L refuses each change of the first start with the words of R19K, after the same reading.

    R19K itself lets some changes of types alone pass until the commit; the user
    approved that for R19H. R19L does not add to them, so nothing may differ here.
    """
    def check(self, step, name):
        for warm in ((False, True) if step == "command 1" else (False,)):
            with self.subTest(second_drag=warm):
                old, new = (self.one(kind, self.play(step, name, warm)) for kind in (self.old, self.new))
                self.assertEqual(new, old)
                (status, _, _, writes, actions, *_), unchanged = new
                self.assertNotEqual(status, "DRAG_COMMITTED")
                self.assertEqual((writes, actions, unchanged), ([], [], True))


class FailedStartTests(Openings, opening.FailedStartTests):
    pass


class WorkTests(Openings, opening.WorkTests):
    WATCH = (*opening.WorkTests.WATCH, "c3d-r19d-typed-p")

    def test_every_read_stays_and_the_record_is_coded_once_at_most(self):
        """Here: decoded once and not encoded."""
        def play(case):
            case.follower_rows = 34
            case.open_drawing()
            first = self.watch(case)
            profile = self.report(case)
            calls = case.calls()
            escaped = self.watch(case, (.1,), "ESC")
            return (first, escaped, self.watch(case, (.1,))), profile, calls, case.state()

        (old, before, *more), (new, after, *rest) = (self.one(k, play) for k in (self.old, self.new))
        self.assertEqual(rest, more, "the work of the commit and the drawing")
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(drag=i+1):
                self.assertEqual((b[0], b[3]), (a[0], a[3]), "the same outside calls in the same order")
                coded = {k: a[1].pop(k, None) for k in ("c3d-g6n-encode-node", "c3d-r19d-decode")}
                self.assertEqual(coded, dict.fromkeys(coded, None if i else 1))
                self.assertEqual({k: b[1].pop(k, None) for k in coded}, {**coded, "c3d-g6n-encode-node": None})
                # The decoder takes every type of a new record. R19K took them once more on the same
                # list, against its own encoding. A known record is compared with its types once.
                compared = [x[1].pop("types", 0) for x in (a, b)]
                self.assertEqual((a[1].get("c3d-r19d-typed-p"), compared), (None, [1, 1]) if i else (1, [1, 0]))
                self.assertEqual(b[1], a[1], "every read and guard, and the types that the decoder takes")
                self.assertEqual(b[2], a[2], "the switches at the first event and in the commit")
        # C3DRESULT: the same names. DECODE-EXACT tells that no encoding was needed.
        (parts, total, verify, work), (_, _, _, known) = after, before
        self.assertEqual(total, sum(parts))
        self.assertTrue(all(isinstance(x, float) for x in (*parts, total, verify)))
        self.assertEqual(work, {**known, "compare": known["compare"]-1, "decode-exact": 1})
        self.assertEqual({k: work.get(k) for k in ("ledger-read", "all-bodies", "guard", "decode")},
                         {"ledger-read": 11, "all-bodies": 5, "guard": 4, "decode": 2})

    def test_a_refused_start_leaves_no_switch_behind(self):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            case.edit, case.after = StartChangeTests.edits()["ledger value"], "blocktypes 1"
            refused = case.run_drag()
            case.edit = None
            left = [x for x in (*self.FLAGS, "*r19h-record*", "*r19h-io*", "*r19h-ms*", "*r19l-strict*",
                                "*r19l-reconcile*") if case.g.get(x)]
            return refused[0], left, case.run_drag()[0]
        self.assertEqual(self.one(self.new, play), ("HOLD", [], "DRAG_COMMITTED"))


class FieldTests(Drives, steady.DrawingPair):
    """C3DRESULT keeps all names and their order unless CMOVE had to match the drawing first."""
    names = every.FieldTests.names
    ADDED = every.FieldTests.ADDED

    def test_names_and_order(self):
        old, new = self.names(self.old), self.names(self.new)
        self.assertEqual(new, old)
        self.assertEqual([x[0] for x in new[0]], ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])


@mechanisms.each("same")
class MechanismTests(mechanisms.MechanismCase):
    """Four commands in a row on each other mechanism: the same answers, frames, writes and drawing.

    Only the first one finds a record that this session has not decoded. Where no
    command has prepared the drawing, that CMOVE writes the ledger itself and
    encodes it for that.
    """
    UNPREPARED = ("slider", "cover", *mechanisms.OFF)
    SELECTED = ("slider", "push", "lever", "cam", "linked")

    def same(self, name):
        def play(case):
            case.open_drawing()
            stored = case.record_rows() is not None
            out, work = [case.state()], []
            for values, end in ((None, "CLICK"), (case.back(), "CLICK"), ((), "CLICK"), (case.back(), "ESC")):
                watch = Watch(case)
                out += [watch.run(values, end), case.state()]
                work.append(watch.of("start"))
            return out, work, stored

        (old, before, stored), (new, after, _) = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual([x[0] for x in new[1::2]], ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            self.assertEqual(b, a, f"step {i}")
        self.assertEqual(stored, name not in self.UNPREPARED)
        encoded = [work[0].pop("encode", 0) for work in (before, after)]
        self.assertEqual(encoded, [1, 0] if stored else [2, 1])
        self.assertEqual(after, before)
        self.assertEqual(after[0]["decode"], 1)
        for work in after[0 if stored else 1:]:
            # One reading less where C3DCOLLISION is Off.
            self.assertEqual((work["ledger"], work["solids"], work.get("encode")),
                             (10, 4, None) if name in mechanisms.OFF else (11, 5, None))


class UndoTests(Pairs, steady.DrawingPair):
    """Steps 1 to 4 of the guide on the profile cam, then an Esc right after U as it was recorded in AutoCAD 2022.

    The other mechanisms are in test_profile_first_undo.
    """
    def play(self, case):
        case.follower_rows = 34         # From 32 rows on a solid counts as one COMPARE, as in AutoCAD.
        case.open_drawing(light=True)
        out, drawing = [], [kept(case)]

        def drag(angles, end="CLICK"):
            result = case.run_drag(angles, end)
            shown = {str(x[0]): {str(work[0]): case.field(work[1:], "calls") for work in x[1:] if isinstance(work, list)}
                     for x in case.g["*c3d-if-profile*"] if isinstance(x, list) and str(x[0]).endswith("-io")}
            out.append((result, case.state(), shown))
            drawing.append(kept(case))

        drag((.05, .1))
        native(case, drawing[0])
        drag((.05, .1))
        drag((.15,))
        native(case, drawing[2])
        native(case, drawing[3], "REDO")
        drag((.2,))
        native(case, drawing[3])
        drag((.2,), "ESC")
        return out

    def test_the_steps_of_the_guide(self):
        old, new = (self.one(kind, self.play) for kind in (self.old, self.new))
        self.assertEqual([x[0][0] for x in new], ["DRAG_COMMITTED"]*4 + ["NO_APPLY"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            self.assertEqual(b[:2], a[:2], f"step {i+1}")
        self.assertEqual(new[4][1], new[2][1], "U gives the record of the third step back; Esc writes nothing")
        shown = [[x[2].get(part) for part in ("start-io", "reconcile-io", "cancel-io")] for x in new]
        self.assertEqual([[work and work.get("decode-exact") for work in x[:2]] for x in shown],
                         # REDO right after U gives the record back that the last commit wrote and decoded.
                         [[1, None], [None, 1], [None, None], [None, None], [None, 1]])
        self.assertEqual([x[1] and (x[1]["ledger-read"], x[1]["all-bodies"]) for x in shown],
                         [None, (11, 3), None, (11, 3), (11, 3)])
        # The counts of the first Esc in AutoCAD 2022, reference/R19L_measurements.csv.
        self.assertEqual([x[2] for x in shown], [None]*4 + [
            {"guard": 1, "all-bodies": 1, "block-types": 1, "compare": 3, "ledger-read": 1}])


def load_tests(loader, tests, pattern):
    # FirstDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    everything = bool(os.environ.get("RUN_ALL"))
    cases = (FirstDrawing, SameResultTests, GapTests, InsideGuardTests, FailedWriteTests, FailedStartTests,
             WorkTests, FieldTests, UndoTests)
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
