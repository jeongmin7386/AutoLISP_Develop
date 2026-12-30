"""R19O and R19P on the same complete drawing, from the click that confirms to the end of the Undo group.

R19O reads the drawing in full eleven times there, R19P seven times. What it leaves out are guards that another full
one follows before the commit writes anything. So each change of the drawing is refused as before, with the same
status and the same drawing. If it was one of these guards that met the change, the next full one does it now, and
C3DRESULT names the part of the commit where that stands. Two reads of the stored record alone are left out as well.
"""
from collections import Counter
import os
from unittest import TestSuite
from unittest.mock import patch

import cells
import test_profile_cancel_drawing as canceling
import test_profile_click_drawing as clicking
import test_profile_first_drawing as first
import test_profile_start_drawing as opening
import test_profile_steady_drawing as steady
import test_profile_typed_drawing as typed
from lisp import Runtime, Sym, cons
from onlean import OnLeanCore
from test_profile_quick import exact

TYPES = ("ledger type", "ledger code type")


def told(output, reason):
    """The answer of a command with another REASON, which stands in C3DRESULT as well."""
    name, field = ("Sym", "reason"), [i for i, x in enumerate(output[2]) if x[:2] == ("pair", ("Sym", "reason"))]
    if [output[2][i] for i in field] != [("pair", name, ("str", output[1]))]:
        raise AssertionError("C3DRESULT has no such reason")
    fields = [("pair", name, ("str", reason)) if i in field else x for i, x in enumerate(output[2])]
    return (output[0], reason, type(output[2])(fields), *output[3:])


class LeanDrawing(OnLeanCore, steady.Drawing):
    pass


class LeanDriving(clicking.Driving, LeanDrawing):
    pass


class LeanOpening(opening.Opening, LeanDrawing):
    new_fields = True


class Pairs:
    old, new = typed.TypedDrawing, LeanDrawing


class Drives:
    old, new = typed.TypedDriving, LeanDriving


class Openings:
    old, new = typed.TypedOpening, LeanOpening


class SameResultTests(Pairs, steady.SameResultTests):
    pass


class GapTests(Pairs, steady.DrawingPair):
    """Which guards of a commit read the drawing, and what is written between them."""
    watch = steady.GapTests.watch
    # NONE: the guard checks document, settings and Undo state, and reads nothing.
    ORDER = ("full none full none BEGIN none none none none full entity full entity full none none record "
             "none full none END full").split()
    BEFORE = ("full full full none BEGIN full none none none full entity full entity full none none record "
              "full full none END full").split()
    COUNTS = {"guard": (10, 7), "guard-same": (7, 10), "all-bodies": (10, 7), "block-types": (10, 7),
              "ledger-read": (14, 9), "compare": (37, 26), "decode": (1, 1), "decode-same": (None, 1),
              "record-types": (2, 2), "encode-same": (2, 2), "scan": (2, 2), "prism": (1, 1), "pack": (1, 1),
              "ledger-write": (1, 1)}

    @staticmethod
    def order(guards, gaps):
        out, undo = [], iter(("BEGIN", "END"))
        for gap, guard in zip(gaps, [*guards, None]):
            out += [next(undo) if x == "command-s" else {"entmod": "entity", "vla-setxrecorddata": "record"}[x]
                    for x in gap if x in ("command-s", "entmod", "vla-setxrecorddata")]
            out += [{"kept": "none"}.get(guard, guard)] if guard else []
        return out

    def test_every_write_stands_between_two_full_reads(self):
        def play(case):
            case.follower_rows = 34    # Long rows are the timed ones, as in a real solid.
            case.open_drawing()
            return [(*self.watch(case, x), case.calls()) for x in ((.05,), (-.04,))]

        for (before, old_guards, old_gaps, was), (output, guards, gaps, calls) in zip(
                *(self.one(kind, play) for kind in (self.old, self.new)), strict=True):
            self.assertEqual((output, output[0]), (before, "DRAG_COMMITTED"))
            self.assertEqual((self.order(old_guards, old_gaps), self.order(guards, gaps)), (self.BEFORE, self.ORDER))
            self.assertEqual(calls.pop("track"), was.pop("track"), "the contact depends on the way of the drag")
            self.assertEqual({k: (was.get(k), calls.get(k)) for k in {**was, **calls}}, self.COUNTS)
            # All other calls to AutoCAD and the DLLs stay, in their order. Two reads of the record are gone, each
            # with its comparison and the clock around both.
            calls, before = ([x for gap in side for x in gap] for side in (gaps, old_gaps))
            gone = {"namedobjdict": 4, "entget": 4, "getvar": 8}
            self.assertEqual((Counter(before) - Counter(calls), Counter(calls) - Counter(before)), (gone, {}))
            self.assertEqual([x for x in calls if x not in gone], [x for x in before if x not in gone])

    def test_these_guards_read_as_soon_as_something_else_was_written(self):
        """A block whose place had to be corrected by the commit itself is another object in its context."""
        def play(case):
            case.open_drawing()
            plain, done = Runtime._apply, []

            def apply(vm, name, given):
                out = plain(vm, name, given)
                if name == "c3d-g6b-begin" and not done:
                    done.append(name)
                    context = vm.globals["*c3d-g6b-context*"]
                    bodies = cells.deep(vm.call("c3d-get", Sym("bodies"), context))
                    vm.globals["*c3d-g6b-context*"] = vm.call("c3d-put", Sym("bodies"), bodies, context)
                return out
            with patch.object(Runtime, "_apply", apply):
                return self.watch(case)

        output, guards, gaps = self.one(self.new, play)
        self.assertEqual(output[0], "DRAG_COMMITTED")
        self.assertEqual(self.order(guards, gaps)[4:7], ["BEGIN", "full", "none"])


class ClickTests(Drives, steady.DrawingPair):
    def reads(self, case, angles=(.05,), end="CLICK"):
        """The reads of the ledger and of all solids behind the click, and the work that follows the rows."""
        count, plain, after = Counter(), Runtime._apply, []

        def apply(vm, name, given):
            if name == "c3d-pv-confirm":
                after.append(name)
            if after and isinstance(name, str) and name in ("c3d-g6b-raw", "c3d-g6b-all-bodies", "c3d-r19i-check"):
                count[str(name)] += 1
            return plain(vm, name, given)
        with patch.object(Runtime, "_apply", apply):
            output = case.run_drag(angles, end)
        return output, count

    def test_the_click_reads_nothing_and_the_commit_begins_with_a_full_read(self):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            out = []
            for angles, case.turns in (((.05, .1), ()), ((.12,), (3,)), (None, ()), ((.05, .1), (2, 4))):
                output, count = self.reads(case, angles or (case.pose()[0],))
                out.append((output, count, case.trail[:], case.state(),
                            case.field(case.g["*c3d-jm-diagnostic*"], "orbit-count")))
            return out

        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        self.assertEqual([x[0][0] for x in new], ["DRAG_COMMITTED"]*2 + ["NO_CHANGE", "DRAG_COMMITTED"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            with self.subTest(drag=i+1):
                self.assertEqual((b[0], b[3], b[4]), (a[0], a[3], a[4]), "the answer, the drawing and the orbits")
                full, was = b[1]["c3d-g6b-all-bodies"], a[1]["c3d-g6b-all-bodies"]
                self.assertEqual((was, full), (11, 7) if i != 2 else (3, 2))
                self.assertEqual((a[1]["c3d-r19i-check"], b[1]["c3d-r19i-check"]), (1, 0))
                # Between the click and the closed input R19O asked for the blocks, as part of a full read.
                at = lambda trail: trail[trail.index("confirm 1")+1:trail.index("close 1")]
                self.assertEqual(([x.split()[0] for x in at(a[2])], at(b[2])), (["blocktypes"], []))
                # Everything up to the click, with the check after each orbit, is the same.
                self.assertEqual(b[2][:b[2].index("confirm 1")], a[2][:a[2].index("confirm 1")])
                orbits = [j for j, x in enumerate(b[2]) if x.startswith("orbit")]
                self.assertEqual(len(orbits), (0, 1, 0, 2)[i])
                self.assertTrue(all(b[2][j+1].startswith("blocktypes") for j in orbits))

    def test_an_input_that_does_not_close_is_no_commit(self):
        """The click has no check of its own any more. The drawing is still read before CMOVE reports its end."""
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before, close = case.state(), case.g["c3d_jog_end_25"]
            case.g["c3d_jog_end_25"] = lambda token: ["BUSY", token]
            output, count = self.reads(case)
            case.g["c3d_jog_end_25"] = close
            return output, count, case.state() == before

        (old, was, _), (new, count, unchanged) = (self.one(kind, play) for kind in (self.old, self.new))
        self.assertEqual(new, old)
        self.assertNotIn(new[0], ("DRAG_COMMITTED", "NO_CHANGE"))
        self.assertEqual((new[3], new[4], unchanged), ([], [], True))
        self.assertEqual((was["c3d-g6b-all-bodies"], count["c3d-g6b-all-bodies"]), (2, 1))

    def test_c3dresult(self):
        def play(case):
            case.open_drawing()
            seen = []
            for angles, end in (((.05,), "CLICK"), (None, "CLICK"), ((.1,), "ESC"), ((.1,), "CLICK")):
                status = case.run_drag(angles or (case.pose()[0],), end)[0]
                rows = case.g["*c3d-if-profile*"]
                seen.append((status, [str(x[0] if isinstance(x, list) else x.car) for x in rows],
                             [str(x[0]) for x in case.field(rows, "commit-io") or [] if isinstance(x, list)],
                             case.field(rows, "click-total-ms"), case.field(rows, "commit-total-ms"),
                             [x for x in clicking.WorkTests.LEFT + ("*r19p-own*", "*r19p-ahead*", "*r19p-marks*")
                              if case.g.get(x)]))
            return seen

        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        self.assertEqual([x[0] for x in new], ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY", "DRAG_COMMITTED"])
        for (status, names, work, *_), (_, now, done, total, commit, left) in zip(old, new, strict=True):
            with self.subTest(status):
                self.assertEqual(now, [x for x in names if x not in ("click-check-ms", "click-io")])
                self.assertEqual("click-total-ms" in now, status != "NO_APPLY")
                self.assertEqual(set(done) - set(work), {"decode-same"} if status == "DRAG_COMMITTED" else set())
                self.assertLessEqual(set(work), set(done))
                self.assertEqual(left, [])
                if total is not None:
                    self.assertGreaterEqual(total, commit)


class CommitChangeTests(Pairs, opening.CommitChangeTests):
    """A change that becomes visible during one outside call of the commit and stays."""
    SELECTED = (("scan 1", "ledger type"), ("scan 1", "solid text"), ("scan 2", "ledger value"),
                ("undo begin 1", "ledger value"), ("undo begin 1", "ledger code type"), ("undo begin 1", "owner handle"),
                ("entmod 1", "solid text"), ("entmod 2", "ledger value"), ("store 1", "ledger code type"),
                ("store 1", "integer as real"), ("undo end 1", "integer as real"), ("undo end 1", "ledger type"))
    # The guards of these calls are left out. The next full one stands in another part of the commit.
    NOW = {"scan": ("BIND_", "'check': BIND_"), "undo begin": ("'begin': BIND_", "'apply': BIND_")}

    def check(self, step, name):
        def play(case):
            case.cam_rows = 6
            case.open_drawing()
            before = case.state()
            case.edit, case.after = self.edits()[name], step
            output = case.run_drag()
            self.assertTrue(case.changed, "the change was never read")
            case.edit = None
            after = case.state()
            return output, after == before, after
        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        was, now = self.NOW.get(step.rpartition(" ")[0], ("", ""))
        if name in TYPES:
            # Types only: neither release compares them with the source again. See R19G.
            was = now
        elif was:
            self.assertRegex(old[0][1], "^" + was)
        self.assertEqual(new[0], told(old[0], old[0][1].replace(was, now, 1)), "all but the name of the part is the same")
        self.assertEqual(new[1:], old[1:], "the drawing")
        committed = new[0][0] == "DRAG_COMMITTED"
        self.assertEqual(committed, step == "undo end 1" and name in TYPES, "as approved for R19G")
        if not committed:
            self.assertEqual(new[0][0], "RECOVERY_BLOCKED")
        if step in self.STEPS[:3] and name not in TYPES:
            self.assertFalse([x for x in new[0][5] if x.startswith("entmod")])


class ClickChangeTests(Drives, clicking.ClickChangeTests):
    """A change between the last check of the start and the first read of the commit."""
    SELECTED = (("confirm 1", "ledger type"), ("confirm 1", "ledger value"), ("confirm 1", "integer as real"),
                ("confirm 1", "solid text"), ("blocktypes 5", "ledger type"), ("blocktypes 5", "block row"),
                ("close 1", "ledger code type"), ("close 1", "owner handle"))
    SELECTED_ORBIT = (("orbit 1", "ledger type"), ("orbit 1", "integer as real"), ("scan 2", "ledger value"),
                      ("blocktypes 6", "ledger code type"), ("blocktypes 6", "solid text"))
    # The question for the blocks inside the first full read of the commit. In R19O the check after the click asked before.
    FIRST = {typed.TypedDriving: "blocktypes 7", LeanDriving: "blocktypes 6"}

    def check(self, step, name, turns=(), again=False):
        inside = not turns and step == self.FIRST[self.new]

        def play(step):
            def run(case):
                case.cam_rows = 6
                case.open_drawing()
                before, case.turns = case.state(), turns
                case.edit, case.after = self.edits()[name], step
                output = case.run_drag()
                self.assertTrue(case.changed, "the change was never read")
                case.edit = None
                return output, case.trail[:], case.state() == before, case.run_drag((.1,))[0] if again else None
            return run

        old, new = (self.one(kind, play(self.FIRST[kind] if inside else step)) for kind in (self.old, self.new))
        self.assertEqual(old[0][0], "RECOVERY_BLOCKED")
        # Types are proved by the first full read and by the first look at the new record, as the user approved for
        # R19G. In both releases only that look meets another type that shows up inside this full read. AutoCAD fixes
        # the types by the group code. Those of this drawing double do not follow what is written.
        self.assertEqual((old[0][3], old[0][4], old[2]),
                         (["34", "3B", "record"], ["_BEGIN"], False) if inside and name in TYPES else ([], [], True))
        # Everything up to the click is the same.
        first = [x[1][:x[1].index("confirm 1")] if "confirm 1" in x[1] else x[1] for x in (old, new)]
        self.assertEqual(first[1], first[0])
        self.assertEqual("confirm 1" in new[1], "confirm 1" in old[1])
        # Another value of the ledger is met by the next guard. That one is left out behind the interference check.
        answer = told(old[0], "'check': " + old[0][1]) if inside and name == "ledger value" else old[0]
        self.assertEqual((new[0], new[2:]), (answer, old[2:]), "the answer with all fields, the drawing, the next CMOVE")
        self.assertEqual(new[3], "DRAG_COMMITTED" if again else None)


for _step in ClickChangeTests.STEPS:
    for _name in ClickChangeTests.edits():
        setattr(ClickChangeTests, steady._case(_step, _name),
                lambda self, step=_step, name=_name: self.check(step, name))


class CancelChangeTests(Drives, first.CancelChangeTests):
    pass


class StartChangeTests(Openings, first.StartChangeTests):
    """The start is that of R19O, also on the record that a commit of R19P left in memory."""


class InsideGuardTests(steady.DrawingPair):
    """The ledger changes inside a full read, behind its own look at the ledger. The next read meets it."""
    # The full read, what was written by the time of the refusal, and where that stands.
    TABLE = ((1, [], "'check': BIND_LEDGER_CHANGED"), (2, [], "'apply': BIND_LEDGER_CHANGED"),
             (3, ["34"], "'apply': BIND_LEDGER_CHANGED"), (4, ["34", "3B"], "'verify': BIND_LEDGER_CHANGED"),
             (5, ["34", "3B"], "'publish': NATIVE_LEDGER_WRITE_FAILED"),
             (6, ["34", "3B", "record"], "'publish': BIND_LEDGER_CHANGED"))

    def test_the_next_read_refuses_it(self):
        def play(count):
            def run(case):
                case.cam_rows = 6
                case.open_drawing()
                case.hook("c3d_jog_blocktypes_25", lambda *_: "blocktypes")
                case.edit, case.after = steady.OutsideChangeTests.edits()["ledger value"], f"blocktypes {count}"
                return case.run_drag(), case.changed
            return run

        for count, writes, reason in self.TABLE:
            with self.subTest(read=count):
                output, changed = self.one(LeanDrawing, play(count))
                self.assertTrue(changed)
                self.assertEqual((output[0], output[1], output[3]), ("RECOVERY_BLOCKED", reason, writes))
        # Nobody looks behind the last read. The next CMOVE does, as before.
        output, changed = self.one(LeanDrawing, play(7))
        self.assertEqual((output[0], changed), ("DRAG_COMMITTED", None))


class LedgerReadTests(Pairs, steady.DrawingPair):
    """Another stored value from the n-th read of the record on. No commit writes over it."""
    READS = 15, 10

    def test_from_every_read_on(self):
        def play(count):
            def run(case):
                case.cam_rows = 6
                case.open_drawing()
                reads, tried, read, store = [0], [], case.g["entget"], case.g["vla-setxrecorddata"]

                def entget(name, *apps):
                    rows = read(name, *apps)
                    if case.closed and str(name) == "record" and rows:
                        reads[0] += 1
                        if reads[0] >= count and not tried:
                            return [*rows[:-1], cons(90, 1)]
                    return rows

                def write(*given):
                    tried.append(reads[0])
                    return store(*given)
                case.g.update({"entget": entget, "vla-setxrecorddata": write})
                return case.run_drag(), tried, reads[0]
            return run

        for kind, last, whole in ((self.old, 10, self.READS[0]), (self.new, 6, self.READS[1])):
            output, tried, reads = self.one(kind, play(1000))
            self.assertEqual((output[0], tried, reads), ("DRAG_COMMITTED", [last], whole))
            for count in range(1, last+1) if kind is self.new or os.environ.get("RUN_ALL") else (last,):
                with self.subTest(kind.__name__, read=count):
                    output, tried, _ = self.one(kind, play(count))
                    self.assertEqual((output[0], tried), ("RECOVERY_BLOCKED", []))
                    self.assertNotIn("record", output[3])


class FailedWriteTests(Pairs, steady.DrawingPair):
    def test_recovery_reads_everything_as_before(self):
        """A refused second entity write rolls back. From there on both releases do the same."""
        def play(case):
            case.open_drawing()
            before, plain, calls = case.state(), case.g["entmod"], []

            def entmod(data):
                calls.append(1)
                return None if len(calls) == 2 else plain(data)
            case.g["entmod"] = entmod
            output, guards, gaps = steady.GapTests.watch(self, case)
            return output, guards, gaps, case.state() == before

        old, new = (self.one(kind, play) for kind in (self.old, self.new))
        self.assertEqual((new[0], new[3]), (old[0], True))
        self.assertEqual(new[0][0], "DRAG_ROLLED_BACK")
        failed = 10
        self.assertEqual((new[1][failed:], new[2][failed:]), (old[1][failed:], old[2][failed:]))
        self.assertEqual(set(new[1][failed:]), {"full"}, "a recovery guard was left out")
        self.assertEqual([i+1 for i, kind in enumerate(new[1]) if kind == "kept"], [2, 4, 5, 6, 7, 8])


class OwnRecordTests(steady.DrawingPair):
    """The value and the types that a commit goes on with, against a complete decoding of what it has stored."""
    def test_four_commits_in_a_row(self):
        def play(case):
            case.follower_rows = 34
            case.open_drawing(light=True)
            seen, plain, out = [], Runtime._apply, []

            def apply(vm, name, given):
                done = plain(vm, name, given)
                if name == "c3d-r19p-own":
                    value, payload = given
                    cached = [row[1] for row in vm._eval(Sym("*r19c-io-cache*")) or [] if row[0] is payload]
                    seen.append((vm._eval(Sym("*r19p-own*")) is value, exact(cached),
                                 exact([vm.call("c3d-r19c-row-types", cells.deep(payload))])))
                return done

            for angles in ((.05, .1), (-.04,), (.02,), (.15,)):
                with patch.object(Runtime, "_apply", apply):
                    status = case.run_drag(angles)[0]
                _, raw, value = case.g["*c3d-g6b-unpack-cache*"]
                rows = case.record_rows()
                stored = case.call("c3d-g6n-unpack", cells.deep(case.call("c3d-g6n-payload", cells.deep(rows))))
                out.append((status, exact(raw) == exact(rows), exact(value) == exact(stored),
                            exact(case.call("c3d-g6n-payload", raw)) == exact(case.call("c3d-g6n-pack", cells.deep(value))),
                            case.calls().get("decode-same")))
            return seen, out

        seen, out = self.one(LeanDrawing, play)
        self.assertEqual(out, [("DRAG_COMMITTED", True, True, True, 1)]*4)
        self.assertEqual(len(seen), 4)
        for own, cached, types in seen:
            self.assertTrue(own)
            self.assertTrue(cached == types, "the types of the stored rows")

    def test_the_work_does_not_follow_the_length_of_the_solids(self):
        """From the second commit on. The first one of a session decodes each definition once."""
        def play(case):
            case.cam_rows = case.follower_rows = rows
            case.open_drawing()
            work, plain, outer = [], Runtime._apply, [None]

            def apply(vm, name, given):
                if case.closed and isinstance(name, str) and (name in vm.functions or outer[0] not in ("mapcar", "vl-every")):
                    work[-1] += 1
                before, outer[0] = outer[0], name
                try:
                    return plain(vm, name, given)
                finally:
                    outer[0] = before
            for angles in ((.05,), (-.04,), (.02,)):
                work.append(0)
                with patch.object(Runtime, "_apply", apply):
                    self.assertEqual(case.run_drag(angles)[0], "DRAG_COMMITTED")
            return work, len(case.record_rows())

        cost = {}
        for rows in (34, 64):
            cost[rows] = [self.one(kind, play) for kind in (typed.TypedDrawing, LeanDrawing)]
        (old, short), (new, _) = cost[34]
        (old_long, long), (new_long, _) = cost[64]
        self.assertGreater(long, short+100)
        self.assertEqual(new_long[1:], new[1:])
        self.assertTrue(all(b > a+long-short for a, b in zip(old, old_long)), "R19O decoded every row of the record")
        self.assertTrue(all(b < a for a, b in zip(old[1:], new[1:])))


class UndoTests(Pairs, first.UndoTests):
    """The steps of the guide, with U and REDO, give the answers and the drawings of R19O."""


def load_tests(loader, tests, pattern):
    # LeanDrawing itself holds the four C3DPROFILEPREP cases of the full drawing.
    everything = bool(os.environ.get("RUN_ALL"))
    cases = (LeanDrawing, SameResultTests, GapTests, ClickTests, InsideGuardTests, LedgerReadTests, FailedWriteTests,
             OwnRecordTests, UndoTests)
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in cases)
    tables = (StartChangeTests, CommitChangeTests, ClickChangeTests, CancelChangeTests)
    if everything:
        suite.addTests(loader.loadTestsFromTestCase(table) for table in tables)
        return suite
    for table in tables:
        suite.addTests(table(steady._case(*pair)) for pair in table.SELECTED)
    suite.addTest(ClickChangeTests("test_the_next_drag_after_a_refusal"))
    for table in tables[2:]:
        suite.addTests(table(steady._case("orbit " + step, name)) for step, name in table.SELECTED_ORBIT)
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
