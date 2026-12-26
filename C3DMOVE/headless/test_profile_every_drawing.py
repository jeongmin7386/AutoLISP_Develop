"""The other mechanisms on complete drawings, from the CMOVE command to the end of its Undo group.

Since R19K they confirm as the profile cam does: one transaction and one ledger
write instead of STEP and FINISH. R19J and R19K end in the same drawing. The full
reads that R19K leaves out are the seven places of the profile cam and no others.
"""
import os
import sys
from unittest import TestCase, TestResult, TestSuite
from unittest.mock import patch

import cells
import mechanism_drawing as drawings
import test_profile_steady_drawing as steady
from lisp import Runtime, Sym
from mechanism_drawing import NEW, OLD

TABLE = {shape.__name__.lower(): shape for shape in drawings.ALL}
BLOCKS = dict(slider=1, cover=1, push=2, chain=3, wedge=2, relay=3, branch=3, merge=5, rotary=2, lever=3, mixed=4,
              cam=2, camroller=2, spring=2, springroller=2, linked=3, fourbar=3)
OFF = ("linked", "fourbar")      # C3DCOLLISION Off, as after loading. The other examples need it On.


class MechanismCase(TestCase):
    def run_one(self, name, play, generation=NEW, **settings):
        shape = TABLE[name]
        case = type(shape.__name__, (shape,), {"generation": generation, **settings})("runTest")
        case.play = play
        result = TestResult()
        case.run(result)
        for _, trace in result.errors + result.failures:
            self.fail(trace)
        return case.output


def each(check, names=TABLE):
    """One test per mechanism. load_tests may run fewer of them."""
    def install(cls):
        for name in names:
            setattr(cls, "test_" + name, lambda self, name=name: getattr(self, check)(name))
        return cls
    return install


@each("same")
class SameResultTests(MechanismCase):
    """Five commands in a row leave the same drawing, frames and answers on both releases."""
    SELECTED = ("slider", "push", "rotary", "cam", "linked")

    def same(self, name):
        def play(case):
            case.open_drawing()
            out = [case.state()]
            # The second commit starts from the record that this release itself wrote.
            for values, end in ((None, "CLICK"), (case.back(), "CLICK"), ((0.,), "CLICK"), ((), "CLICK"),
                                (case.back(), "ESC")):
                out += [case.run_drag(values, end), case.state()]
            return out

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual([x[0] for x in new[1::2]],
                         ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_CHANGE", "NO_CHANGE", "NO_APPLY"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if i % 2 == 0:
                self.assertEqual(b, a, f"poses, ledger with all types and session after command {i//2}")
                continue
            # Status, reason and all fields of C3DRESULT but PERFORMANCE. The frames shown and the closed input.
            self.assertEqual((b[:3], b[4], b[6:]), (a[:3], a[4], a[6:]))
            if b[0] == "DRAG_COMMITTED":
                self.assertEqual((b[3].count("record"), a[3], b[4][-2:]), (1, [*b[3], "record"], ["_BEGIN", "_END"]))
            else:
                self.assertEqual((b[3], a[3]), ([], []))
        states = new[0::2]
        self.assertEqual(len({str(x) for x in states}), 3)
        self.assertEqual(states[3:], [states[2]]*3)


@each("gaps")
class GapTests(MechanismCase):
    """No outside call lies between a kept guard and the full one it stands on."""
    watch = steady.GapTests.watch

    def gaps(self, name):
        def play(case):
            case.open_drawing()
            watched = self.watch(case, None)
            return (*watched, case.calls(case.g["*c3d-ux-last*"]), list(case.blocks), len(case.record_rows()))

        output, guards, gaps, calls, blocks, rows = self.run_one(name, play)
        self.assertEqual((output[0], len(blocks)), ("DRAG_COMMITTED", BLOCKS[name]))
        kept = [i+1 for i, kind in enumerate(guards) if kind == "kept"]
        # One guard per block belongs to the entity writes. One more follows the collision check
        # if there is any. The others are those of the profile cam.
        on = 0 if name in OFF else 1
        n = len(blocks)+on
        self.assertEqual((len(guards), kept), (n+14, [3+on, 5+on, 6+on, 7+on, n+9, n+10, n+13]))
        for i, gap in enumerate(gaps[:len(guards)]):
            with self.subTest(guard=i+1):
                if i+1 in kept:
                    self.assertEqual(gap, [], "outside calls before a kept guard")
        # Shapes are proved by the collision DLL. All of that precedes the transaction.
        shapes = [i+1 for i, gap in enumerate(gaps) if [x for x in gap if x.startswith("c3d_ci22_")]]
        self.assertEqual(set(shapes), {2} if on else set())
        self.assertEqual(guards[:2+on], ["full"]*(2+on))
        # Every write has its own full guard directly before and after it.
        writes = {call: [i for i, gap in enumerate(gaps) if call in gap]
                  for call in ("entmod", "vla-setxrecorddata", "command-s")}
        self.assertEqual(len(writes["entmod"]), len(output[3])-1)
        self.assertEqual((writes["vla-setxrecorddata"], writes["command-s"]), ([n+10], [3+on, n+13]))
        for places in writes.values():
            for i in places:
                self.assertEqual(guards[i], "full")
        for i in writes["entmod"]:
            self.assertEqual(guards[i-1], "full")
        # The same numbers are reported to the user, and one record is written.
        counts = {"guard": n+7, "guard-same": 7, "all-bodies": n+7, "ledger-read": n+11, "scan": 2*on or None,
                  "pack": 1, "ledger-write": 1, "decode": 1}
        self.assertEqual({k: calls.get(k) for k in counts}, counts)


def opened(case):
    """The drawing with its ledger. Examples 01 and 06 get theirs in the first CMOVE."""
    case.open_drawing()
    if case.record_rows() is None:
        case.run_drag((1.,), "ESC")
        case.forget()
    return case.state()


class OutsideChangeTests(MechanismCase):
    """A change that becomes visible during one outside call of the commit.

    One test per mechanism, step and kind of change. load_tests runs SELECTED;
    a named test, or RUN_ALL=1, reaches the complete table. That is every step
    with every change for the slider. The others differ from it in the number of
    blocks written, so each of them has one change at each write.
    """
    SELECTED = (("slider", "scan 2", "solid text"), ("slider", "undo begin 1", "ledger value"),
                ("slider", "entmod 1", "extra solid row"), ("slider", "store 1", "ledger code type"),
                ("slider", "undo end 1", "owner handle"), ("slider", "undo end 1", "ledger type"),
                ("slider", "blocktypes 5", "ledger type"), ("slider", "blocktypes 9", "ledger value"),
                ("push", "entmod 1", "extra solid row"), ("lever", "entmod 3", "owner handle"),
                ("cam", "store 1", "ledger type"), ("linked", "entmod 3", "integer as real"))
    KINDS, TYPES = tuple(steady.OutsideChangeTests.edits()), ("ledger type", "ledger code type")

    @staticmethod
    def steps(name):
        """Every outside call after the click. The block types are asked inside a full read."""
        n = BLOCKS[name]
        return ("scan 1", "scan 2", "undo begin 1", *[f"entmod {i+1}" for i in range(n)], "store 1", "undo end 1",
                *[f"blocktypes {i+1}" for i in range(n+8)])

    @classmethod
    def table(cls):
        yield from (("slider", step, kind) for step in cls.steps("slider") for kind in cls.KINDS)
        for at, name in enumerate(TABLE):
            writes = [step for step in cls.steps(name) if step.startswith(("entmod", "store", "undo end"))]
            if name != "slider":
                yield from ((name, step, cls.KINDS[(at+i) % len(cls.KINDS)]) for i, step in enumerate(writes))

    @staticmethod
    def edit(case, kind):
        """The same changes as for the profile cam, on the first and last solid and the last block."""
        handle, change = steady.OutsideChangeTests.edits()[kind]
        solids = list(case.solids)
        return {"33": solids[0], "3A": solids[-1], "3B": case.blocks[-1]}.get(handle, handle), change

    @classmethod
    def unmet(cls, name, kind):
        """The steps after the last look at what changes here. The next CMOVE meets it instead.

        A full read asks for the ledger, the block types and the solids in this order. The types
        of the new record are proved once, by the first read after the store.
        """
        last = cls.steps(name)[-3:]
        return ("undo end 1", *last) if kind in cls.TYPES else last[-1:] if kind == "ledger value" else ()

    def check(self, name, step, kind):
        def play(case):
            before = opened(case)
            case.edit, case.after = self.edit(case, kind), step
            output, seen, after = case.run_drag(), case.changed, case.state()
            undo, late, following = case.host.vars["UNDOCTL"] & 8, None, []
            if output[0] == "DRAG_COMMITTED":
                case.view = lambda name, rows, edit=case.edit: edit[1](rows) if name == edit[0] else rows
                late = case.run_drag(case.back())
                del case.view
            case.edit = None
            # A lever at its start can only go forward. The next command restores the start of an open group.
            first = (case.steps[0],) if after == before or undo else case.back()
            for values in (first, case.back()):
                answer = case.run_drag(values)
                following.append((answer[0], answer[3], case.field(case.g["*c3d-ux-last*"], "entry-recovery"),
                                  case.state() == after))
            return output, seen, after == before, undo, late, following

        output, seen, still, undo, late, following = self.run_one(name, play)
        unmet = step in self.unmet(name, kind)
        self.assertEqual(seen, None if unmet and step == self.steps(name)[-1] else True)
        if unmet:
            self.assertEqual((output[0], late[0], late[3]), ("DRAG_COMMITTED", "HOLD", []))
        else:
            self.assertIn(output[0], ("NO_APPLY", "DRAG_ROLLED_BACK", "RECOVERY_BLOCKED"))
            self.assertTrue(output[1])
        if output[0] in ("NO_APPLY", "DRAG_ROLLED_BACK"):
            self.assertEqual((still, undo), (True, 0))
        if step in ("scan 1", "scan 2", "undo begin 1", "blocktypes 1", "blocktypes 2") and kind not in self.TYPES:
            self.assertLessEqual(set(output[3]), {"record"}, "a block was written after the change")
        # The change is gone. Either CMOVE works, after it restored the start of an open group,
        # or it stays blocked and writes nothing.
        if following[0][0] == "RECOVERY_BLOCKED":
            self.assertEqual(output[0], "RECOVERY_BLOCKED")
            self.assertEqual([(x[0], x[1], x[3]) for x in following], [("RECOVERY_BLOCKED", [], True)]*2)
        else:
            restored = "PREVIOUS_DRAG_CANCELLED" if output[0] == "RECOVERY_BLOCKED" and undo else "NOT_NEEDED"
            self.assertEqual([(x[0], x[2]) for x in following],
                             [("DRAG_COMMITTED", restored), ("DRAG_COMMITTED", "NOT_NEEDED")])


for _pair in OutsideChangeTests.table():
    setattr(OutsideChangeTests, steady._case(" ".join(_pair[:2]), _pair[2]),
            lambda self, pair=_pair: self.check(*pair))


class FailedWriteTests(MechanismCase):
    """Each write of the one transaction fails in turn. All blocks and the ledger go back together."""
    SELECTED = ("slider", "push", "lever")

    @staticmethod
    def faults(case, blocks):
        """Name: (host function, its call that fails, what the failing call does)."""
        def nothing(plain, *args):
            return None

        def broken(plain, *args):
            raise ValueError("Automation Error")

        def after(plain, *args):
            plain(*args)
            raise ValueError("Automation Error")

        def silent(plain, data):
            return data

        ways = (nothing, broken, after, silent)
        for i in range(blocks):
            yield f"entity {i+1} {ways[i % 4].__name__}", "entmod", i+1, ways[i % 4]
        yield "ledger refused", "vla-setxrecorddata", 1, broken
        yield "ledger written, then an error", "vla-setxrecorddata", 1, after

    def writes(self, name):
        def play(case):
            before, out = opened(case), []
            for fault, function, nth, way in self.faults(case, BLOCKS[name]):
                plain, calls = case.g[function], []

                def call(*args):
                    calls.append(1)
                    return way(plain, *args) if len(calls) == nth else plain(*args)
                case.g[function] = call
                output, guards, _ = steady.GapTests.watch(self, case, None)
                case.g[function] = plain
                out.append((fault, output, guards, case.state() == before, case.host.vars["UNDOCTL"] & 8))
            return out, case.run_drag()

        failed, done = self.run_one(name, play)
        self.assertEqual(len(failed), BLOCKS[name]+2)
        for fault, output, guards, still, undo in failed:
            with self.subTest(fault):
                self.assertEqual((output[0], still, undo), ("DRAG_ROLLED_BACK", True, 0), output[1])
                self.assertTrue(output[1])
                self.assertEqual(output[4][-2:], ["_BEGIN", "_END"])
                kept = [i for i, kind in enumerate(guards) if kind == "kept"]
                self.assertLess(max(kept), len(guards)-3, "a check after the rollback was left out")
        self.assertEqual(done[0], "DRAG_COMMITTED")


for _name in TABLE:
    setattr(FailedWriteTests, "test_" + _name, lambda self, name=_name: self.writes(name))


class BlockedTests(MechanismCase):
    """The Undo group or the way back fails as well. This is never reported as a clean end."""
    @staticmethod
    def arm(case, faults):
        """Let host functions fail. FAULTS: name -> which calls of it fail and whether they act first."""
        plain = {name: case.g[name] for name in faults}
        for name, (fails, acts) in faults.items():
            seen = []

            def call(*args, name=name, fails=fails, acts=acts, seen=seen):
                seen.append(args)
                if not fails(len(seen), args):
                    return plain[name](*args)
                if acts:
                    plain[name](*args)
                raise ValueError("Automation Error")
            case.g[name] = call
        return lambda: case.g.update(plain)

    def outcome(self, faults, name="push", follow=2):
        def play(case):
            before = opened(case)
            restore = self.arm(case, faults)
            output = case.run_drag()
            restore()
            out = [output, case.state() == before, case.host.vars["UNDOCTL"] & 8, []]
            for _ in range(follow):
                later = case.run_drag(case.back())
                out[3].append((later[0], case.field(case.g["*c3d-ux-last*"], "entry-recovery"), later[4][-2:]))
            return out
        return self.run_one(name, play)

    def test_an_undo_group_that_does_not_begin_writes_nothing(self):
        for acts in (False, True):
            with self.subTest(acts=acts):
                output, still, undo, following = self.outcome(
                    {"command-s": (lambda n, args: args[1] == "_BEGIN", acts)}, follow=1)
                self.assertEqual((output[0], output[3], still, undo), ("DRAG_ROLLED_BACK", [], True, 0))
                self.assertIn("NATIVE_UNDO_BEGIN_FAILED", output[1])
                self.assertEqual(following, [("DRAG_COMMITTED", "NOT_NEEDED", ["_BEGIN", "_END"])])

    def test_a_failed_way_back_blocks_and_the_next_command_restores_the_start(self):
        # The ledger refuses the new record, and the blocks refuse their old places.
        output, still, undo, following = self.outcome({
            "vla-setxrecorddata": (lambda n, args: True, False), "entmod": (lambda n, args: n > 2, False)})
        self.assertEqual((output[0], still, undo), ("RECOVERY_BLOCKED", False, 8))
        self.assertIn("NATIVE_LEDGER_WRITE_FAILED", output[1])
        self.assertEqual(following, [("DRAG_COMMITTED", "PREVIOUS_DRAG_CANCELLED", ["_BEGIN", "_END"]),
                                     ("DRAG_COMMITTED", "NOT_NEEDED", ["_BEGIN", "_END"])])

    def test_an_error_after_the_group_closed_stays_blocked(self):
        # The one Undo step is there, so the whole move can be undone by hand. No command goes on by itself.
        output, still, undo, following = self.outcome({"command-s": (lambda n, args: args[1] == "_END", True)})
        self.assertEqual((output[0], still, undo), ("RECOVERY_BLOCKED", False, 0))
        self.assertIn("NATIVE_UNDO_END_FAILED", output[1])
        self.assertEqual([x[0] for x in following], ["RECOVERY_BLOCKED"]*2)


LATE = dict(relay="BRANCH", branch="BRANCH", merge="BRANCH", rotary="ROTARY", mixed="MIXED", lever="LEVER",
            cam="CAM", camroller="CAM", spring="CAM", springroller="CAM")


@each("late", LATE)
class LateSettingTests(MechanismCase):
    """The collision setting changes in the last scan. Only the mechanism's own last check can still see it."""
    def late(self, name):
        def play(case):
            before, scan = opened(case), case.g["c3d_ci22_scan_13"]
            setting = case.g["*c3d-ci-setting*"]

            def changed():
                found = scan()
                if case.trail()[-1:] == ["scan 2"]:
                    case.g["*c3d-ci-setting*"] = None
                return found
            case.g["c3d_ci22_scan_13"] = changed
            output = case.run_drag()
            case.g.update({"c3d_ci22_scan_13": scan, "*c3d-ci-setting*": setting})
            return output, case.state() == before, case.run_drag()[0]

        output, still, following = self.run_one(name, play)
        self.assertEqual((output[0], output[3], output[4], still), ("NO_APPLY", [], [], True))
        self.assertIn(LATE[name] + "_MODE_CHANGED", output[1])
        self.assertEqual(following, "DRAG_COMMITTED")


class RefusedCommitTests(MechanismCase):
    """The commit stops by itself, without a fault in the drawing. This never ends as a success."""
    def refused(self, arm, name="slider"):
        def play(case):
            before = opened(case)
            restore = arm(case)
            output = case.run_drag()
            restore()
            return (output, case.state() == before, case.host.vars["UNDOCTL"] & 8, case.run_drag()[0])

        output, still, undo, following = self.run_one(name, play)
        self.assertEqual((output[3], still, undo, following), ([], True, 0, "DRAG_COMMITTED"))
        return output

    def after_input(self, change):
        """CHANGE works on the variables of the running command, between the closed input and the commit."""
        done = []

        def bound(case, name, new):
            frame = next(f for f in reversed(case.vm.frames) if name in f)
            frame[name] = cells.deep(new(frame[name]))

        def arm(case):
            end = case.g["c3d_jog_end_25"]

            def closed(token):
                answer = end(token)
                if any("*c3d-pv-confirmed*" in f and f["*c3d-pv-confirmed*"] for f in case.vm.frames):
                    change(case, lambda name, new: bound(case, name, new))
                    done.append(token)
                return answer
            case.g["c3d_jog_end_25"] = closed
            return lambda: case.g.update({"c3d_jog_end_25": end})

        output = self.refused(arm)
        self.assertEqual((output[0], output[4], done), ("NO_APPLY", [], ["tok"]))
        return output[1]

    def test_a_confirmed_pose_off_its_mate_writes_nothing(self):
        """The receipt of the collision check goes along with the pose, so the mates alone are wrong."""
        def change(case, bound):
            def off(snapshot):
                # The slider runs along X. The place in Y belongs to its mate.
                poses = [[part, [at[0], at[1], at[2]+.01, at[3]], turn]
                         for part, at, turn in case.field(snapshot, "poses")]
                bound("*ci-accepted*", lambda receipt: [receipt[0], poses])
                return case.call("c3d-put", Sym("poses"), cells.deep(poses), snapshot)
            bound("*c3d-pv-last*", off)

        self.assertIn("PREVIEW_COMMIT_CONSTRAINT", self.after_input(change))

    def test_only_the_receipt_of_the_last_frame_admits_a_commit(self):
        for label, new in (("another answer", lambda x: ["PREVIEW_HELD", *x[1:]]), ("no answer", lambda x: None),
                           ("an older frame", lambda x: [*x[:2], x[2]-1])):
            with self.subTest(label):
                self.assertIn("PREVIEW_COMMIT_RECEIPT_REQUIRED",
                              self.after_input(lambda case, bound: bound("*c3d-pv-confirmed*", new)))

    def test_a_held_transaction_is_no_success(self):
        """The permission to write is gone after the Undo group began. The empty group is closed again."""
        def arm(case):
            permit = case.vm.functions[Sym("c3d-jm-permit")]
            case.g["c3d-jm-permit"] = lambda: None if case.closed else case.vm._run(*permit, [])
            return lambda: case.g.pop("c3d-jm-permit")

        output = self.refused(arm)
        self.assertNotIn(output[0], ("DRAG_COMMITTED", "NO_CHANGE"))
        self.assertIn("JOG_INPUT_CHANGED", output[1])
        self.assertEqual(output[4], ["_BEGIN", "_END"])


@each("reopened", ("slider", "push", "lever", "cam", "spring", "linked"))
class ReopenTests(MechanismCase):
    """A saved drawing opened again. It holds the record, but neither the session nor the settings."""
    def reopened(self, name):
        def play(case):
            opened(case)
            answers = iter(("Restore", "Restore", "ON", "ON"))
            case.g.update({"getkword": lambda *_: next(answers), "getreal": lambda *_: 0., "initget": lambda *_: None,
                           "prin1": lambda value: value})
            pushed = lambda: case.told(case.field(case.g["*c3d-ux-last*"], "push") or [], "type", "status")
            out = [(case.run_drag()[0], pushed())]
            saved = case.state()
            case.reopen()
            held = case.run_drag(case.back())
            case.host.output.clear()
            case.call("c:" + case.command.lower())
            refused = "".join(case.host.output)
            case.call("c:c3dgsession")
            restored = case.told(case.g["*c3d-ux-last*"], "status")
            if name not in OFF:
                case.call("c:c3dcollision")
                case.call("c:c3dpush")
            still, last = case.state() == saved, case.run_drag(case.back())
            return [*out, (last[0], pushed())], held, refused, restored, still, last

        drags, held, refused, restored, still, last = self.run_one(name, play)
        # CMOVE and the preparation leave a record without a session alone.
        self.assertEqual((held[:2], held[3], held[4]), (("HOLD", "G6_LEGACY_SESSION_REQUIRED"), [], []))
        self.assertIn("HOLD", refused)
        self.assertEqual((restored, still), (("SESSION_RESTORED",), True))
        self.assertEqual([(x[0], x[1][0]) for x in drags], [("DRAG_COMMITTED", drags[0][1][0])]*2,
                         "the same kind of mechanism is driven")
        self.assertEqual((last[3].count("record"), last[4]), (1, ["_BEGIN", "_END"]))


class ModeTests(MechanismCase):
    """Frame and Off have no pushing pair. The driver moves alone, on both releases alike."""
    def check(self, mode):
        def play(case):
            case.open_drawing()
            case.g["*c3d-ci-setting*"] = [case.host.doc, mode, 0.]
            return case.run_drag((4., 8.)), case.state(), [case.insert(h) for h in case.blocks]

        (old, before, _), (new, after, places) = (self.run_one("push", play, x) for x in (OLD, NEW))
        self.assertEqual((new[0], new[3]), ("DRAG_COMMITTED", ["34", "record"]))
        self.assertEqual((new[:3], new[6:], after), (old[:3], old[6:], before))
        self.assertEqual(places[1][0], [20., 0., 0.])

    def test_off(self):
        self.check("Off")

    def test_frame(self):
        self.check("Frame")


class WorkTests(MechanismCase):
    def setUp(self):
        # The counter puts one more Python frame on every nested LISP call.
        self.addCleanup(sys.setrecursionlimit, sys.getrecursionlimit())
        sys.setrecursionlimit(3000)

    def count(self, generation, rows):
        """Interpreted calls from the click to the end of the command, without those of a native loop."""
        def play(case):
            case.open_drawing()
            work, plain, outer = [0], Runtime._apply, [None]

            def apply(vm, name, args):
                if isinstance(name, str) and case.closed and (
                        name in vm.functions or outer[0] not in ("mapcar", "vl-every")):
                    work[0] += 1
                before, outer[0] = outer[0], name
                try:
                    return plain(vm, name, args)
                finally:
                    outer[0] = before
            with patch.object(Runtime, "_apply", apply):
                output = case.run_drag()
            return output[0], work[0], len(case.record_rows())
        return self.run_one("slider", play, generation, text_rows=rows)

    def test_the_cost_no_longer_follows_the_length_of_the_record(self):
        # A real solid has more than 32 text rows. Shorter lists are compared in another way.
        (a, old, short), (b, old_long, long) = (self.count(OLD, rows) for rows in (34, 64))
        (c, new, _), (d, new_long, _) = (self.count(NEW, rows) for rows in (34, 64))
        self.assertEqual({a, b, c, d}, {"DRAG_COMMITTED"})
        self.assertGreater(long, short+250)
        # What is left per row is the one decode of the new record.
        self.assertLess(new_long-new, 4*(long-short))
        self.assertGreater(old_long-old, 20*(new_long-new), "R19J walked every row at every comparison")
        self.assertLess(4*new, old)


class ReportTests(MechanismCase):
    START = ["drive-start-ms", "start-total-ms", "start-source-ms", "start-open-ms", "start-verify-ms", "start-io"]
    MEANS = ["mean-plan-ms", "mean-input-check-ms", "mean-final-check-ms", "mean-display-ms", "mean-show-ms"]
    MODEL = ["drawing", "blocks", "ledger-rows"]
    COMMIT = ["commit-path", "commit-total-ms", "commit-finish-ms", "commit-verify-ms", "commit-collision-ms",
              "commit-profile-ms", "commit-transact-ms", "commit-io"]
    CLICK = ["click-total-ms", "click-check-ms", "click-io"]
    CANCEL = ["cancel-total-ms", "cancel-check-ms", "cancel-io"]

    def test_c3dresult_shows_the_parts_of_every_mechanism(self):
        def play(case):
            opened(case)
            clock = [1.e6]      # A reading of the clock can not pass for a time.

            def getvar(name, plain=case.g["getvar"]):
                if name == "DWGNAME":
                    return "C3DEX15_LEVER.dxf"
                if name != "MILLISECS":
                    return plain(name)
                clock[0] += 5.
                return clock[0]
            case.g["getvar"] = getvar
            out, spent = [], []
            for values, end in ((None, "CLICK"), ((0.,), "CLICK"), (case.back(), "ESC"), ((), "ESC")):
                began = clock[0]
                output = case.run_drag(values, end)
                fields = case.performance(case.g["*c3d-ux-last*"])
                spent.append((clock[0]-began, {k: v for k, v in fields.items() if k.endswith("-ms")}))
                out.append((output[0], list(fields), fields, case.told(case.field(case.g["*c3d-ux-last*"], "push"), "type")
                            if output[0] == "DRAG_COMMITTED" else None))
            return out, len(case.record_rows()), spent

        (moved, still, escaped, unmoved), rows, spent = self.run_one("lever", play)
        self.assertEqual([x[0] for x in (moved, still, escaped, unmoved)],
                         ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "NO_APPLY"])
        # Without a frame shown there is nothing to take a mean of.
        for (_, names, fields, _), means, tail in ((moved, self.MEANS, self.COMMIT+self.CLICK),
                                                   (still, [], self.COMMIT+self.CLICK),
                                                   (escaped, self.MEANS, self.CANCEL), (unmoved, [], self.CANCEL)):
            begin = names.index("drive-start-ms")
            self.assertEqual(names[begin:], self.START+means+self.MODEL+tail)
            self.assertFalse([x for x in names if x.startswith(("profile", "preview-sample", "kind", "facets"))])
            self.assertEqual([fields[k] for k in ("drawing", "blocks", "ledger-rows")], ["C3DEX15_LEVER.dxf", 3, rows])
            self.assertGreater(fields["drive-start-ms"], fields["start-verify-ms"])
        for whole, times in spent:
            self.assertEqual({k: v for k, v in times.items() if not 0 <= v < whole}, {}, f"{whole} ms for the command")
        # The means come from the frames of this drag. They are not left at zero.
        for name in self.MEANS:
            self.assertGreater(moved[2][name], 0, name)
        self.assertEqual([x[2]["commit-path"] for x in (moved, still)], ["SINGLE_PUBLISH", "NO_CHANGE"])
        self.assertGreater(moved[2]["commit-transact-ms"], 0)
        self.assertGreater(moved[2]["commit-total-ms"],
                           sum(moved[2][k] for k in ("commit-verify-ms", "commit-collision-ms", "commit-transact-ms")))
        self.assertEqual((moved[2]["commit-profile-ms"], moved[2]["commit-finish-ms"]), (0., 0.))
        self.assertEqual(moved[3], ("LEVER",))


def load_tests(loader, tests, pattern):
    # The drawings themselves are plain cases without a play. Only the tests on them run.
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in
                      (GapTests, LateSettingTests, RefusedCommitTests, BlockedTests, ReopenTests, ModeTests, WorkTests,
                       ReportTests))
    for case in (SameResultTests, OutsideChangeTests, FailedWriteTests):
        if os.environ.get("RUN_ALL"):
            suite.addTests(loader.loadTestsFromTestCase(case))
    if not os.environ.get("RUN_ALL"):
        suite.addTests(SameResultTests("test_" + name) for name in SameResultTests.SELECTED)
        suite.addTests(FailedWriteTests("test_" + name) for name in FailedWriteTests.SELECTED)
        suite.addTests(OutsideChangeTests(steady._case(f"{name} {step}", kind))
                       for name, step, kind in OutsideChangeTests.SELECTED)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
