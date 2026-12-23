"""R19D and R19F on the same complete drawing: same results, same refusals.

R19F leaves out the second full read when a guard follows a guard with no
outside call in between. These cases prove both halves of that sentence: no
outside call lies in such a gap, and a change that starts during any outside
call of the commit is refused by both releases at the same stage.
"""
import os
from unittest import TestCase, TestResult, TestSuite
from unittest.mock import patch

import cells
from full_drawing import FullDrawing
from lisp import Runtime, Sym, TRUE, cons
from quick import OnQuickCore
from steady import OnSteadyCore
from test_profile_quick import exact

# Test doubles of plain language functions. Everything else is CAD, COM or a DLL.
LANGUAGE = {"type", "chr", "exit", "strcase", "substr", "vl-catch-all-apply", "vl-catch-all-error-p", "logand",
            "vl-catch-all-error-message", "vl-princ-to-string", "vl-prin1-to-string", "vl-symbol-name", "princ",
            "vl-string->list", "vl-remove-if-not", "vl-position", "rtos", "ascii", "vl-string-search"}


class Drawing(FullDrawing):
    cam_rows, follower_rows = 34, 4
    play = None

    def runTest(self):
        with cells.shared():
            self.output = self.play(self)

    def open_drawing(self, **kind):
        super().open_drawing(**kind)
        self.hook("command-s", lambda command, option: "undo " + option.strip("_").lower())
        self.hook("entmod", lambda data: "entmod")
        self.hook("vla-setxrecorddata", lambda *_: "store")
        self.hook("c3d_ci22_scan_13", lambda: "scan")
        read = self.g["entget"]
        self.edit = self.after = self.changed = None
        self.seen = []
        self.g["entget"] = lambda name, *apps: self.view(str(name), read(name, *apps))

    def hook(self, name, label):
        plain = self.g[name]

        def call(*args):
            result = plain(*args)
            if self.closed:
                self.seen.append(label(*args))
            return result
        self.g[name] = call

    def view(self, name, rows):
        if self.edit and self.closed and rows and self.edit[0] == name and self.after in self.steps():
            edited = self.edit[1](rows)
            self.changed = self.changed or exact(edited) != exact(rows)
            return edited
        return rows

    def steps(self):
        """The outside calls so far, numbered per kind: entmod 1, entmod 2, ..."""
        return [f"{x} {self.seen[:i+1].count(x)}" for i, x in enumerate(self.seen)]

    def state(self):
        return exact([self.insert("34"), self.insert("3B"), self.record_rows(), self.g["*c3d-session*"]])

    def run_drag(self, angles=(.05,), end="CLICK"):
        self.seen.clear()
        result = self.drag(angles, end)
        return (self.field(result, "status"), self.field(result, "reason"), exact(result), self.writes[:], self.actions[:],
                self.steps(), exact(self.shown), self.closed[:])

    def calls(self):
        """COMMIT-IO of C3DRESULT: how often each kind of work ran."""
        rows = self.field(self.g["*c3d-if-profile*"], "commit-io")
        return {str(row[0]): self.field(row[1:], "calls") for row in rows if isinstance(row, list)}


class PreviousDrawing(OnQuickCore, Drawing):
    pass


class SteadyDrawing(OnSteadyCore, Drawing):
    pass


class DrawingPair(TestCase):
    old, new = PreviousDrawing, SteadyDrawing

    def one(self, kind, play):
        case = kind()
        case.play = play
        result = TestResult()
        case.run(result)
        for _, trace in result.errors + result.failures:
            self.fail(trace)
        return case.output

    def both(self, play):
        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        for part_old, part_new in zip(old, new, strict=True):
            self.assertEqual(part_new, part_old)
        return new


class SameResultTests(DrawingPair):
    def test_flat_drags_unmoved_click_and_escape(self):
        def play(case):
            case.open_drawing()
            out = [case.state()]
            # The second commit starts from the record that R19F itself wrote.
            for angles, end in (((.05, .1), "CLICK"), ((-.04,), "CLICK"), (None, "CLICK"), ((.05,), "ESC")):
                out += [case.run_drag(angles or (case.pose()[0],), end), case.state()]
            return out

        start, first, a, second, b, still, c, escaped, d = self.both(play)
        self.assertEqual([x[0] for x in (first, second, still, escaped)],
                         ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])
        self.assertEqual([x[3] for x in (first, second, still, escaped)], [["34", "3B", "record"]]*2 + [[], []])
        self.assertEqual(first[4], ["_BEGIN", "_END"])
        self.assertEqual(len({str(x) for x in (start, a, b)}), 3)
        self.assertEqual((c, d), (b, b))

    def test_light_roller_drag(self):
        def play(case):
            case.open_drawing(light=True, roller=True)
            return [case.run_drag((-.05,)), case.state()]
        self.assertEqual(self.both(play)[0][0], "DRAG_COMMITTED")


class GapTests(DrawingPair):
    """What runs between two guards, and which guards read the drawing."""
    # COMMIT-IO calls: guard, guard-same, all-bodies, ledger-read, compare.
    counts = (10, 7, 10, 14, 38)

    def watch(self, case, angles=(.05,)):
        log, depth, apply = [], [0], Runtime._apply

        def wrap(vm, name, args):
            if not isinstance(name, str) or not case.closed:
                return apply(vm, name, args)
            if name == "c3d-g6b-guard":
                log.append(["kept"])
                depth[0] += 1
                try:
                    return apply(vm, name, args)
                finally:
                    depth[0] -= 1
                    log.append([])
            if name == "c3d-g6b-raw" and depth[0]:
                log[-1][0] = "full"
            if not depth[0] and callable(case.g.get(name)) and name not in LANGUAGE:
                if not log:
                    log.append([])
                log[-1].append(str(name))
            return apply(vm, name, args)

        with patch.object(Runtime, "_apply", wrap):
            output = case.run_drag(angles)
        gaps, guards = log[0::2], [x[0] for x in log[1::2]]
        return output, guards, gaps

    def test_only_seven_guards_are_kept_and_nothing_outside_ran_before_them(self):
        def play(case):
            case.follower_rows = 34    # Long rows are the timed ones, as in a real solid.
            case.open_drawing()
            return (*self.watch(case), case.calls())

        old, new = self.one(self.old, play), self.one(self.new, play)
        self.assertEqual(new[0], old[0])
        self.assertEqual(old[1], ["full"]*17)
        kept = [i+1 for i, kind in enumerate(new[1]) if kind == "kept"]
        self.assertEqual(kept, [4, 6, 7, 8, 12, 13, 16])
        self.assertEqual(len(new[1]), 17)
        for output, guards, gaps, calls in (old, new):
            for i, gap in enumerate(gaps[:17]):
                with self.subTest(guard=i+1):
                    (self.assertEqual if i+1 in kept else self.assertNotEqual)(gap, [], "outside calls before this guard")
        # The same numbers are reported to the user.
        same = {"scan": 2, "prism": 1, "track": 3, "pack": 1, "ledger-write": 1, "decode": 1}
        for calls, counts in ((old[3], (17, None, 17, 21, 60)), (new[3], self.counts)):
            names = ("guard", "guard-same", "all-bodies", "ledger-read", "compare")
            self.assertEqual(tuple(calls.get(k) for k in names), counts)
            self.assertEqual({k: calls.get(k) for k in same}, same)
        # Every write has its own full guard directly before and after it.
        for call, before in (("entmod", (9, 10)), ("vla-setxrecorddata", (13,)), ("command-s", (4, 16))):
            places = [i for i, gap in enumerate(new[2]) if call in gap]
            self.assertEqual(tuple(places), before)
            for i in places:
                self.assertEqual(new[1][i], "full", f"first guard after {call}")
        for guard in (9, 10):
            self.assertEqual(new[1][guard-1], "full", "last guard before an entity write")

    def test_an_input_check_after_undo_begin_forces_the_full_read(self):
        def play(case):
            case.open_drawing()
            checks = []
            case.g["c3d_jog_check_25"] = lambda token, mask: (checks.append(token), ["VALID", token])[1]

            def undo(command, option, plain=case.g["command-s"]):
                # A live input token makes APPLY ask the DLL once more.
                if option == "_BEGIN":
                    for name, value in (("*c3d-jm-token*", "late"), ("*c3d-jm-mask*", 0)):
                        next((f for f in reversed(case.vm.frames) if name in f), case.g)[Sym(name)] = value
                return plain(command, option)
            case.g["command-s"] = undo
            return (*self.watch(case), checks)

        output, guards, gaps, checks = self.one(self.new, play)
        self.assertIn("late", checks, "the late native check did not run")
        self.assertEqual(guards[5], "full")
        self.assertIn("c3d_jog_check_25", gaps[5])


class OutsideChangeTests(DrawingPair):
    """A change that becomes visible during one outside call of the commit.

    One test per step and kind of change: test_<step>__<change>. load_tests runs
    SELECTED; a named test, or RUN_ALL=1, reaches the complete table.
    """
    STEPS = ("scan 1", "scan 2", "undo begin 1", "entmod 1", "entmod 2", "store 1", "undo end 1")
    SELECTED = (("scan 2", "solid text"), ("scan 2", "ledger type"), ("undo begin 1", "owner handle"),
                ("undo begin 1", "ledger value"), ("entmod 1", "extra solid row"), ("entmod 1", "block row"),
                ("entmod 2", "integer as real"), ("entmod 2", "ledger code type"), ("store 1", "owner handle"),
                ("store 1", "ledger type"), ("undo end 1", "integer as real"), ("undo end 1", "ledger value"))

    @staticmethod
    def edits():
        swap = lambda old, new: lambda rows: [new if r == old and type(getattr(r, "cdr", 0)) is type(old.cdr) else r for r in rows]

        def ledger_type(rows):
            i = next(i for i, r in enumerate(rows) if not isinstance(r, list) and r.car == 91)
            return [*rows[:i], cons(91, float(rows[i].cdr)), *rows[i+1:]]

        return {
            "solid text": ("33", lambda rows: [*rows[:9], cons(1, "changed SAT row"), *rows[10:]]),
            "integer as real": ("33", swap(cons(70, 1), cons(70, 1.))),
            "extra solid row": ("3A", lambda rows: [*rows, cons(290, 1)]),
            "owner handle": ("space", swap(cons(5, "1E"), cons(5, "1D"))),
            "ledger value": ("record", lambda rows: [*rows[:-1], cons(90, 1)]),
            "ledger type": ("record", ledger_type),
            "ledger code type": ("record", lambda rows: [*rows[:-1], cons(float(rows[-1].car), rows[-1].cdr)]
                                 if not isinstance(rows[-1], list) else rows),
            "block row": ("3B", lambda rows: [*rows, cons(62, 1)]),
        }

    def check(self, step, name):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before = case.state()
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return (*output, case.state() == before, case.state())

        status, reason, _, writes, _, steps, *_ = self.both(play)
        self.assertNotEqual(status, "DRAG_COMMITTED")
        self.assertTrue(reason)
        if step in self.STEPS[:3]:
            # RECOVERY_BLOCKED may still be recorded in the ledger, as before.
            self.assertFalse([x for x in steps if x.startswith("entmod")])
            self.assertLessEqual(set(writes), {"record"})


def _case(step, name):
    return "test_" + f"{step}__{name}".replace(" ", "_")


for _step in OutsideChangeTests.STEPS:
    for _name in OutsideChangeTests.edits():
        setattr(OutsideChangeTests, _case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))


class InsideGuardTests(DrawingPair):
    """The ledger changes during the one DLL call inside a full guard, after its read.

    R19D met it in the next guard. R19F may meet it one guard later, but still
    before the next entity or ledger write.
    """
    def check(self, count, written):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            case.hook("c3d_jog_blocktypes_25", lambda *_: "blocktypes")
            case.edit, case.after = OutsideChangeTests.edits()["ledger value"], f"blocktypes {count}"
            output = case.run_drag()
            self.assertTrue(case.changed)
            return output

        status, reason, _, writes, *_ = self.one(self.new, play)
        self.assertEqual(status, "RECOVERY_BLOCKED")
        self.assertIn("BIND_LEDGER_CHANGED", reason)
        self.assertEqual(writes, written)

    def test_before_the_entity_writes(self):
        self.check(4, [])

    def test_before_the_ledger_write(self):
        self.check(7, ["34", "3B"])


class FailedWriteTests(DrawingPair):
    def test_recovery_reads_everything_again(self):
        """A refused second entity write rolls back with full guards only."""
        def play(case):
            case.open_drawing()
            before, plain, calls = case.state(), case.g["entmod"], []

            def entmod(data):
                calls.append(1)
                if len(calls) == 2:
                    return None
                return plain(data)
            case.g["entmod"] = entmod
            output, guards, _ = GapTests.watch(self, case)
            return output, guards, case.state() == before

        old, new = self.one(self.old, play), self.one(self.new, play)
        self.assertEqual((new[0], new[2]), (old[0], old[2]))
        self.assertNotEqual(new[0][0], "DRAG_COMMITTED")
        self.assertEqual(len(new[1]), len(old[1]))
        failed = 10
        self.assertEqual(set(new[1][failed:]), {"full"}, "a recovery guard was left out")
        self.assertEqual([i+1 for i, kind in enumerate(new[1]) if kind == "kept"], [4, 6, 7, 8])


def load_tests(loader, tests, pattern):
    if os.environ.get("RUN_ALL"):
        return tests
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in
                      (SameResultTests, GapTests, InsideGuardTests, FailedWriteTests))
    suite.addTests(OutsideChangeTests(_case(*pair)) for pair in OutsideChangeTests.SELECTED)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
