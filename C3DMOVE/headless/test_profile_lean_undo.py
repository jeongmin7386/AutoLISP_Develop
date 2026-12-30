"""CMOVE after U, UNDO, REDO or Esc on complete drawings, R19O beside R19P.

R19P changes the commit only. But the next CMOVE starts from what the commit leaves in memory, and there R19P keeps
the value and the types that it knows from encoding the record, where R19O decoded the record that it had stored. So
the start, the match with the drawing after U or REDO and the check after Esc must do and refuse the very same. Only
one comparison within the memory of Lisp ends sooner: the solids of the kept value are the objects that the commit has
encoded, so the start compares them with themselves.
"""
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_lean
import test_profile_every_drawing as mechanisms
import test_profile_match_undo as matched
import test_profile_steady_drawing as steady
from lisp import Runtime
from onlean import lean_core
from test_profile_first_undo import Counted, kept, native
from test_profile_quick import exact
from test_profile_typed_undo import NEW as OLD

NEW = SimpleNamespace(release=build_profile_lean, core=staticmethod(lean_core))
TYPES = mechanisms.OutsideChangeTests.TYPES
# What the click and the commit of the slider read less often: four full reads, and twice the ledger alone.
LESS = {"ledger": 6, "solids": 4}


class Releases:
    """The cases of R19L and R19N, now with R19O beside R19P.

    A commit asks for the blocks as part of each full read, now less often. That question is left out of the trail.
    """
    def setUp(self):
        self.enterContext(patch.multiple(matched, OLD=OLD, NEW=NEW))
        super().setUp()

    def run_one(self, name, play, generation=mechanisms.NEW, **settings):
        def quiet(case):
            trail = case.trail
            case.trail = lambda: [x for x in trail() if not x.startswith("blocktypes")]
            return play(case)
        return super().run_one(name, quiet, generation, **settings)


@mechanisms.each("start")
class StartTests(Releases, mechanisms.MechanismCase):
    """Each way into a CMOVE behind a commit: the same calls of AutoCAD and the DLLs in the same order."""
    SELECTED = ("slider", "push", "lever", "linked")

    def start(self, name):
        def play(case):
            mechanisms.opened(case)
            drawing, out, plain = [kept(case)], [], Runtime._apply

            def one(values=None, end="ESC"):
                calls = []

                def apply(vm, called, given):
                    # TYPE belongs to Lisp. The comparison of an object with itself does without some of it.
                    if (isinstance(called, str) and called not in vm.functions and callable(vm.globals.get(called))
                            and called != "type"):
                        calls.append(str(called))
                    return plain(vm, called, given)
                with patch.object(Runtime, "_apply", apply):
                    answer = case.run_drag(values, end)
                shown = case.performance(case.g["*c3d-ux-last*"]) or case.g["*c3d-if-profile*"]
                if end == "ESC":
                    out.append((answer, calls, exact(shown), case.state()))
                drawing.append(kept(case))

            one()                                   # The drawing as it was opened.
            one(None, "CLICK")
            one(case.back())                        # Directly after a commit.
            one(case.back())                        # Directly after an Esc.
            one(case.back(), "CLICK")
            one()                                   # After two commits in a row.
            native(case, drawing[0])
            one()                                   # After U.
            native(case, drawing[2], "REDO")
            one(case.back())                        # After REDO, with a record that was not the last one here.
            native(case, drawing[0])
            native(case, drawing[5], "REDO")
            one()                                   # After U and REDO, with the last record of this session.
            return out

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual([x[0][0] for x in new], ["NO_APPLY"]*7)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(escape=i+1):
                self.assertTrue(b[1] == a[1], "the calls outside of the core")
                self.assertEqual((b[0], b[2:]), (a[0], a[2:]), "the answer, the values shown and the drawing")


class ChangeTests(Releases, matched.ChangeTests):
    """All changes from one reading on, during the match after U and during the start."""


class RedoChangeTests(Releases, matched.RedoChangeTests):
    """The same after REDO, on the record that the commit of this session has written."""


class OneReadingTests(Releases, matched.OneReadingTests):
    """A change that is gone again at the next reading."""
    def check(self, count, kind):
        for prepare in (matched.undo.undone, matched.redone):
            def play(case):
                prepare(case)
                before, watch = case.state(), matched.Once(case, kind, "ledger", count)
                output = case.run_drag()
                first = (output, watch.changed, case.state(), case.told(case.g["*c3d-sync*"], "blocked"),
                         case.state() == before)
                return first, (case.run_drag(case.back()), case.state()), watch.reads

            with self.subTest(prepare.__name__):
                old, new = (self.run_one("slider", play, x) for x in (OLD, NEW))
                self.assertEqual(new[:2], old[:2])
                (output, changed, _, _, unchanged), (again, _), reads = new
                self.assertTrue(changed, "the change was never read")
                self.assertTrue(unchanged or output[0] == "DRAG_COMMITTED")
                commits = [output[0], again[0]].count("DRAG_COMMITTED")
                self.assertEqual({x: old[2][x] - n for x, n in reads.items()}, {x: n*commits for x, n in LESS.items()})


class InterruptedTests(Releases, matched.InterruptedTests):
    pass


class SessionTests(Releases, matched.SessionTests):
    """U over C3DMATE: the match gives back the mates of the stored record."""
    def check(self, *changes):
        """R19O checks the types of the ledger with its first read and meets a later change of types only right behind
        the match, see test_profile_typed_undo.py. The base class still expects the match itself to stop there."""
        super().check(*(x for x in changes if x[2] not in TYPES))
        for source, count, kind in changes:
            if kind in TYPES:
                with self.subTest(kind, count=count):
                    self.types(source, count, kind)

    def types(self, source, count, kind):
        def play(case):
            mechanisms.opened(case)
            first, mates = kept(case), lambda: len(case.field(case.call("c3d-db"), "mates"))
            self.mate(case)
            native(case, first)
            before, watch = kept(case), Counted(case, kind, source, count)
            output, reads = case.run_drag(), dict(watch.reads)
            watch.edit = None, None
            self.assertTrue(watch.changed, "the change was never read")
            return output, reads, mates(), kept(case) == before, exact(case.g["*c3d-session*"]), case.run_drag((), "ESC")

        output, _, _, unchanged, _, again = self.both(play)
        self.assertEqual((output[0], *output[3:5], unchanged, again[0]), ("HOLD", [], [], True, "NO_APPLY"))
        self.assertFalse(output[6], "no frame was shown")


for _count in range(3, 17):
    setattr(SessionTests, f"test_types_only_from_reading_{_count}",
            lambda self, count=_count: self.check(*(("ledger", count, kind) for kind in TYPES)))


class DamagedTests(Releases, matched.DamagedTests):
    """After REDO the damaged record is the one of the last commit, which R19P knows without having decoded it."""


class EscapeTests(Releases, matched.EscapeTests):
    pass


def load_tests(loader, tests, pattern):
    every = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite([ChangeTests("test_the_numbers_of_readings"), RedoChangeTests("test_the_numbers_of_readings")])
    suite.addTests(loader.loadTestsFromTestCase(DamagedTests))
    suite.addTests(SessionTests(name) for name in loader.getTestCaseNames(SessionTests)
                   if every or "types_only" not in name)
    suite.addTests(StartTests("test_" + name) for name in (mechanisms.TABLE if every else StartTests.SELECTED))
    suite.addTests(InterruptedTests(f"test_{source}_{count}") for source, count in
                   (InterruptedTests.table() if every else InterruptedTests.SELECTED))
    suite.addTests(EscapeTests(name) for name in loader.getTestCaseNames(EscapeTests) if ("40th" in name) != every)
    for case in (ChangeTests, RedoChangeTests):
        suite.addTests(case(steady._case(f"{source} {count}", kind))
                       for source, count, kind in (case.table() if every else case.SELECTED))
    suite.addTests(OneReadingTests(steady._case(f"ledger {count}", kind))
                   for count, kind in (OneReadingTests.table() if every else OneReadingTests.SELECTED))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
