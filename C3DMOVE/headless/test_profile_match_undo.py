"""CMOVE after U, UNDO or REDO on complete drawings, R19M beside R19N.

R19N reads and decodes as often as R19M, and compares every read with its types as R19M does. But the types of the
stored record are collected once and not eight or nine times, because every read is compared with one held record and
not with the read before it. So the interesting changes are those that show in some of the reads and not in others.
"""
from collections import Counter
from contextlib import contextmanager
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_match
import test_profile_every_drawing as mechanisms
import test_profile_first_undo as undo
import test_profile_report_escape as escape
import test_profile_steady_drawing as steady
from lisp import Runtime
from onmatch import match_core
from test_profile_first_undo import Watch, kept, native
from test_profile_quick import exact

OLD = escape.NEW
NEW = SimpleNamespace(release=build_profile_match, core=staticmethod(match_core))
PARTS = {"c3d-r19l-match": "match", "c3d-r19c-commit": "commit", "c3d-r19i-check": "click"}


class Releases:
    """The cases of R19L and R19M, now with R19M beside R19N."""
    def setUp(self):
        for module in (undo, escape):
            self.enterContext(patch.multiple(module, OLD=OLD, NEW=NEW))
        super().setUp()


@contextmanager
def compared():
    """Counts the comparisons of whole stored records by the part of CMOVE and by the way to their types.

    NEW: the types of one side were collected. THERE: they were known. VALUES: refused by a value, or approved without types.
    """
    plain, stack, open_, seen = Runtime._apply, [], [], Counter()

    def apply(vm, name, given):
        text = str(name) if isinstance(name, str) else "lambda"
        mine = text == "c3d-r19d-compare" and max(len(x or []) for x in given) > 200
        if mine:
            open_.append([next((PARTS[x] for x in reversed(stack) if x in PARTS), "start"), "values"])
        elif open_ and text == "c3d-r19c-row-types":
            open_[-1][1] = "new"
        elif open_ and text == "c3d-r19c-row-match" and open_[-1][1] == "values":
            open_[-1][1] = "there"
        stack.append(text)
        try:
            return plain(vm, name, given)
        finally:
            stack.pop()
            if mine:
                seen[tuple(open_.pop())] += 1

    with patch.object(Runtime, "_apply", apply):
        yield seen


def of(seen, part):
    return {way: n for (where, way), n in seen.items() if where == part}


def served(past):
    """The comparisons of the start or the click of R19N, from those of R19M after a match.

    The first read of the start and the one of the click are compared with all types. That record's types are
    known. After REDO, R19M compared the first read with two lists of the same content, the record of the last
    commit and the last one that the match had read. In R19N both are the held one.
    """
    past = dict(past)
    if past.pop("new", 0) + past.pop("there", 0) not in (1, 2):
        raise AssertionError("one read of the start and one of the click are compared with their types")
    return {"there": 1, **past}


def redone(case):
    """A drawing after U and REDO: marked, but with the very record that this session decoded last."""
    mechanisms.opened(case)
    first = kept(case)
    case.run_drag()
    second = kept(case)
    native(case, first)
    native(case, second, "REDO")
    case.steps = case.back()


@mechanisms.each("work")
class WorkTests(Releases, mechanisms.MechanismCase):
    """The same reads, decodings and typed comparisons. The types of the record are collected once."""
    SELECTED = ("slider", "push", "lever", "linked")

    def work(self, name):
        def play(case):
            mechanisms.opened(case)
            drawing, out = [kept(case)], []

            def one(*args):
                watch = Watch(case)
                with compared() as seen:
                    output = watch.run(*args)
                shown = case.performance(case.g["*c3d-ux-last*"])
                out.append(((output, case.state()), watch, seen, [x for x in shown if x.startswith(("start", "reconcile"))]))
                drawing.append(kept(case))
            one()                                   # No match with the drawing.
            native(case, drawing[0])
            one(case.steps[:1])                     # After U.
            native(case, drawing[0])
            native(case, drawing[1], "REDO")
            one(case.back())                        # After REDO, with a commit in between.
            native(case, drawing[1])
            native(case, drawing[3], "REDO")
            one(case.back())                        # After REDO, with the record that was decoded last.
            one()                                   # No match again.
            return out

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(command=i+1):
                self.assertEqual((b[0], b[3]), (a[0], a[3]), "the answer, the drawing and the names shown")
                self.assertEqual(b[0][0][0], "DRAG_COMMITTED")
                for part in ("start", "match", "drive"):
                    self.assertEqual(b[1].of(part), a[1].of(part), "the reads and decodings")
                (_, before, seen, _), (_, after, now, _) = a, b
                self.assertEqual((before.proved, after.proved), (0, 0), "no comparison of the match relies on a proof")
                if i in (0, 4):
                    self.assertEqual(now, seen, "without a match nothing differs")
                    self.assertFalse(of(now, "match"))
                    continue
                known = i == 3
                self.assertEqual(after.of("match"), {"ledger": 11, "solids": 3, "check": 2, **({} if known else {"decode": 1})})
                # Each read after the first is compared with all types, in both releases. A record that
                # was not decoded last is refused by its values: once in R19M, twice in R19N.
                self.assertEqual(of(now, "match"), {"new": 1, "there": 10} if known else {"new": 1, "there": 9, "values": 2})
                past = of(seen, "match")
                self.assertEqual((past["new"] + past["there"], past.get("values")), (11, None) if known else (10, 1))
                self.assertGreaterEqual(past["new"], 8)
                self.assertEqual(after.types, before.types)
                for part in ("start", "click"):
                    self.assertEqual(of(now, part), served(of(seen, part)), "the record of the match serves the " + part)
                self.assertEqual(of(now, "commit"), of(seen, "commit"))


class SameResultTests(Releases, undo.SameResultTests):
    pass


class ChangeTests(Releases, undo.ChangeTests):
    pass


class RedoChangeTests(ChangeTests):
    """The same changes after REDO: the first read of the match meets a record whose types this session knows."""
    SELECTED = (("ledger", 3, "ledger type"), ("ledger", 3, "another record"), ("ledger", 4, "ledger code type"),
                ("ledger", 9, "ledger value"), ("ledger", 16, "ledger type"), ("solids", 2, "solid text"))

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(undo, "undone", redone))


class Once(undo.Counted):
    """The change shows in the n-th reading alone."""
    def view(self, name, rows):
        now = dict(self.reads)
        rows = super().view(name, rows)
        if name == "record" and self.edit[0] and now != self.reads and self.reads["ledger"] == self.count:
            self.edit = None, None
        return rows


class OneReadingTests(Releases, mechanisms.MechanismCase):
    """A change that is gone again at the next reading.

    R19M compares that next reading with the changed one, R19N with the record held since the start of the match.
    Equality of all codes, values and types is the same either way, so both must decide alike.
    """
    SELECTED = ((3, "ledger type"), (3, "another record"), (5, "another record"), (6, "ledger code type"),
                (9, "ledger type"), (11, "ledger value"), (13, "ledger type"), (15, "another record"), (16, "ledger type"),
                (18, "ledger code type"))

    @staticmethod
    def table():
        return [(count, kind) for count in range(1, ChangeTests.READS["ledger"]+1) for kind in ChangeTests.LEDGER]

    def check(self, count, kind):
        for prepare in (undo.undone, redone):
            def play(case):
                prepare(case)
                before, watch = case.state(), Once(case, kind, "ledger", count)
                output = case.run_drag()
                return (output, watch.changed, watch.reads, case.state(), case.told(case.g["*c3d-sync*"], "blocked"),
                        case.state() == before, case.run_drag(case.back()), case.state())

            with self.subTest(prepare.__name__):
                old, new = (self.run_one("slider", play, x) for x in (OLD, NEW))
                self.assertEqual(new, old)
                self.assertTrue(new[1], "the change was never read")
                self.assertTrue(new[5] or new[0][0] == "DRAG_COMMITTED")


for _count, _kind in OneReadingTests.table():
    setattr(OneReadingTests, steady._case(f"ledger {_count}", _kind),
            lambda self, count=_count, kind=_kind: self.check(count, kind))


class OtherCommandTests(mechanisms.MechanismCase):
    """C3DMATE matches the session with the drawing itself, after U as well. It makes the calls of R19M and one more."""
    def test_no_record_is_held_outside_of_cmove(self):
        def play(case):
            mechanisms.opened(case)
            drawing, plain, calls = kept(case), Runtime._apply, []
            case.run_drag(case.steps[:1])
            native(case, drawing)
            case.host.vars["CMDNAMES"] = "C3DMATE"

            def apply(vm, name, given):
                calls.append(str(name) if isinstance(name, str) else "lambda")
                return plain(vm, name, given)

            with patch.object(Runtime, "_apply", apply):
                status, = case.told(case.call("c3d-g6b-reconcile"), "status")
            left = {str(x) for x, value in case.g.items() if str(x).startswith("*") and value is not None}
            return str(status), left, calls, case.state(), case.run_drag()

        old, new = (self.run_one("slider", play, x) for x in (OLD, NEW))
        self.assertEqual((new[0], new[-1][0]), ("RECONCILED", "DRAG_COMMITTED"))
        self.assertNotIn("*r19h-record*", new[1])
        self.assertEqual(new[1], old[1], "the values that stay after it")
        self.assertEqual(new[3:], old[3:])
        # The match asks once more whether CMOVE runs it.
        at = next(i for i, (a, b) in enumerate(zip(old[2], new[2])) if a != b)
        self.assertEqual(new[2][at:at+2], ["c3d-r19h-fast-p", "boundp"])
        self.assertTrue(new[2][:at] + new[2][at+2:] == old[2], "the calls")


class InterruptedTests(Releases, undo.InterruptedTests):
    pass


class SessionTests(Releases, undo.SessionTests):
    pass


class DamagedTests(Releases, undo.DamagedTests):
    def test_after_redo(self):
        """The damaged record is the one that this session decoded last, but for the damage."""
        def play(case):
            redone(case)
            whole, out = kept(case), []
            for label, rows in self.damages(whole[1]):
                native(case, (whole[0], rows))
                before = case.state()
                out.append((label, case.run_drag(), case.state() == before))
                native(case, whole)
                case.run_drag((), "ESC")
                native(case, whole)
            return out, case.run_drag(), case.state()

        old, new = (self.run_one("push", play, x) for x in (OLD, NEW))
        self.assertEqual(new, old)
        for label, output, unchanged in new[0]:
            with self.subTest(label):
                self.assertEqual((output[0], *output[3:5], unchanged), ("HOLD", [], [], True))
        self.assertEqual(new[1][0], "DRAG_COMMITTED")


class EscapeTests(Releases, escape.EscapeTests):
    """Broken off at any call after the Esc, R19N shows what R19M shows."""


@mechanisms.each("same")
class EscapeAnswerTests(Releases, escape.Escapes, mechanisms.MechanismCase):
    """Esc with and without a break by AutoCAD, after U and without it."""
    SELECTED = ("push", "linked")

    def same(self, name):
        def play(case):
            self.running(case)
            mechanisms.opened(case)
            drawing, out = kept(case), []
            for undone in (True, False):
                for places in ((), (), (escape.LOST,), ("c3d-jm-event-call",), (escape.LOST, "c3d-r19m-report")):
                    if undone:
                        native(case, drawing)
                    out.append(self.answer(case, *places))
                    self.closed(case, drawing)
            return out, case.run_drag()

        (old, then), (new, now) = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual((now[0], now), ("DRAG_COMMITTED", then))
        self.assertEqual({x.status for x in new}, {"NO_APPLY"})
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(after_undo=i < 5, break_=b.broken):
                self.assertEqual((b.rest, b.calls, b.broken, escape.names(b.shown)),
                                 (a.rest, a.calls, a.broken, escape.names(a.shown)))
                if i >= 5:                  # After U the clock is asked once more on each side of one comparison.
                    self.assertEqual(b.shown, a.shown)


def load_tests(loader, tests, pattern):
    every = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite([ChangeTests("test_the_numbers_of_readings"), RedoChangeTests("test_the_numbers_of_readings")])
    for case in (DamagedTests, SessionTests, OtherCommandTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTests(InterruptedTests(f"test_{source}_{count}") for source, count in
                   (InterruptedTests.table() if every else InterruptedTests.SELECTED))
    suite.addTests(EscapeTests(name) for name in loader.getTestCaseNames(EscapeTests) if ("40th" in name) != every)
    for case in (WorkTests, SameResultTests, EscapeAnswerTests):
        suite.addTests(case("test_" + name) for name in (mechanisms.TABLE if every else case.SELECTED))
    for case in (ChangeTests, RedoChangeTests):
        suite.addTests(case(steady._case(f"{source} {count}", kind))
                       for source, count, kind in (case.table() if every else case.SELECTED))
    suite.addTests(OneReadingTests(steady._case(f"ledger {count}", kind))
                   for count, kind in (OneReadingTests.table() if every else OneReadingTests.SELECTED))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
