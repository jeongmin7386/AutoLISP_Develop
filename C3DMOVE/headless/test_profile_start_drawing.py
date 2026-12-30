"""R19G and R19H on the same complete drawing, from the CMOVE command to the commit.

R19H reads the ledger and the solids as often as R19G before the first frame.
Codes and values are compared each time. The TYPE of each ledger value is taken
for the first read of a CMOVE only, which the user approved; the commit takes it
again. TYPE_ONLY below lists the changes that are therefore refused later, by
the commit and before any write. Everything else stays as in R19G.
"""
import os
from unittest import TestSuite
from unittest.mock import patch

import cells
import test_profile_once_drawing as once
import test_profile_steady_drawing as steady
from lisp import Pair, Runtime, Sym
from start import OnStartCore
from test_collision import record

TYPE_ONLY = once.TYPE_ONLY


class StartDrawing(OnStartCore, steady.Drawing):
    pass


class Pairs:
    old, new = once.OnceDrawing, StartDrawing


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19F."""
    new = StartDrawing
    # The decoded value already stands on the record that the commit begins with.
    counts = (10, 7, 10, 14, 37)


class CommitChangeTests(Pairs, steady.OutsideChangeTests):
    """The record that R19H hands to the commit gives the same refusals there."""
    SELECTED = (("scan 1", "ledger type"), ("scan 1", "ledger value"), ("undo begin 1", "ledger type"),
                ("entmod 1", "solid text"), ("store 1", "ledger code type"), ("undo end 1", "integer as real"))

    def check(self, step, name):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return output, case.state()
        # Both releases agree. As approved for R19G, a change of ledger types
        # alone is no longer met once the Undo group is closed.
        committed = self.both(play)[0][0] == "DRAG_COMMITTED"
        self.assertEqual(committed, step == "undo end 1" and name in ("ledger type", "ledger code type"))


class Opening:
    """Numbers the outside calls from the command on, not from the closing click."""
    CALLS = {"entsel": "pick", "c3d_jog_blocktypes_25": "blocktypes", "c3d_ci22_scan_13": "scan",
             "c3d_ci22_prime_13": "prime", "c3d_jog_start_25": "input", "c3d_pv_begin_25": "preview"}

    def open_drawing(self, **kind):
        super().open_drawing(**kind)
        self.trail = ["command 1"]
        for name in self.CALLS:
            if name != "entsel":
                self.follow(name)
        # The fixture keeps CALL as an attribute of the case.
        self.plain, self.call = self.call, self.command

    def follow(self, name):
        plain, label = self.g[name], self.CALLS[name]

        def call(*args):
            result = plain(*args)
            self.trail.append(f"{label} {1 + sum(x.split()[0] == label for x in self.trail)}")
            return result
        self.g[name] = call

    def command(self, name, *args):
        if name != "c3d-ik-core":
            return self.plain(name, *args)
        self.trail[:] = ["command 1"]
        self.follow("entsel")
        # As C3D-BR-RUN calls it: a refusal before the drag is a HOLD.
        answer = self.plain("c3d-g6n-call", Sym(name), None)
        if isinstance(answer, list) and answer[0]:
            return answer[1:]
        reason = answer.cdr if isinstance(answer, Pair) else answer[1:]
        return cells.deep(record(status="HOLD", reason=reason))

    def view(self, name, rows):
        if self.edit and rows and self.edit[0] == name and self.after in self.trail:
            edited = self.edit[1](rows)
            self.changed = self.changed or steady.exact(edited) != steady.exact(rows)
            return edited
        return rows


class PreviousOpening(Opening, once.OnceDrawing):
    new_fields = False


class StartOpening(Opening, StartDrawing):
    new_fields = True


class StartChangeTests(steady.DrawingPair):
    """A change that becomes visible during one outside call before the first frame.

    One test per step and kind of change. load_tests runs SELECTED; a named
    test, or RUN_ALL=1, reaches the complete table.
    """
    old, new = PreviousOpening, StartOpening
    # The first read follows "command 1"; no read of the start follows "blocktypes 5".
    STEPS = ("command 1", "pick 1", "blocktypes 1", "blocktypes 2", "blocktypes 3", "scan 1", "blocktypes 4",
             "prime 1", "input 1", "preview 1", "blocktypes 5")
    SELECTED = (("command 1", "ledger type"), ("command 1", "ledger value"), ("command 1", "integer as real"),
                ("pick 1", "ledger value"), ("pick 1", "ledger type"), ("pick 1", "solid text"),
                ("blocktypes 1", "ledger value"), ("blocktypes 1", "ledger code type"), ("blocktypes 2", "owner handle"),
                ("scan 1", "integer as real"), ("scan 1", "ledger type"), ("preview 1", "extra solid row"),
                ("preview 1", "ledger value"), ("preview 1", "block row"), ("blocktypes 5", "ledger type"))
    edits = staticmethod(steady.OutsideChangeTests.edits)

    def play(self, step, name, warm=False):
        def run(case):
            case.cam_rows = 6
            case.open_drawing()
            if warm:
                self.assertEqual(case.run_drag((.03,))[0], "DRAG_COMMITTED")
            before = case.state()
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return output, case.state() == before
        return run

    def check(self, step, name):
        # Right after reopening nothing is cached, and the record must give itself
        # when encoded again. After a drag it is compared with the last proved one.
        for warm in ((False, True) if step == "command 1" else (False,)):
            with self.subTest(second_drag=warm):
                old, new = (self.one(kind, self.play(step, name, warm)) for kind in (self.old, self.new))
                for status, _, _, writes, actions, *_ in (old[0], new[0]):
                    self.assertNotEqual(status, "DRAG_COMMITTED")
                    self.assertEqual((writes, actions), ([], []))
                self.assertTrue(new[1], "the drawing stays as it was")
                later = name in TYPE_ONLY and step not in ("command 1", "blocktypes 5")
                if not later:
                    self.assertEqual(new, old)
                else:
                    # R19G stopped before the first frame. R19H shows the drag, and
                    # the first read of its commit takes every type again.
                    self.assertFalse(old[0][6], "R19G showed no frame")
                    self.assertTrue(new[0][6])
                    self.assertIn("BIND_LEDGER_CHANGED", new[0][1])


for _step in StartChangeTests.STEPS:
    for _name in StartChangeTests.edits():
        setattr(StartChangeTests, steady._case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))


class FailedStartTests(steady.DrawingPair):
    """The input or the preview refuses to start. Nothing was written, and the
    read that has to show this takes every type, as before."""
    old, new = PreviousOpening, StartOpening

    def check(self, function, change, reason):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before, call = case.state(), case.g[function]
            refused = f"{case.CALLS[function]} 1"
            # The call itself is made, so CHANGE becomes visible with its answer.
            case.g[function] = lambda *args: [call(*args), ["HOLD", "REFUSED"]][1]
            if change:
                case.edit, case.after = StartChangeTests.edits()[change], refused
            output = case.run_drag()
            self.assertEqual(bool(change), bool(case.changed))
            case.edit, case.g[function] = None, call
            unchanged = case.state() == before
            return output, unchanged, None if change else case.run_drag((.1,))[0]

        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        self.assertEqual(new, old)
        (status, why, _, writes, actions, *_), unchanged, again = new
        self.assertEqual((status, writes, actions, unchanged),
                         ("RECOVERY_BLOCKED" if change else "NO_APPLY", [], [], True))
        self.assertIn(reason, why)
        self.assertEqual(again, None if change else "DRAG_COMMITTED")

    def test_refused_input(self):
        self.check("c3d_jog_start_25", None, "JOG_INPUT_START")

    def test_refused_input_with_a_change_of_types_only(self):
        self.check("c3d_jog_start_25", "ledger type", "JOG_INPUT_START")

    def test_refused_preview(self):
        self.check("c3d_pv_begin_25", None, "PREVIEW_START")

    def test_refused_preview_with_a_change_of_types_only(self):
        self.check("c3d_pv_begin_25", "ledger code type", "PREVIEW_START")


class WorkTests(steady.DrawingPair):
    old, new = PreviousOpening, StartOpening
    WATCH = ("c3d-g6b-raw", "c3d-g6b-all-bodies", "c3d-g6b-guard", "c3d-g6b-envelope", "c3d-g6b-proof")
    FLAGS = ("*r19h-scope*", "*r19h-fast*", "*r19b-io*", "*r19c-io*", "*r19e-keep*")

    def watch(self, case, angles=(.05,), end="CLICK"):
        """Work before the first event, and the switches at each later stage."""
        count, flags, stack, apply = {}, {}, [], Runtime._apply
        stage = ["start"]
        value = lambda name: next((f[Sym(name)] for f in reversed(case.vm.frames) if name in f), None)
        encoded = ("c3d-g6n-encode-node", "c3d-r19d-decode", "c3d-g6n-decode-node")

        def wrap(vm, name, args):
            text = isinstance(name, str)
            if text and name in ("c3d-jm-events-run", "c3d-r19c-commit"):
                stage[0] = str(name)
                flags[stage[0]] = [x for x in self.FLAGS if value(x)]
            if text and stage[0] == "start":
                if name in self.WATCH or name in encoded and name not in stack:
                    count[str(name)] = count.get(name, 0) + 1
                if name in ("c3d-r19c-row-match", "c3d-r19b-io-row-p") and len(args[0] or []) > 1000:
                    count["types"] = count.get("types", 0) + 1
                if value("*r19e-keep*"):
                    count["left out"] = 1
            if text:
                stack.append(name)
            try:
                return apply(vm, name, args)
            finally:
                if text:
                    stack.pop()

        with patch.object(Runtime, "_apply", wrap):
            output = case.run_drag(angles, end)
        return output, count, flags, case.trail[:]

    @staticmethod
    def report(case):
        """The start as C3DRESULT shows it. The previous release has no such fields."""
        field, rows = case.field, case.g["*c3d-if-profile*"]
        parts = [field(rows, key) for key in ("start-source-ms", "start-open-ms", "drive-start-ms")] \
            if case.new_fields else []
        work = {str(x[0]): field(x[1:], "calls") for x in field(rows, "start-io") if isinstance(x, list)} \
            if case.new_fields else {}
        total = field(rows, "start-total-ms") if case.new_fields else 0
        return parts, total, field(rows, "start-verify-ms") if case.new_fields else 0, work

    def test_every_read_stays_and_the_record_is_coded_once_at_most(self):
        def play(case):
            case.follower_rows = 34
            case.open_drawing()
            first = self.watch(case)
            profile = self.report(case)
            calls = case.calls()
            escaped = self.watch(case, (.1,), "ESC")
            return (first, escaped, self.watch(case, (.1,))), profile, calls, case.state()

        (old, _, old_calls, old_state), (new, profile, calls, state) = (self.one(k, play) for k in (self.old, self.new))
        self.assertEqual([x[0] for x in new], [x[0] for x in old])
        self.assertEqual([x[3] for x in new], [x[3] for x in old], "the same outside calls in the same order")
        self.assertEqual((calls, state), ({**old_calls, "compare": old_calls["compare"]-1}, old_state))
        reads = {"c3d-g6b-raw": 11, "c3d-g6b-all-bodies": 5, "c3d-g6b-guard": 4, "c3d-g6b-proof": 1}
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(drag=i+1):
                self.assertEqual({k: a[1].get(k) for k in reads}, reads)
                self.assertEqual({k: b[1].get(k) for k in reads}, reads)
                self.assertNotIn("left out", b[1])
                self.assertEqual(b[1].get("types"), 1, "types are taken for the first read only")
                # Only the first CMOVE after reopening decodes and encodes.
                self.assertEqual([b[1].get(k) for k in ("c3d-r19d-decode", "c3d-g6n-encode-node")],
                                 [1, 1] if i == 0 else [None, None])
                self.assertEqual(a[1].get("c3d-g6n-encode-node"), 2 if i == 0 else 1)
                # The switches end before the first event.
                self.assertEqual(b[2]["c3d-jm-events-run"], [])
                if "c3d-r19c-commit" in b[2]:
                    self.assertEqual(b[2]["c3d-r19c-commit"], [])
        # C3DRESULT shows the parts of the start with the same counts.
        parts, total, verify, work = profile
        self.assertTrue(all(isinstance(x, float) for x in (*parts, total, verify)))
        self.assertEqual(total, sum(parts))
        self.assertEqual({k: work.get(k) for k in ("ledger-read", "all-bodies", "guard", "guard-same", "decode")},
                         {"ledger-read": 11, "all-bodies": 5, "guard": 4, "guard-same": None, "decode": 2})

    def test_a_refused_start_leaves_no_switch_behind(self):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            case.edit, case.after = StartChangeTests.edits()["ledger value"], "blocktypes 1"
            refused = case.run_drag()
            case.edit = None
            left = [x for x in (*self.FLAGS, "*r19h-record*", "*r19h-io*", "*r19h-ms*") if case.g.get(x)]
            return refused[0], left, case.run_drag()[0]
        self.assertEqual(self.one(self.new, play), ("HOLD", [], "DRAG_COMMITTED"))


def load_tests(loader, tests, pattern):
    # StartDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    cases = (StartDrawing, SameResultTests, GapTests, FailedStartTests, WorkTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    for table in (CommitChangeTests, StartChangeTests):
        if os.environ.get("RUN_ALL"):
            suite.addTests(loader.loadTestsFromTestCase(table))
        else:
            suite.addTests(table(steady._case(*pair)) for pair in table.SELECTED)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
