"""CMOVE after U, UNDO or REDO on complete drawings, R19N beside R19O.

R19O reads, decodes and compares as often as R19N. The match checks its first read with all types; the ten reads
behind it must repeat every code and value. So both releases answer every change alike but one kind, a change of
types only that shows up behind the first read. While it stays, the first read of the start refuses it, as it has
always refused a change right after the match. That is before CMOVE asks for a part. If it is gone again by then,
nothing refuses it.
"""
from collections import Counter
from contextlib import contextmanager
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_typed
import test_profile_every_drawing as mechanisms
import test_profile_first_undo as undo
import test_profile_match_undo as matched
import test_profile_report_escape as escape
import test_profile_steady_drawing as steady
from lisp import Runtime
from ontyped import typed_core
from test_profile_first_undo import Watch, kept, native

OLD = matched.NEW
NEW = SimpleNamespace(release=build_profile_typed, core=staticmethod(typed_core))
TYPES = mechanisms.OutsideChangeTests.TYPES
# The readings of the ledger by the match, on the slider. Four come before it, and the start reads next.
FIRST, LATER, START = 5, range(6, 16), 16


class Releases:
    """The cases of R19L, R19M and R19N, now with R19N beside R19O."""
    def setUp(self):
        self.enterContext(patch.multiple(matched, OLD=OLD, NEW=NEW))
        super().setUp()


@contextmanager
def compared():
    """Counts the comparisons of whole stored records and keeps the other calls in their order.

    The key is the part of CMOVE, the way and the answer. NEW: the types of one side were collected. THERE: they were
    known. VALUES: only codes and values, because these differ or because the types are proved. RELIED counts the
    comparisons that were content with that proof, by whether they were about a stored record.
    """
    plain, parts, open_, seen, calls, inside = Runtime._apply, ["start"], [], Counter(), [], [0]
    # What these call may differ: the comparison of rows, the new function, the question for its switch, and the
    # clock, which keeps one more row.
    closed = "c3d-r19c-rows-p", "c3d-r19o-typed", "c3d-r19e-commit-p", "c3d-bi-time"

    def apply(vm, name, given):
        text = str(name) if isinstance(name, str) else "lambda"
        mine = text == "c3d-r19d-compare" and max(len(x or []) for x in given) > 200
        part, enters, hides = parts[-1], text in matched.PARTS, text in closed
        if mine:
            open_.append("values")
        elif open_ and text == "c3d-r19c-row-types":
            open_[-1] = "new"
        elif open_ and text == "c3d-r19c-row-match" and open_[-1] == "values":
            open_[-1] = "there"
        if not inside[0]:
            calls.append(text)
        inside[0] += hides
        if enters:
            parts.append(matched.PARTS[text])
        try:
            answer = plain(vm, name, given)
        finally:
            inside[0] -= hides
            if enters:
                parts.pop()
            way = open_.pop() if mine else None
        if mine:
            seen[part, way, bool(answer)] += 1
        elif text == "c3d-r19g-proved-p" and answer:
            seen[part, "relied", max(len(x or []) for x in given) > 200] += 1
        return answer

    with patch.object(Runtime, "_apply", apply):
        yield seen, calls


@contextmanager
def picked():
    """Collects the questions for a part."""
    plain, out = Runtime._apply, []

    def apply(vm, name, given):
        if name == "entsel":
            out.append(name)
        return plain(vm, name, given)

    with patch.object(Runtime, "_apply", apply):
        yield out


def of(seen, part):
    return {(way, answer): n for (where, way, answer), n in seen.items() if where == part}


@mechanisms.each("work")
class WorkTests(Releases, mechanisms.MechanismCase):
    """The same calls in the same order but inside the comparison of rows, and there the types of one read."""
    SELECTED = ("slider", "push", "lever", "linked")

    def work(self, name):
        def play(case):
            mechanisms.opened(case)
            drawing, out = [kept(case)], []

            def one(*args):
                watch = Watch(case)
                with compared() as (seen, calls):
                    output = watch.run(*args)
                out.append(((output, case.state()), watch, seen, calls, self.shown(case)))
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
                self.assertEqual(b[0], a[0], "the answer and the drawing")
                self.assertEqual(b[0][0][0], "DRAG_COMMITTED")
                self.assertEqual(a[4].pop("record-types", None), None)
                self.assertEqual(b[4].pop("record-types", None), None if i in (0, 4) else 1, "the proof is counted")
                self.assertEqual(b[4], a[4], "the other work that C3DRESULT counts")
                if i in (0, 4):
                    self.assertTrue(b[2:4] == a[2:4], "without a match nothing differs")
                    self.assertNotIn("c3d-r19o-typed", b[3])
                    self.assertFalse(of(b[2], "match"))
                    continue
                # Every other call stays, in its place. R19N took the first read over in the function itself.
                at = b[3].index("c3d-r19o-typed")
                b[3][at:at+1] = ["c3d-r19h-fast-p", "boundp"]
                self.assertTrue(b[3] == a[3], "the calls outside of the comparison of rows")
                self.assertEqual(b[1].of("match")["ledger"], 11)
                known = i == 3
                refused = {} if known else {("values", False): 2}
                self.assertEqual(of(a[2], "match"),
                                 {("new", True): 1, ("there", True): 10 if known else 9, **refused})
                # The first read is compared with the types of the record that was decoded last, or it is decoded.
                self.assertEqual(of(b[2], "match"), {**({("new", True): 1} if known else refused),
                                                     ("values", True): 10, ("relied", True): 10})
                self.assertEqual(b[1].types, 1 if known else 0)
                # The start and the click take the types of their own first read, as before.
                before, after = (of(x[2], "start") for x in (a, b))
                self.assertEqual((before.pop(("there", True)), after.pop(("there" if known else "new", True))), (1, 1))
                self.assertEqual(after, before)
                self.assertEqual({k: n for k, n in after.items() if k[0] in ("new", "there")}, {})
                self.assertEqual(of(b[2], "click"), {("there", True): 1})
                for part in ("click", "commit"):
                    self.assertEqual(of(b[2], part), of(a[2], part), part)

    @staticmethod
    def shown(case):
        """The counts of RECONCILE-IO and START-IO, and the names of all values of the start."""
        rows = case.performance(case.g["*c3d-ux-last*"])
        out = {name: None for name in rows if name.startswith(("start", "reconcile")) and not name.endswith("-io")}
        for name in ("start-io", "reconcile-io"):
            for row in rows.get(name) or []:
                if isinstance(row, list):
                    key = str(row[0]) if str(row[0]) == "record-types" else (name, str(row[0]))
                    out[key] = case.field(row[1:], "calls")
        return out


class SameResultTests(Releases, matched.SameResultTests):
    pass


class ChangeTests(Releases, matched.ChangeTests):
    """All changes from one reading on. What R19N refuses R19O refuses in the same command, before the first frame."""
    SELECTED = (*undo.ChangeTests.SELECTED, ("ledger", 5, "ledger type"), ("ledger", 6, "ledger type"),
                ("ledger", 11, "ledger code type"), ("ledger", 16, "ledger type"), ("solids", 2, "ledger type"))

    @classmethod
    def later(cls, source, count, kind):
        """Only types of the ledger change, behind the first read of the match. It reads all solids behind it, too."""
        return kind in TYPES and count in (LATER if source == "ledger" else range(1, cls.MATCH["solids"]+1))

    def check(self, source, count, kind, name="slider"):
        if not self.later(source, count, kind):
            return super().check(source, count, kind, name)

        def play(source, n):
            def run(case):
                undo.undone(case)
                before, watch = case.state(), undo.Counted(case, kind, source, n)
                with picked() as parts:
                    output, reads, asked = case.run_drag(), dict(watch.reads), len(parts)
                    watch.edit = None, None
                    self.assertTrue(watch.changed, "the change was never read")
                    unchanged, blocked = case.state() == before, case.told(case.g["*c3d-sync*"], "blocked")
                    again = case.run_drag(case.back())
                return output, reads, unchanged, blocked, again, (asked, len(parts)), case.state()
            return run

        was = self.run_one(name, play(source, count), OLD)
        self.assertEqual((was[0][0], was[1][source], was[3]), ("HOLD", count, (undo.BLOCKED,)), "R19N stops there")
        self.assertIn(was[1]["ledger"], LATER)
        right_after, new = self.run_one(name, play("ledger", START), OLD), self.run_one(name, play(source, count), NEW)
        self.assertEqual(new, right_after, "as if the change came right after the match")
        output, reads, unchanged, blocked, again, asked, _ = new
        self.assertEqual((output[0], *output[3:5], reads["ledger"], unchanged), ("HOLD", [], [], START, True))
        self.assertFalse(output[6], "no frame was shown")
        self.assertEqual(asked, (0, 1), "a part is asked for by the next command only")
        self.assertEqual((blocked, again[0]), ((None,), "DRAG_COMMITTED"), "the session matches the drawing")


class RedoChangeTests(ChangeTests):
    """The same changes after REDO: the first read of the match meets a record whose types this session knows."""
    SELECTED = (*matched.RedoChangeTests.SELECTED, ("ledger", 5, "ledger type"), ("ledger", 6, "ledger code type"),
                ("ledger", 15, "ledger type"), ("solids", 3, "ledger code type"))

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(undo, "undone", matched.redone))


class OneReadingTests(Releases, matched.OneReadingTests):
    """A change that is gone again at the next reading."""
    SELECTED = (*matched.OneReadingTests.SELECTED, (5, "ledger type"), (15, "ledger code type"))

    def check(self, count, kind):
        if kind not in TYPES or count not in LATER:
            return super().check(count, kind)
        for prepare in (undo.undone, matched.redone):
            def play(kind):
                def run(case):
                    prepare(case)
                    watch = matched.Once(case, kind, "ledger", count)
                    output, reads = case.run_drag(), dict(watch.reads)
                    return watch.changed, (output, reads, case.state(), case.run_drag(case.back()), case.state())
                return run

            with self.subTest(prepare.__name__):
                was, whole = self.run_one("slider", play(kind), OLD), self.run_one("slider", play(None), OLD)
                self.assertEqual((was[0], was[1][0][0], was[1][1]["ledger"]), (True, "HOLD", count), "R19N refuses it")
                new = self.run_one("slider", play(kind), NEW)
                self.assertEqual((new[0], whole[0], new[1][0][0]), (True, False, "DRAG_COMMITTED"))
                self.assertEqual(new[1], whole[1], "as if it had never been there")


class HeadTests(Releases, mechanisms.MechanismCase):
    """The rows of AutoCAD in front of the stored data. Nobody decodes them, so their types were never checked alone.

    R19N refused another type there only between two reads that it compared with each other. A record that had it
    from the first read on was accepted, and still is. AutoCAD fixes these types, and the next commit writes the
    record anew.
    """
    def test_the_type_of_the_cloning_flag(self):
        def play(count):
            def run(case):
                undo.undone(case)
                watch = undo.Counted(case, "ledger type", "ledger", count)
                whole = case.record_rows()
                at, = (i for i, row in enumerate(whole[:9]) if not isinstance(row, list) and row.car == 280)
                watch.edit = "record", lambda rows: [*rows[:at], undo.cons(280, float(rows[at].cdr)), *rows[at+1:]]
                output = case.run_drag()
                watch.edit = None, None
                self.assertTrue(watch.changed)
                return output, case.state()
            return run

        old, new = ([self.run_one("slider", play(n), x) for n in (FIRST, 15, START)] for x in (OLD, NEW))
        self.assertEqual([x[0][0] for x in old], ["DRAG_COMMITTED", "HOLD", "DRAG_COMMITTED"])
        self.assertEqual((new[0], new[2]), (old[0], old[2]))
        self.assertEqual(new[1], old[2], "as if the change came right after the match")


class OtherCommandTests(mechanisms.MechanismCase):
    """C3DMATE matches the session with the drawing itself, after U as well. There every read keeps its types."""
    def test_nothing_is_proved_outside_of_cmove(self):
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
        self.assertFalse({"*r19h-record*", "*r19g-proved*", "*r19e-still*"} & new[1])
        self.assertEqual((new[1], new[3:]), (old[1], old[3:]))
        at = new[2].index("c3d-r19o-typed")
        self.assertTrue(new[2][:at] + new[2][at+1:] == old[2], "the calls but the one of the new function")


class InterruptedTests(Releases, matched.InterruptedTests):
    pass


class SessionTests(Releases, matched.SessionTests):
    """U over C3DMATE: the match gives back the mates of the stored record.

    A change of types only that shows up meanwhile is met right behind the match. By then the session has the mates
    of the record, whose types the first read had shown to be right.
    """
    def check(self, *changes):
        later = [x for x in changes if x[0] == "ledger" and x[1] in LATER and x[2] in TYPES]
        super().check(*(x for x in changes if x not in later))
        for _, count, kind in later:
            with self.subTest(kind, count=count):
                self.types(count, kind)

    def types(self, count, kind):
        def play(n):
            def run(case):
                mechanisms.opened(case)
                first, mates = kept(case), lambda: len(case.field(case.call("c3d-db"), "mates"))
                self.mate(case)
                native(case, first)
                out, before, watch = [mates()], kept(case), undo.Counted(case, kind, "ledger", n)
                output, reads = case.run_drag(), dict(watch.reads)
                watch.edit = None, None
                self.assertTrue(watch.changed, "the change was never read")
                return [*out, mates(), output, reads, kept(case) == before, case.run_drag((), "ESC"), case.state()]
            return run

        prepare = lambda case: self.prepare(case)
        old, new = (self.run_one("fourbar", play(n), x, prepare=prepare) for n, x in ((START, OLD), (count, NEW)))
        self.assertEqual(new, old, "as if the change came right after the match")
        (four, three, output, reads, unchanged, again, _) = new
        self.assertEqual((four, three, reads["ledger"], unchanged), (4, 3, START, True))
        self.assertEqual((output[0], *output[3:5], again[0]), ("HOLD", [], [], "NO_APPLY"))
        self.assertFalse(output[6], "no frame was shown")


for _count in LATER:
    setattr(SessionTests, f"test_types_only_from_reading_{_count}",
            lambda self, count=_count: self.check(*(("ledger", count, kind) for kind in TYPES)))


class DamagedTests(Releases, matched.DamagedTests):
    pass


class EscapeTests(Releases, matched.EscapeTests):
    pass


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
                self.assertEqual((b.rest, b.calls, b.broken), (a.rest, a.calls, a.broken))
                shown, proofs = self.without_proof(b.shown)
                self.assertEqual((shown, self.without_proof(a.shown)), (a.shown, (a.shown, 0)), "every value shown")
                self.assertEqual(proofs, int("reconcile-io" in escape.names(b.shown)))

    @staticmethod
    def without_proof(shown):
        """The values of C3DRESULT but the count of the proof in RECONCILE-IO, and how often that is there."""
        proof = lambda row: isinstance(row, list) and row[0][1] == "record-types"
        out = [(name, [x for x in value if not proof(x)] if name == "reconcile-io" else value) for name, value in shown]
        return out, sum(map(proof, dict(shown).get("reconcile-io", [])))


def load_tests(loader, tests, pattern):
    every = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite([ChangeTests("test_the_numbers_of_readings"), RedoChangeTests("test_the_numbers_of_readings")])
    for case in (DamagedTests, OtherCommandTests, HeadTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTests(SessionTests(name) for name in loader.getTestCaseNames(SessionTests)
                   if every or "types_only" not in name)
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
