"""R19I and R19J on the same complete drawing, from the CMOVE command to Esc or the commit.

After Esc, and after a refusal before the first write, both releases read the
ledger and all solids once more and compare them with every type. R19J only
does it with the comparison of a commit. There is no approved difference: each
change of the drawing gives the same status, the same words and the same
outside calls. The one addition is INTERRUPTS: a second Esc that breaks off the
comparison after the reading. R19I ended blocked there; R19J repeats the check
once, as both do for a break during the reading.
"""
import os
from unittest import TestSuite
from unittest.mock import patch

import test_profile_click_drawing as clicking
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from lisp import Runtime, Sym, TRUE
from oncancel import OnCancelCore

OLD = clicking.ClickDriving


class CancelDrawing(OnCancelCore, steady.Drawing):
    pass


class CancelDriving(clicking.Driving, CancelDrawing):
    pass


class Pairs:
    old, new = clicking.ClickDrawing, CancelDrawing


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19I."""
    new = CancelDrawing
    counts = opening.GapTests.counts


class CommitChangeTests(Pairs, opening.CommitChangeTests):
    """The commit refuses the same changes at the same places."""


class ClickChangeTests(clicking.ClickChangeTests):
    """A refused click writes nothing. The last check that has to show this is the changed one."""
    old, new = OLD, CancelDriving


class OrbitTests(clicking.OrbitTests):
    old, new = OLD, CancelDriving


class FailedStartTests(opening.FailedStartTests):
    """The input or the preview refuses to start: the same last check, inside the start scope."""
    old, new = OLD, CancelDriving


class CancelChangeTests(steady.DrawingPair):
    """A change that becomes visible during one outside call between the last
    check of the start and the end of the check after Esc.

    One test per step and kind of change. load_tests runs SELECTED; a named
    test, or RUN_ALL=1, reaches the complete table.
    """
    old, new = OLD, CancelDriving
    # The check after Esc makes the call "blocktypes 6". With an orbit that one is
    # the check of the orbit, and the one after Esc makes "blocktypes 7".
    STEPS = ("blocktypes 5", "close 1", "blocktypes 6")
    ORBIT = ("blocktypes 6", "close 1", "blocktypes 7")
    SELECTED = (("blocktypes 5", "ledger type"), ("close 1", "ledger type"), ("close 1", "ledger code type"),
                ("close 1", "ledger value"), ("close 1", "integer as real"), ("close 1", "extra solid row"),
                ("close 1", "owner handle"), ("close 1", "block row"), ("blocktypes 6", "solid text"),
                ("blocktypes 6", "ledger type"))
    SELECTED_ORBIT = (("blocktypes 6", "ledger type"), ("close 1", "integer as real"), ("blocktypes 7", "solid text"))
    edits = staticmethod(steady.OutsideChangeTests.edits)

    def check(self, step, name, turns=()):
        # The check asks for the block types after it has read the ledger and before
        # it reads the solids. A ledger that changes in between is met by the next CMOVE.
        missed = step == f"blocktypes {6 + len(turns)}" and name.startswith("ledger")

        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before, case.turns = case.state(), turns
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag((.05, .1) if turns else (.05,), "ESC")
            self.assertEqual(bool(case.changed), not missed)
            seen, unchanged, case.turns, following = case.trail[:], case.state() == before, (), None
            if missed:
                case.after = "command 1"
                following = case.run_drag((.1,))
                self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return output, seen, unchanged, following, case.state() == before, case.run_drag((.1,))

        output, _, unchanged, following, still, later = self.both(play)
        self.assertEqual(output[0], "NO_APPLY" if missed else "RECOVERY_BLOCKED")
        self.assertEqual((output[3], output[4], unchanged, still), ([], [], True, True))
        if missed:
            self.assertEqual((following[0], following[3], following[4]), ("HOLD", [], []))
        # Nothing of the blocked command stays: with the drawing as before, CMOVE works.
        self.assertEqual(later[0], "DRAG_COMMITTED")


for _step in CancelChangeTests.STEPS:
    for _name in CancelChangeTests.edits():
        setattr(CancelChangeTests, steady._case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))
for _step in CancelChangeTests.ORBIT:
    for _name in CancelChangeTests.edits():
        setattr(CancelChangeTests, steady._case("orbit " + _step, _name),
                lambda self, step=_step, name=_name: self.check(step, name, (3,)))


class InterruptTests(steady.DrawingPair):
    """Esc pressed again breaks off the check after Esc. It is repeated once, never judged."""
    old, new = OLD, CancelDriving
    # These catch every error of the reading and pass it on. All other functions
    # that catch one give their own answer to it.
    PASS_ON = ("c3d-g6n-call", "c3d-g6-motion-read")

    def break_off(self, case, name, times):
        """The next TIMES calls of a Lisp or outside function after Esc are broken off."""
        plain, left = case.g.get(name), [times]
        params, body = case.vm.functions.get(Sym(name), (None, None))

        def call(*args):
            if left[0] and "close 1" in case.trail:
                left[0] -= 1
                raise ValueError("Function cancelled")
            return plain(*args) if plain else case.vm._run(params, body, args)
        case.g[name] = call

        def restore():
            if plain:
                case.g[name] = plain
            else:
                del case.g[name]
        return restore

    def escape(self, name, times):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before, restore = case.state(), self.break_off(case, name, times)
            output = case.drag((.05,), "ESC")
            restore()
            zero = case.field(output, "zero-frame-read")
            return ([case.field(output, x) for x in ("status", "reason", "recovery", "frames")],
                    bool(case.field(zero, "retried")), str(case.field(case.field(zero, "first-read"), "kind")),
                    case.state() == before, case.run_drag((.1,))[0])
        return [self.one(kind, play) for kind in (self.old, self.new)]

    def test_one_break_during_the_reading_and_one_after_it(self):
        for name in ("c3d_jog_blocktypes_25", "c3d-g6-motion-check"):
            old, new = self.escape(name, 1)
            with self.subTest(name):
                self.assertEqual((new[0][0], new[0][2:], *new[1:]), ("NO_APPLY", [[TRUE], 1], True, "EXCEPTION" if
                                 name == "c3d-g6-motion-check" else new[2], True, "DRAG_COMMITTED"))
                if name == "c3d-g6-motion-check":
                    self.assertEqual((old[0][0], old[1]), ("RECOVERY_BLOCKED", False), "R19I gave up here")
                else:
                    self.assertEqual(new, old)

    def test_two_breaks_stay_blocked(self):
        for name in ("c3d_jog_blocktypes_25", "c3d-g6-motion-check"):
            old, new = self.escape(name, 2)
            with self.subTest(name):
                self.assertEqual((new[0][0], new[1], *new[3:]), ("RECOVERY_BLOCKED", True, True, "DRAG_COMMITTED"))
                self.assertEqual(new[0], old[0])

    def sweep(self, case, change=None):
        """The check of one Esc, repeated from the same state, each time broken off at another call."""
        plain, found, seen = Runtime._apply, [], []

        def trial(vm, name, args, at=0):
            count, stack, frames = [0], [], [dict(x) for x in vm.frames]

            def apply(vm, name, args):
                if callable(name):
                    # The host function behind a native name: the same call, counted already.
                    return plain(vm, name, args)
                label = str(name) if isinstance(name, str) else "lambda"
                count[0] += 1
                if count[0] == at:
                    raise ValueError("Function cancelled")
                if not at:
                    owners = [stack[i-1] for i, x in enumerate(stack) if x == "vl-catch-all-apply"]
                    owner = "" if not owners else owners[-1] if owners[-1] not in self.PASS_ON else "reading"
                    seen.append((owner, stack[-1] if stack else "", label))
                stack.append(label)
                try:
                    return plain(vm, name, args)
                finally:
                    stack.pop()
            try:
                with patch.object(Runtime, "_apply", apply):
                    return plain(vm, name, args)
            except ValueError:
                return "ended"
            finally:
                for frame, value in zip(vm.frames, frames):
                    frame.clear()
                    frame.update(value)

        def outer(vm, name, args):
            if name != "c3d-r19j-unwritten" or found:
                return plain(vm, name, args)
            if change:
                case.edit, case.after = CancelChangeTests.edits()[change], "close 1"
            found.append((0, "", trial(vm, name, args)))
            first, last = {}, {}
            for i, kind in enumerate(seen, 1):
                first.setdefault(kind, i)
                last[kind] = i
            both = lambda own: sorted({x[k] for x in (first, last) for k in first
                                       if (k[0] not in ("", "reading")) == own})
            step = 1 if os.environ.get("RUN_ALL") else 60
            for at in both(True) + both(False)[::step]:
                found.append((at, *seen[at-1][:1], trial(vm, name, args, at)))
            case.edit = None
            return plain(vm, name, args)

        with patch.object(Runtime, "_apply", outer):
            status = case.run_drag((.1,), "ESC")[0]
        return status, found

    def com_route(self, case):
        """What answers when the question for the function of the DLL was broken off."""
        plain = case.g["vl-catch-all-apply"]

        def catch(fn, args):
            if isinstance(fn, str):
                return plain(fn, args)
            try:
                return case.vm._run(fn[1] or [], fn[2:], args or [])
            except ValueError as error:
                return error
        case.g.update({"vl-catch-all-apply": catch, "vl-load-com": lambda: None,
                       "vla-get-isdynamicblock": lambda block: 0, ":vlax-false": 0, ":vlax-true": -1})

    def broken(self, change=None):
        def play(case):
            case.follower_rows = 34
            case.open_drawing(light=True)
            self.com_route(case)
            self.assertEqual(case.run_drag()[0], "DRAG_COMMITTED")
            return self.sweep(case, change)
        status, found = self.one(self.new, play)
        self.assertEqual(status, "NO_APPLY", "the check that ran at last was not broken off")
        # The quick test of the ledger codes is one of the places with its own answer.
        self.assertIn("c3d-r19g-ints-p", {owner for _, owner, _ in found})
        return found

    def test_a_break_at_any_call_does_not_block_an_unchanged_drawing(self):
        (_, _, plain), *found = self.broken()
        self.assertEqual(plain, [TRUE])
        self.assertGreater(len(found), 50)
        for at, owner, answer in found:
            with self.subTest(call=at, owner=owner):
                # Before and after the check itself nothing catches the break.
                self.assertEqual(answer, [TRUE] if owner else "ended")

    def test_a_break_at_any_call_does_not_hide_a_change(self):
        for change in ("ledger type", "ledger code type", "integer as real"):
            for at, owner, answer in self.broken(change):
                with self.subTest(change, call=at, owner=owner):
                    self.assertNotEqual(answer, [TRUE])


class WorkTests(steady.DrawingPair):
    old, new = OLD, CancelDriving
    READS = {"c3d-g6b-guard": 1, "c3d-g6b-raw": 1, "c3d-g6b-all-bodies": 1}
    FIELDS = ["cancel-total-ms", "cancel-check-ms", "cancel-io"]
    LEFT = ("*r19j-stop*", "*r19j-check*", *clicking.WorkTests.LEFT)

    def watch(self, case, angles, end):
        """Reads, interpreted calls, their depth and tables of the last check."""
        work, plain, inside, outer, stack = {}, Runtime._apply, [False], [None], []

        def apply(vm, name, args):
            if not isinstance(name, str):
                return plain(vm, name, args)
            begins = name == "c3d-g6u-observe-unwritten"
            inside[0] = inside[0] or begins
            own = name in vm.functions
            if inside[0]:
                keys = [str(name)] if name in self.READS else []
                if own or outer[0] not in ("mapcar", "vl-every"):
                    keys.append("calls")
                if name == "c3d-r19c-row-types":
                    keys.append("ledger table" if len(args[0]) > 1000 else "solid table")
                for key in keys:
                    work[key] = work.get(key, 0) + 1
                work["depth"] = max(work.get("depth", 0), len(stack))
            before, outer[0] = outer[0], name
            if own:
                stack.append(name)
            try:
                return plain(vm, name, args)
            finally:
                outer[0] = before
                if own:
                    stack.pop()
                if begins:
                    inside[0] = False

        with patch.object(Runtime, "_apply", apply):
            output = case.run_drag(angles, end)
        return output, work, case.trail[:]

    def test_the_check_reads_all_and_its_cost_is_independent_of_the_rows(self):
        def play(case):
            case.cam_rows = rows
            case.follower_rows = 34
            case.open_drawing()
            # The first CMOVE after reopening, the next one, and one after a commit.
            return [self.watch(case, *x) for x in (((.05,), "ESC"), ((.05, .1), "ESC"), ((.05,), "CLICK"), ((.1,), "ESC"))]

        cost, depth = {}, {}
        for rows in (34, 50):
            old, new = (self.one(kind, play) for kind in (self.old, self.new))
            self.assertEqual([x[0] for x in new], [x[0] for x in old])
            self.assertEqual([x[2] for x in new], [x[2] for x in old], "the same outside calls in the same order")
            self.assertEqual([x[0][0] for x in new], ["NO_APPLY", "NO_APPLY", "DRAG_COMMITTED", "NO_APPLY"])
            escaped = [(a[1], b[1]) for a, b in zip(old, new) if a[0][0] == "NO_APPLY"]
            for drag, pair in enumerate(escaped, 1):
                with self.subTest(rows=rows, drag=drag):
                    for work in pair:
                        self.assertEqual({k: work.get(k) for k in self.READS}, self.READS)
                    # Only the first CMOVE after reopening has no type table yet. The
                    # solids always have theirs from the start of the command.
                    self.assertEqual([[x.get(k, 0) for k in ("ledger table", "solid table")] for x in pair],
                                     [[0, 0], [1 if drag == 1 else 0, 0]])
            self.assertEqual([old[2][1], new[2][1]], [{}, {}], "a commit has no such check")
            cost[rows] = [[x["calls"] for x in pair] for pair in escaped]
            depth[rows] = [[x["depth"] for x in pair] for pair in escaped]
        for drag in range(3):
            with self.subTest(drag=drag+1):
                (old_small, small), (old_large, large) = cost[34][drag], cost[50][drag]
                self.assertGreater(old_large, old_small, "R19I walked every row")
                self.assertEqual(large, small, "R19J does not")
                self.assertLess(4*small, old_small)
                self.assertEqual(depth[50][drag][1], depth[34][drag][1])
                self.assertLess(depth[34][drag][1], depth[34][drag][0])

    def test_c3dresult_shows_the_wait_after_esc_and_after_a_refusal(self):
        def play(case):
            case.cam_rows = 34
            case.open_drawing()
            clock = [0.]

            def getvar(name, plain=case.g["getvar"]):
                if name != "MILLISECS":
                    return plain(name)
                clock[0] += 5.
                return clock[0]
            case.g["getvar"] = getvar
            seen = []

            def add(angles, end="CLICK"):
                status = case.run_drag((case.pose()[0],) if angles is None else angles, end)[0]
                rows = case.g["*c3d-if-profile*"]
                names = [str(x[0] if isinstance(x, list) else x.car) for x in rows or []]
                work = {str(x[0]): x[1:] for x in (case.field(rows, "cancel-io") if rows else None) or []
                        if isinstance(x, list)}
                seen.append((status, [x for x in names if x.startswith("cancel-")],
                             {k: case.field(rows, k) for k in self.FIELDS[:2]},
                             {k: case.field(x, "calls") for k, x in work.items()},
                             case.field(work["guard"], "ms") if "guard" in work else None,
                             "drive-start-ms" in names, [x for x in self.LEFT if case.g.get(x)]))

            add((.05,), "ESC")                                   # Esc after a frame.
            add((), "ESC")                                       # Esc before the first frame.
            edits = CancelChangeTests.edits()
            case.edit, case.after = edits["solid text"], "confirm 1"
            add((.05,))                                          # The check after the click refuses.
            case.edit = None
            call = case.g["c3d_jog_start_25"]
            case.g["c3d_jog_start_25"] = lambda *args: [call(*args), ["HOLD", "REFUSED"]][1]
            add((.05,))                                          # The input does not start.
            case.g["c3d_jog_start_25"] = call
            case.edit, case.after = edits["ledger value"], "close 1"
            add((.05,))                                          # The commit refuses before it writes.
            case.edit = None
            add((.05,))
            add(None)                                            # A click that moved nothing.
            add((.1,), "ESC")
            return seen

        new, old = self.one(self.new, play), self.one(self.old, play)
        self.assertEqual([x[0] for x in new], ["NO_APPLY", "NO_APPLY", "RECOVERY_BLOCKED", "NO_APPLY",
                                               "RECOVERY_BLOCKED", "DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])
        self.assertEqual([x[0] for x in old], [x[0] for x in new])
        self.assertEqual([x[1] for x in old], [[]]*8, "R19I has no such fields")
        for i, (status, names, ms, io, guard, driven, left) in enumerate(new):
            with self.subTest(command=i+1, status=status):
                self.assertEqual(left, [])
                if status in ("DRAG_COMMITTED", "NO_CHANGE"):
                    self.assertEqual((names, io), ([], {}))
                    continue
                started = i != 3
                self.assertEqual(names, self.FIELDS if started else self.FIELDS[1:])
                self.assertEqual(driven, started)
                self.assertGreater(ms["cancel-check-ms"], 0)
                if started:
                    self.assertGreater(ms["cancel-total-ms"], ms["cancel-check-ms"])
                if status == "RECOVERY_BLOCKED":    # The changed solid or ledger ends the check inside the guard.
                    self.assertEqual((io["ledger-read"], io.get("all-bodies")), (1, 1 if i == 2 else None))
                    continue
                self.assertEqual(io, {"guard": 1, "all-bodies": 1, "block-types": 1, "compare": io["compare"],
                                      "ledger-read": 1})
                self.assertGreater(ms["cancel-check-ms"], guard)

    def test_esc_without_a_frame_and_with_a_roller(self):
        def play(case):
            case.open_drawing(light=True, roller=True)
            # The roller of the double follows its INSERT, as the solid does.
            case.g["c3d_ci22_cylinder_13"] = lambda path: \
                ["CYLINDER", [0., case.pose()[1], 0.], [0., case.pose()[1], 10.], 3.] if path == "3B/3A" else "UNPROVEN"
            out = [case.state()]
            for angles, end in (((), "ESC"), ((-.05,), "ESC"), ((-.05,), "CLICK"), ((-.1,), "ESC")):
                out += [case.run_drag(angles, end), case.trail[:], case.state()]
            return out

        start, none, _, a, first, _, b, done, _, c, again, _, d = self.both(play)
        self.assertEqual([x[0] for x in (none, first, done, again)], ["NO_APPLY", "NO_APPLY", "DRAG_COMMITTED", "NO_APPLY"])
        self.assertEqual((a, b, d), (start, start, c))
        self.assertNotEqual(c, start)


def load_tests(loader, tests, pattern):
    # CancelDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    cases = (CancelDrawing, SameResultTests, GapTests, FailedStartTests, OrbitTests, InterruptTests, WorkTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    tables = (CommitChangeTests, ClickChangeTests, CancelChangeTests)
    if os.environ.get("RUN_ALL"):
        suite.addTests(loader.loadTestsFromTestCase(table) for table in tables)
        return suite
    suite.addTest(ClickChangeTests("test_the_next_drag_after_a_refusal"))
    for table in tables:
        suite.addTests(table(steady._case(*pair)) for pair in table.SELECTED)
    for table in tables[1:]:
        suite.addTests(table(steady._case("orbit " + step, name)) for step, name in table.SELECTED_ORBIT)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
