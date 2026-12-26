"""R19H and R19I on the same complete drawing, from the CMOVE command to the commit.

After the accepted click, and after every orbit, both releases read the ledger
and all solids once more and compare them with every type. R19I only does it
with the comparison of a commit. So there is no approved difference here: each
change of the drawing is refused by both releases at the same place, with the
same words, and nothing is written.
"""
import os
from unittest import TestSuite
from unittest.mock import patch

import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
from lisp import Runtime, Sym, cons
from onclick import OnClickCore


class ClickDrawing(OnClickCore, steady.Drawing):
    pass


class Pairs:
    old, new = opening.StartDrawing, ClickDrawing


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(steady.GapTests):
    """The commit keeps the seven approved places and all counts of R19H."""
    new = ClickDrawing
    counts = opening.GapTests.counts


class CommitChangeTests(Pairs, opening.CommitChangeTests):
    """The type tables and solid rows that the commit goes on with hide no change."""


class Driving(opening.Opening):
    """Numbers the outside calls up to the commit and can turn the view while dragging."""
    CALLS = {**opening.Opening.CALLS, "c3d_jog_orbit_25": "orbit", "c3d_pv_confirm_25": "confirm",
             "c3d_jog_end_25": "close"}
    new_fields = True
    turns = ()    # The view is turned directly before these events of the drag.

    def native(self):
        super().native()
        self.angle = 0.
        self.g.update({"c3d-m6c-view": self.camera, "c3d_jog_orbit_25": lambda token, step: ["ORBIT_VIEW", token, step]})

    def camera(self):
        return [cons("CVPORT", 2), cons("PERSPECTIVE", 0), ["VIEWDIR", 0., self.angle, 1.], cons("VIEWSIZE", 40.),
                ["UCSORG", 0., 0., 0.], ["UCSXDIR", 1., 0., 0.], ["UCSYDIR", 0., 1., 0.]]

    def command(self, name, *args):
        if name == "c3d-ik-core" and self.turns:
            plain, events, number = self.g["c3d_jog_poll_25"], [], [0]

            def poll(*values):
                if events:
                    return events.pop(0)
                event = plain(*values)
                number[0] += 1
                if number[0] not in self.turns:
                    return event
                self.angle += 1.
                events.extend((["REBASE", "tok", event[2]+.2, self.picked(), 0], event))
                return ["PAUSE", "tok", event[2]+.1, "ORBIT"]
            self.g["c3d_jog_poll_25"] = poll
        return super().command(name, *args)


class PreviousDriving(Driving, opening.StartDrawing):
    pass


class ClickDriving(Driving, ClickDrawing):
    pass


class ClickChangeTests(steady.DrawingPair):
    """A change that becomes visible during one outside call between the last
    check of the start and the first read of the commit.

    One test per step and kind of change. load_tests runs SELECTED; a named
    test, or RUN_ALL=1, reaches the complete table.
    """
    old, new = PreviousDriving, ClickDriving
    # The check after the click makes the call "blocktypes 6". With an orbit that
    # one is the check of the orbit, and the click follows with "blocktypes 7".
    STEPS = ("blocktypes 5", "confirm 1", "blocktypes 6", "close 1")
    ORBIT = ("scan 2", "orbit 1", "blocktypes 6")
    SELECTED = (("confirm 1", "ledger type"), ("confirm 1", "ledger value"), ("confirm 1", "ledger code type"),
                ("confirm 1", "integer as real"), ("confirm 1", "solid text"), ("confirm 1", "block row"),
                ("blocktypes 5", "ledger type"), ("blocktypes 6", "ledger type"), ("blocktypes 6", "extra solid row"),
                ("close 1", "ledger type"), ("close 1", "integer as real"), ("close 1", "owner handle"))
    SELECTED_ORBIT = (("orbit 1", "ledger type"), ("orbit 1", "integer as real"), ("scan 2", "ledger value"),
                      ("blocktypes 6", "ledger code type"), ("blocktypes 6", "solid text"))
    edits = staticmethod(steady.OutsideChangeTests.edits)

    def check(self, step, name, turns=(), again=False):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before, case.turns = case.state(), turns
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            return output, case.trail[:], case.state() == before, case.run_drag((.1,))[0] if again else None

        # The outside calls of both releases agree as well, up to the refusal.
        output, seen, unchanged, later = self.both(play)
        self.assertNotEqual(output[0], "DRAG_COMMITTED")
        self.assertTrue(output[1])
        self.assertEqual((output[3], output[4], unchanged), ([], [], True))
        # A check asks for the block types after it has read the ledger and before it
        # reads the solids. So the last check of the start, or the one of an orbit,
        # refuses a changed solid itself; a changed ledger is met after the click.
        before_click = step == "blocktypes 5" or bool(turns)
        missed = step.startswith("blocktypes") and name.startswith("ledger")
        self.assertEqual(seen.count("confirm 1"), 0 if before_click and not missed else 1)
        # Nothing of the refused command stays: with the drawing as before, CMOVE works.
        self.assertEqual(later, "DRAG_COMMITTED" if again else None)

    def test_the_next_drag_after_a_refusal(self):
        self.check("confirm 1", "ledger type", again=True)


for _step in ClickChangeTests.STEPS:
    for _name in ClickChangeTests.edits():
        setattr(ClickChangeTests, steady._case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))
for _step in ClickChangeTests.ORBIT:
    for _name in ClickChangeTests.edits():
        setattr(ClickChangeTests, steady._case("orbit " + _step, _name),
                lambda self, step=_step, name=_name: self.check(step, name, (3,)))


class WorkTests(steady.DrawingPair):
    old, new = PreviousDriving, ClickDriving
    READS = {"c3d-g6b-guard": 1, "c3d-g6b-raw": 1, "c3d-g6b-all-bodies": 1}
    LEFT = ("*r19i-click*", "*r19i-check*", "*r19c-io-cache*", "*r19d-live*", "*r19b-io*", "*r19c-io*", "*r19e-still*")

    def watch(self, case, angles=(.05,), end="CLICK"):
        """Reads, tables of long lists and interpreted calls of each stage.

        MAPCAR and VL-EVERY apply a built-in function to a whole list in one step.
        """
        work, stage, plain, outer = {}, ["start"], Runtime._apply, [None]
        begins = {"c3d-jm-events-run": "drive", "c3d-orbit-resume": "orbit", "c3d-pv-confirm": "click",
                  "c3d-jm-close-active": "close", "c3d-r19c-commit": "commit"}

        def add(key):
            part = work.setdefault(stage[0], {})
            part[key] = part.get(key, 0) + 1

        def apply(vm, name, args):
            if not isinstance(name, str):
                return plain(vm, name, args)
            stage[0] = begins.get(name, stage[0])
            if name in vm.functions or outer[0] not in ("mapcar", "vl-every"):
                add("calls")
            if name in self.READS:
                add(str(name))
            if name == "c3d-r19c-row-types":
                add("ledger table" if len(args[0]) > 1000 else "solid table")
            inside, outer[0] = outer[0], name
            try:
                return plain(vm, name, args)
            finally:
                outer[0] = inside

        with patch.object(Runtime, "_apply", apply):
            output = case.run_drag(angles, end)
        return output, work

    def fields(self, case):
        rows = case.g["*c3d-if-profile*"]
        names = [str(x[0] if isinstance(x, list) else x.car) for x in rows]
        value = {k: case.field(rows, k) for k in ("click-total-ms", "click-check-ms", "commit-total-ms")}
        work = {str(x[0]): x[1:] for x in case.field(rows, "click-io") or [] if isinstance(x, list)}
        io = {k: case.field(x, "calls") for k, x in work.items()}
        return [x for x in names if x.startswith("click-")], value, io, case.field(work["guard"], "ms") if work else None

    def test_the_check_reads_all_and_its_cost_is_independent_of_the_rows(self):
        def play(case):
            case.cam_rows = rows
            case.follower_rows = 34
            case.open_drawing()
            # An orbit just before the click of the second drag.
            return [(*self.watch(case, angles), case.calls(), case.trail[:])
                    for angles, case.turns in (((.05, .1), ()), ((.12,), (3,)))]

        cost = {}
        for rows in (34, 50):
            old, new = (self.one(kind, play) for kind in (self.old, self.new))
            for drag, (a, b) in enumerate(zip(old, new, strict=True), 1):
                with self.subTest(rows=rows, drag=drag):
                    self.assertEqual(b[0], a[0])
                    self.assertEqual(b[0][0], "DRAG_COMMITTED")
                    self.assertEqual(b[3], a[3], "the same outside calls in the same order")
                    self.assertEqual(b[2], a[2], "the same work inside the commit")
                    stages = ("start", "click", "commit") + ("orbit",)*(drag == 2)
                    for stage in stages:
                        self.assertEqual({k: b[1][stage].get(k) for k in self.READS},
                                         {k: a[1][stage].get(k) for k in self.READS})
                        if stage in ("click", "orbit"):
                            self.assertEqual({k: b[1][stage].get(k) for k in self.READS}, self.READS)
                    # One table for the record in use, one for the record written.
                    # The first CMOVE after reopening has no earlier record to compare
                    # with, so the check after the click makes the first of the two.
                    tables = lambda x, key: [x[1].get(stage, {}).get(key, 0) for stage in ("start", "orbit", "click", "commit")]
                    self.assertEqual((tables(a, "ledger table"), tables(b, "ledger table")),
                                     ([1, 0, 0, 2], [1, 0, 1 if drag == 1 else 0, 1]))
                    self.assertEqual((tables(a, "solid table"), tables(b, "solid table")), ([4, 0, 0, 4], [4, 0, 0, 0]))
            cost[rows] = [[x[1][1][stage]["calls"] for stage in ("click", "orbit")] for x in (old, new)]
        for i, stage in enumerate(("click", "orbit")):
            with self.subTest(stage):
                self.assertGreater(cost[50][0][i], cost[34][0][i], "R19H walked every row")
                self.assertEqual(cost[50][1][i], cost[34][1][i], "R19I does not")
                self.assertLess(5*cost[34][1][i], cost[34][0][i])

    def test_c3dresult_shows_the_wait_after_the_click(self):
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
            for angles, end in (((.05,), "CLICK"), (None, "CLICK"), ((.1,), "ESC"), ((.1,), "CLICK")):
                status = case.run_drag(angles or (case.pose()[0],), end)[0]
                seen.append((status, *self.fields(case), [x for x in self.LEFT if case.g.get(x)]))
            return seen

        drag, still, escaped, again = self.one(self.new, play)
        self.assertEqual([x[0] for x in (drag, still, escaped, again)],
                         ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "DRAG_COMMITTED"])
        for status, names, ms, io, guard, left in (drag, still, again):
            self.assertEqual(names, ["click-total-ms", "click-check-ms", "click-io"], status)
            self.assertEqual(io, {"guard": 1, "all-bodies": 1, "block-types": 1, "compare": io["compare"], "ledger-read": 1})
            self.assertGreater(ms["click-check-ms"], guard)
            self.assertGreater(ms["click-total-ms"], ms["click-check-ms"] + ms["commit-total-ms"])
            self.assertEqual(left, [])
        self.assertEqual((escaped[1], *escaped[3:]), ([], {}, None, []))
        previous = self.one(self.old, play)
        self.assertEqual([x[0] for x in previous], [x[0] for x in (drag, still, escaped, again)])
        self.assertEqual([x[1] for x in previous], [[]]*4, "R19H has no such fields")


class OrbitTests(steady.DrawingPair):
    old, new = PreviousDriving, ClickDriving

    def test_drags_with_one_and_two_orbits(self):
        def play(case):
            case.cam_rows = 34
            case.open_drawing()
            out = []
            for case.turns, angles, end in (((3,), (.05, .1), "CLICK"), ((2, 4), (.12, .15), "CLICK"), ((3,), (.1, .05), "ESC")):
                out += [case.run_drag(angles, end), case.trail[:], case.calls() if end == "CLICK" else None,
                        case.field(case.g["*c3d-jm-diagnostic*"], "orbit-count"), case.state()]
            return out

        out = self.both(play)
        self.assertEqual([x[0] for x in out[0::5]], ["DRAG_COMMITTED", "DRAG_COMMITTED", "NO_APPLY"])
        self.assertEqual([x.count("orbit 1") + x.count("orbit 2") for x in out[1::5]], [1, 2, 1])
        self.assertEqual(out[3::5], [1, 2, 1])
        self.assertEqual(out[14], out[9], "Esc leaves the committed pose")


def load_tests(loader, tests, pattern):
    # ClickDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    cases = (ClickDrawing, SameResultTests, GapTests, WorkTests, OrbitTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    if os.environ.get("RUN_ALL"):
        suite.addTests(loader.loadTestsFromTestCase(table) for table in (CommitChangeTests, ClickChangeTests))
        return suite
    suite.addTests(CommitChangeTests(steady._case(*pair)) for pair in CommitChangeTests.SELECTED)
    suite.addTest(ClickChangeTests("test_the_next_drag_after_a_refusal"))
    suite.addTests(ClickChangeTests(steady._case(*pair)) for pair in ClickChangeTests.SELECTED)
    suite.addTests(ClickChangeTests(steady._case("orbit " + step, name)) for step, name in ClickChangeTests.SELECTED_ORBIT)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
