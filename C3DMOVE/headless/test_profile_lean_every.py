"""The other mechanisms on complete drawings, R19O beside R19P, from the CMOVE command to the end of its Undo group.

They confirm on the same functions as the profile cam. So the same guards are left out, and a full read stays in front
of each block that is written, behind the last of them, behind the stored record and behind the Undo group.
"""
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_lean
import cells
import test_profile_every_drawing as mechanisms
import test_profile_steady_drawing as steady
from lisp import Runtime, Sym
from onlean import lean_core
from test_profile_first_undo import kept, native
from test_profile_lean_drawing import GapTests as ProfileGapTests
from test_profile_quick import exact
from test_profile_typed_undo import NEW as OLD

NEW = SimpleNamespace(release=build_profile_lean, core=staticmethod(lean_core))
BLOCKS, OFF, TABLE = mechanisms.BLOCKS, mechanisms.OFF, mechanisms.TABLE


def outside(output):
    """The answer of a command, and its outside calls without the question for the blocks that each full read asks."""
    return output[:5], [x for x in output[5] if not x.startswith("blocktypes")], output[6:]


class OnLean:
    """The cases of R19K, now with R19P in its place and R19O in that of R19J."""
    def run_one(self, name, play, generation=mechanisms.NEW, **settings):
        for before, now in ((mechanisms.OLD, OLD), (mechanisms.NEW, NEW)):
            generation = now if generation is before else generation
        return super().run_one(name, play, generation, **settings)


@mechanisms.each("same")
class SameResultTests(mechanisms.MechanismCase):
    """Commands in a row, with U and REDO: the same answers, frames and writes and the same drawing with all types."""
    SELECTED = ("slider", "push", "lever", "linked")

    def same(self, name):
        def play(case):
            mechanisms.opened(case)
            out, drawing = [case.state()], [kept(case)]

            def one(*given):
                out.append((case.run_drag(*given), case.state()))
                drawing.append(kept(case))
            for values in ((), (case.back(),), ((0.,),), ((), "CLICK"), (case.back(), "ESC")):
                one(*values)
            native(case, drawing[0])
            one(case.steps[:1])                 # After U.
            native(case, drawing[0])
            native(case, drawing[1], "REDO")
            one(case.back())                    # After REDO.
            one()
            return out, {str(x) for x, value in case.g.items() if str(x).startswith("*r19") and value is not None}

        (old, before), (new, left) = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual([x[0][0] for x in new[1:]], ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_CHANGE",
                                                       "NO_APPLY", *["DRAG_COMMITTED"]*3])
        self.assertEqual(new[0], old[0])
        for i, (a, b) in enumerate(zip(old[1:], new[1:], strict=True)):
            with self.subTest(command=i+1, status=b[0][0]):
                self.assertEqual(outside(b[0]), outside(a[0]), "the answer, the frames, the writes and the calls")
                self.assertEqual(b[1], a[1], "the drawing")
        self.assertEqual(left, before, "what stays in memory behind a command")


@mechanisms.each("gaps")
class GapTests(OnLean, mechanisms.MechanismCase):
    """The order of reads and writes of the profile cam, for one to five blocks."""
    @staticmethod
    def order(blocks, scans):
        return [*["full"], *["none"]*scans, "full", "none", "BEGIN", *["none"]*4, *["full", "entity"]*blocks,
                "full", "none", "none", "record", "none", "full", "none", "END", "full"]

    def gaps(self, name):
        def play(case):
            case.open_drawing()
            watched = steady.GapTests.watch(self, case, None)
            return (*watched, case.calls(case.g["*c3d-ux-last*"]))

        output, guards, gaps, calls = self.run_one(name, play)
        n, on = BLOCKS[name], int(name not in OFF)
        self.assertEqual(output[0], "DRAG_COMMITTED")
        self.assertEqual(ProfileGapTests.order(guards, gaps), self.order(n, on))
        # The shapes are proved by the collision DLL before the full read in front of the transaction.
        shapes = [i for i, gap in enumerate(gaps) if [x for x in gap if x.startswith("c3d_ci22_")]]
        self.assertEqual(shapes, [1] if on else [])
        counts = {"guard": n+5, "guard-same": 9+on, "all-bodies": n+5, "ledger-read": n+7, "scan": 2*on or None,
                  "pack": 1, "ledger-write": 1, "decode": 1, "decode-same": 1, "record-types": 2}
        self.assertEqual({k: calls.get(k) for k in counts}, counts)


@mechanisms.each("own")
class OwnRecordTests(OnLean, mechanisms.MechanismCase):
    """The value and types that each commit goes on with, against a complete decoding of what it has stored."""
    SELECTED = ("cover", "chain", "merge", "mixed", "springroller", "fourbar")

    def own(self, name):
        def play(case):
            mechanisms.opened(case)
            out, plain = [], Runtime._apply

            def apply(vm, name, given):
                done = plain(vm, name, given)
                if name == "c3d-r19p-own":
                    value, payload = given
                    types = [row[1] for row in vm._eval(Sym("*r19c-io-cache*")) or [] if row[0] is payload]
                    out.append((vm._eval(Sym("*r19p-own*")) is value,
                                exact(types) == exact([vm.call("c3d-r19c-row-types", cells.deep(payload))])))
                return done
            for values in (None, case.back(), None):
                with patch.object(Runtime, "_apply", apply):
                    status = case.run_drag(values)[0]
                _, raw, value = case.g["*c3d-g6b-unpack-cache*"]
                rows = cells.deep(case.record_rows())
                stored = case.call("c3d-g6n-unpack", cells.deep(case.call("c3d-g6n-payload", rows)))
                out.append((status, exact(raw) == exact(rows), exact(value) == exact(stored),
                            case.calls(case.g["*c3d-ux-last*"]).get("decode-same")))
            return out
        self.assertEqual(self.run_one(name, play), [(True, True), ("DRAG_COMMITTED", True, True, 1)]*3)


class OutsideChangeTests(OnLean, mechanisms.OutsideChangeTests):
    """Each change is refused with the drawing as before, or as an unfinished group that the next command restores."""
    SELECTED = (("slider", "scan 2", "solid text"), ("slider", "undo begin 1", "ledger value"),
                ("slider", "undo begin 1", "block row"), ("slider", "blocktypes 2", "ledger value"),
                ("slider", "blocktypes 4", "ledger value"), ("slider", "blocktypes 4", "ledger type"),
                ("slider", "blocktypes 5", "ledger type"), ("slider", "undo end 1", "owner handle"),
                ("push", "entmod 1", "extra solid row"), ("lever", "entmod 3", "owner handle"),
                ("linked", "entmod 3", "integer as real"))

    @staticmethod
    def steps(name):
        n = BLOCKS[name]
        return ("scan 1", "scan 2", "undo begin 1", *[f"entmod {i+1}" for i in range(n)], "store 1", "undo end 1",
                *[f"blocktypes {i+1}" for i in range(n+5)])

    @classmethod
    def unmet(cls, name, kind):
        """Two full reads stay behind the stored record, one less than before. The one in front of it is the last whose
        change of types is still met: the record is read back directly behind its write, with all types."""
        last = cls.steps(name)[-2:]
        return ("undo end 1", *last) if kind in cls.TYPES else last[-1:] if kind == "ledger value" else ()


for _pair in OutsideChangeTests.table():
    setattr(OutsideChangeTests, steady._case(" ".join(_pair[:2]), _pair[2]),
            lambda self, pair=_pair: self.check(*pair))


class FailedWriteTests(OnLean, mechanisms.FailedWriteTests):
    SELECTED = ("slider", "push", "lever")


class BlockedTests(OnLean, mechanisms.BlockedTests):
    pass


class LateSettingTests(OnLean, mechanisms.LateSettingTests):
    SELECTED = ("relay", "rotary", "lever", "cam")


class RefusedCommitTests(OnLean, mechanisms.RefusedCommitTests):
    pass


class ReopenTests(OnLean, mechanisms.ReopenTests):
    SELECTED = ("slider", "lever", "linked")


class ModeTests(OnLean, mechanisms.ModeTests):
    def check(self, mode):
        def play(case):
            case.open_drawing()
            case.g["*c3d-ci-setting*"] = [case.host.doc, mode, 0.]
            return case.run_drag((4., 8.)), case.state(), [case.insert(h) for h in case.blocks]

        old, new = (self.run_one("push", play, x) for x in (OLD, NEW))
        self.assertEqual((outside(new[0]), new[1:]), (outside(old[0]), old[1:]))
        self.assertEqual((new[0][0], new[0][3], new[2][1][0]), ("DRAG_COMMITTED", ["34", "record"], [20., 0., 0.]))


class ReportTests(OnLean, mechanisms.ReportTests):
    CLICK = ["click-total-ms"]


def load_tests(loader, tests, pattern):
    every = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in
                      (GapTests, BlockedTests, RefusedCommitTests, ModeTests, ReportTests))
    for case in (SameResultTests, OwnRecordTests, FailedWriteTests, LateSettingTests, ReopenTests):
        suite.addTests(loader.loadTestsFromTestCase(case) if every else
                       (case("test_" + name) for name in case.SELECTED))
    suite.addTests(OutsideChangeTests(steady._case(f"{name} {step}", kind)) for name, step, kind in
                   (OutsideChangeTests.table() if every else OutsideChangeTests.SELECTED))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
