"""CMOVE after U, UNDO or REDO on complete drawings, R19K beside R19L.

AutoCAD puts the blocks and the ledger back, and the reactor of C3D marks its
session. The next CMOVE first matches the session with the drawing. R19L reads
as often as R19K for that and compares every value and type, but the record is
decoded once and no longer encoded three times. No earlier test ran this match.
"""
import os
from types import SimpleNamespace
from unittest import TestSuite
from unittest.mock import patch

import build_profile_first
import cells
import mechanism_drawing as drawings
import test_profile_every_drawing as mechanisms
import test_profile_steady_drawing as steady
from lisp import Runtime, Sym, TRUE, cons
from onfirst import first_core
from test_profile_quick import exact

OLD = drawings.NEW
NEW = SimpleNamespace(release=build_profile_first, core=staticmethod(first_core))
BLOCKED = "native U/UNDO/REDO/MREDO가 시작되어 메모리 DB 일치를 보장할 수 없습니다."


def kept(case):
    """What AutoCAD can put back: the changed INSERT rows and the ledger."""
    return dict(case.edited), list(case.record_rows())


def native(case, drawing, command="U"):
    """One command of AutoCAD: the reactor is told first, then the drawing goes back or forth."""
    case.g.setdefault("vl-string-left-trim", lambda characters, text: text.lstrip(characters))
    # The reactor hands a lambda expression over, which the drawing of the profile cam does not take.
    plain = case.g["vl-catch-all-apply"]
    case.g["vl-catch-all-apply"] = lambda fn, args: (
        plain(fn, args) if isinstance(fn, str) else case.vm._run(fn[1] or [], fn[2:], args or []))
    case.call("c3d-sync-command-start", "reactor", [command])
    case.g["vl-catch-all-apply"] = plain
    marked = case.field(case.g["*c3d-sync*"], "blocked")
    if marked != BLOCKED:
        raise AssertionError(f"the session is not marked: {marked}")
    case.edited.clear()
    case.edited.update(drawing[0])
    case.record_rows()[:] = drawing[1]


class Watch:
    """Work of one CMOVE, apart for the match with the drawing and the rest of the start."""
    NAMES = {"c3d-g6b-raw": "ledger", "c3d-g6b-all-bodies": "solids", "c3d-g6b-envelope-check": "check",
             "c3d-g6n-unpack": "decode", "c3d-g6n-pack": "encode", "c3d-r19l-exact": "exact"}
    SWITCHES = ("*r19h-fast*", "*r19b-io*", "*r19c-io*", "*r19e-still*", "*r19g-proved*", "*r19h-record*")

    def __init__(self, case):
        self.case, self.count, self.switches = case, {}, []
        self.match, self.proved, self.types = 0, 0, 0

    def value(self, name):
        frames = self.case.vm.frames
        found = next((f[Sym(name)] for f in reversed(frames) if name in f), self.case.g.get(name))
        return str(found) if isinstance(found, Sym) and found != TRUE else bool(found)

    def run(self, *args, **more):
        apply, stage = Runtime._apply, ["start"]

        def wrap(vm, name, args):
            text = name if isinstance(name, str) else ""
            if text == "c3d-jm-events-run":
                stage[0] = "drive"
            inside = text == "c3d-g6b-reconcile"
            if inside:
                self.match += 1
                self.switches.append([self.value(x) for x in self.SWITCHES])
            part = "match" if self.match and stage[0] == "start" and self.active else stage[0]
            if inside:
                self.active = True
                part = "match"
            if text in self.NAMES:
                key = part, self.NAMES[text]
                self.count[key] = self.count.get(key, 0) + 1
            if part == "match" and text == "c3d-r19g-proved-p" and self.value("*r19g-proved*"):
                self.proved += 1
            if part == "match" and text == "c3d-r19c-row-match" and len(args[0] or []) > 200:
                self.types += 1
            try:
                return apply(vm, name, args)
            finally:
                if inside:
                    self.active = False

        self.active = False
        with patch.object(Runtime, "_apply", wrap):
            return self.case.run_drag(*args, **more)

    def of(self, part):
        return {name: n for (where, name), n in self.count.items() if where == part and name != "exact"}


@mechanisms.each("same")
class SameResultTests(mechanisms.MechanismCase):
    """U and REDO between drags leave the same drawing and answers on both releases."""
    SELECTED = ("slider", "push", "cam")

    def same(self, name):
        def play(case):
            out, drawing = [mechanisms.opened(case)], [kept(case)]

            def drag(*args):
                out.append(case.run_drag(*args))
                out.append(case.state())
                drawing.append(kept(case))
            drag()
            native(case, drawing[0], "U")
            drag((), "ESC")                 # The match alone; no block has moved.
            native(case, drawing[1], "REDO")
            drag(case.back())
            return out

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual([x[0] for x in new[1::2]], ["DRAG_COMMITTED", "NO_APPLY", "DRAG_COMMITTED"])
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            self.assertEqual(b, a, f"step {i}")
        states = new[0::2]
        self.assertEqual(states[2], states[0], "U gives the first record back and the match writes nothing")
        self.assertEqual(len({str(x) for x in states}), 3)


@mechanisms.each("work")
class WorkTests(mechanisms.MechanismCase):
    """The reads stay. Decoding stands for encoding, once, and every type is compared."""
    SELECTED = ("push", "lever", "linked")

    def work(self, name):
        def play(case):
            mechanisms.opened(case)
            first = kept(case)
            case.run_drag()
            native(case, first)
            watch, calm = Watch(case), Watch(case)
            output = watch.run()
            shown = case.performance(case.g["*c3d-ux-last*"])
            calm.run(case.back())
            return (output, case.state()), watch, shown, calm, case.performance(case.g["*c3d-ux-last*"])

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual(new[0], old[0])
        self.assertEqual(new[0][0][0], "DRAG_COMMITTED")
        reads = {"ledger": 11, "solids": 3, "check": 2, "decode": 1}
        self.assertEqual(old[1].of("match"), {**reads, "encode": 3})
        self.assertEqual(new[1].of("match"), reads)
        for part in ("start", "drive"):
            self.assertEqual(new[1].of(part), old[1].of(part), part)
            self.assertEqual(new[3].of(part), old[3].of(part), part)
        self.assertNotIn("decode", new[1].of("start"), "the start goes on from the record of the match")
        # Fast comparison, but nothing proved before is relied on: OFF, no proved record.
        self.assertEqual((old[1].switches, new[1].switches), ([[False]*6], [[True, True, True, "off", False, False]]))
        self.assertEqual(new[1].proved, 0)
        self.assertGreaterEqual(new[1].types, 10, "each later read of the ledger is compared with its types")
        # Only this CMOVE shows the match, and its time is part of the total.
        for shown, there in ((new[2], True), (new[4], False), (old[2], False)):
            self.assertEqual([x in shown for x in ("start-reconcile-ms", "reconcile-io")], [there]*2)
        parts = ("start-source-ms", "start-open-ms", "drive-start-ms")
        for shown in (new[2], new[4]):
            self.assertEqual(shown["start-total-ms"], sum(shown[x] for x in parts) + shown.get("start-reconcile-ms", 0.))
        calls = {str(x[0]): next(r.cdr for r in x[1:] if str(r.car) == "calls") for x in new[2]["reconcile-io"]
                 if isinstance(x, list)}
        self.assertEqual({k: calls.get(k) for k in ("ledger-read", "all-bodies", "decode-exact")},
                         {"ledger-read": 11, "all-bodies": 3, "decode-exact": 1})


def another(rows):
    """A record that C3D could have written, with another last number."""
    last = max(i for i, r in enumerate(rows) if r.car == 91)
    return [*rows[:last], cons(91, rows[last].cdr + 1), *rows[last+1:]]


class Counted:
    """Makes a change visible from the n-th reading of the ledger, or of all solids, in one CMOVE.

    The kind "Esc" breaks off that one reading instead, with the error that AutoCAD raises.
    """
    def __init__(self, case, kind=None, source=None, count=0):
        self.case, self.source, self.count = case, source, count
        self.edit = (("record", another) if kind == "another record" else
                     mechanisms.OutsideChangeTests.edit(case, kind) if kind not in (None, "Esc") else (None, None))
        self.escape = kind == "Esc"
        self.reads, self.changed = {"ledger": 0, "solids": 0}, False
        case.view = self.view
        ask = case.g["c3d_jog_blocktypes_25"]

        def blocktypes(*args):
            self.read("solids")
            return ask(*args)
        case.g["c3d_jog_blocktypes_25"] = blocktypes

    def read(self, source):
        self.reads[source] += 1
        if self.escape and (source, self.reads[source]) == (self.source, self.count):
            self.changed = True
            raise ValueError("Function cancelled")

    def view(self, name, rows):
        if name == "record":
            self.read("ledger")
        if name == self.edit[0] and self.reads[self.source] >= self.count:
            edited = self.edit[1](rows)
            self.changed = self.changed or exact(edited) != exact(rows)
            return edited
        return rows


def undone(case):
    """A drawing after U: a mark on the session, and a record that this session has not decoded."""
    mechanisms.opened(case)
    native(case, kept(case))


class ChangeTests(mechanisms.MechanismCase):
    """Something outside C3D changes the drawing while CMOVE matches it after U, or later in the start.

    The change is there from the n-th reading of the ledger on, or from the n-th
    reading of all solids. Both releases must stop with the same words after the
    same reading, also if only a type differs. load_tests runs SELECTED; RUN_ALL=1
    reaches the complete table.
    """
    LEDGER = ("ledger value", "ledger type", "ledger code type", "another record")
    KINDS = tuple(steady.OutsideChangeTests.edits())
    MATCH = {"ledger": 15, "solids": 3}         # The match alone, for the slider.
    READS = {"ledger": 26, "solids": 8}         # All before the first event.
    SELECTED = (("ledger", 3, "ledger code type"), ("ledger", 6, "another record"), ("ledger", 10, "ledger type"),
                ("ledger", 15, "ledger type"), ("ledger", 17, "ledger value"), ("ledger", 26, "ledger code type"),
                ("solids", 1, "solid text"), ("solids", 2, "integer as real"), ("solids", 3, "owner handle"),
                ("solids", 5, "extra solid row"))

    @classmethod
    def table(cls):
        for source, last in cls.READS.items():
            for count in range(1, last+1):
                for kind in cls.LEDGER if source == "ledger" else cls.KINDS:
                    yield source, count, kind

    def check(self, source, count, kind, name="slider"):
        def play(case):
            undone(case)
            before, watch = case.state(), Counted(case, kind, source, count)
            output = case.run_drag()
            watch.edit = None, None
            return output, watch.changed, watch.reads, case.state() == before, case.told(case.g["*c3d-sync*"], "blocked")

        old, new = (self.run_one(name, play, x) for x in (OLD, NEW))
        self.assertEqual(new, old)
        output, changed, reads, unchanged, blocked = new
        self.assertTrue(changed, "the change was never read")
        self.assertNotEqual(output[0], "DRAG_COMMITTED")
        self.assertTrue(unchanged)
        if count <= self.MATCH[source]:
            self.assertEqual((output[0], *output[3:5]), ("HOLD", [], []))
            self.assertFalse(output[6], "no frame was shown")
        return new

    def test_the_numbers_of_readings(self):
        """The table covers each reading before the first frame."""
        def play(case):
            undone(case)
            seen, watch, plain = {}, Counted(case), Runtime._apply

            def apply(vm, name, args):
                text = name if isinstance(name, str) else ""
                if text == "c3d-jm-events-run":
                    seen["start"] = dict(watch.reads)
                try:
                    return plain(vm, name, args)
                finally:
                    if text == "c3d-g6b-reconcile":
                        seen["match"] = dict(watch.reads)
            with patch.object(Runtime, "_apply", apply):
                return case.run_drag()[0], seen

        for generation in (OLD, NEW):
            self.assertEqual(self.run_one("slider", play, generation),
                             ("DRAG_COMMITTED", {"match": self.MATCH, "start": self.READS}))


class InterruptedTests(mechanisms.MechanismCase):
    """Esc during the match. Before C3D publishes the session again the next CMOVE starts from
    the beginning; after that it needs the recovery command. Both releases do the same."""
    SELECTED = (("ledger", 5), ("ledger", 10), ("ledger", 13), ("solids", 1), ("solids", 3))

    @staticmethod
    def table():
        """The first two readings of the ledger come before the match."""
        ledger, solids = (ChangeTests.MATCH[source] for source in ("ledger", "solids"))
        return [("ledger", n) for n in range(3, ledger+1)] + [("solids", n) for n in range(1, solids+1)]

    def check(self, source, count):
        def play(case):
            undone(case)
            before, watch = case.state(), Counted(case, "Esc", source, count)
            stopped = case.run_drag()
            self.assertTrue(watch.changed, "nothing was broken off")
            blocked = case.told(case.g["*c3d-sync*"], "blocked")
            return stopped, blocked, case.state() == before, case.run_drag(), case.state()

        old, new = (self.run_one("slider", play, x) for x in (OLD, NEW))
        self.assertEqual(new, old)
        stopped, blocked, unchanged, again, _ = new
        self.assertEqual((*stopped[:2], *stopped[3:5], unchanged),
                         (*(("CANCELLED", "USER_CANCELLED") if source == "ledger" else
                            ("HOLD", "BLOCK_TYPES_READ_FAILED")), [], [], True))
        self.assertEqual(blocked, (BLOCKED,), "the mark must stay, so that C3D matches again")
        if (source, count) in [("ledger", n) for n in range(11, 16)] + [("solids", 3)]:
            self.assertEqual(again[:2], ("RECOVERY_BLOCKED", "BIND_BLOCKED_RECOVERY_CAPSULE"))
        else:
            self.assertEqual(again[0], "DRAG_COMMITTED")


class Escape:
    """AutoCAD raises its own cancel, once or more, after C3D has read the Esc or the click."""
    BREAK = "기능을 취소함"

    def escape(self, case, *places, drag=None):
        """One CMOVE ended by Esc and broken off at PLACES, one after the other.

        A place is the number of a call after the Esc, or the first call inside a function. DRAG replaces the CMOVE.
        """
        plain, count, stack, broken = Runtime._apply, None, [], []

        def apply(vm, name, args):
            nonlocal count
            if not isinstance(name, (str, list)):
                return plain(vm, name, args)
            text = str(name) if isinstance(name, str) else "lambda"
            if count is not None and "c3d-r19j-unwritten" not in stack:
                count += 1
                if len(broken) < len(places) and places[len(broken)] in (count, stack[-1] if stack else ""):
                    broken.append(stack[-1] if stack else "")
                    raise ValueError(self.BREAK)
            stack.append(text)
            try:
                answer = plain(vm, name, args)
            finally:
                stack.pop()
            if count is None and text in ("c3d_jog_poll_25", "c3d_jog_check_25") and answer[0] in ("CANCEL", "CLICK"):
                count = 0
            return answer

        case.g["*c3d-ux-last*"] = None
        with patch.object(Runtime, "_apply", apply):
            try:
                result = drag() if drag else case.drag(*case.steps, end="ESC")
            except ValueError as error:
                self.assertEqual(str(error), self.BREAK)
                result = None
        return result, count, broken

    def closed(self, case, drawing):
        """No write, no open Undo group and no open input; the drawing is the one that U gave back."""
        self.assertEqual((case.writes, case.actions), ([], []))
        self.assertEqual((exact(case.record_rows()), dict(case.edited)), (exact(drawing[1]), drawing[0]))
        self.assertFalse(case.g.get("*c3d-jm-token*") or case.g.get("*c3d-jm-pending-close*"))


class EscapeTests(Escape, mechanisms.MechanismCase):
    """AutoCAD breaks off a call by itself after C3D has already read the Esc.

    The first Esc of a drag on R19L in AutoCAD 2022 (reference/R19L_measurements.csv)
    ended like that: C3DRESULT had the values of the cancel but none of the start.
    Here the break comes at each call from the Esc to the end of the command. The
    check of the drawing counts as one call; test_profile_cancel_drawing.py breaks
    off the calls inside it. RUN_ALL=1 tries every call, otherwise every 40th.
    """
    PARTS = 8

    def check(self, part, step):
        def play(case):
            mechanisms.opened(case)
            drawing, found = kept(case), []
            native(case, drawing)
            _, calls, _ = self.escape(case)
            for at in range(part, calls+1, step):
                with self.subTest(call=at):
                    native(case, drawing)
                    result, _, broken = self.escape(case, at)
                    self.assertEqual(len(broken), 1)
                    self.closed(case, drawing)
                    found.append((*case.told(result or [], "status", "recovery"), broken[0]))
                    self.assertEqual(case.run_drag()[0], "DRAG_COMMITTED", "the next CMOVE")
            return calls, found

        calls, found = self.run_one("slider", play, NEW)
        self.assertGreater(calls, 250)
        for status, recovery, owner in found:
            # Broken off after the result was ready, AutoCAD itself says that the command was cancelled.
            self.assertIn(status, ("NO_APPLY", "CANCELLED", "RECOVERY_BLOCKED", None))
            if status == "NO_APPLY":
                self.assertEqual(recovery, [TRUE])
            if status == "RECOVERY_BLOCKED":
                self.assertEqual((recovery.car, recovery.cdr), (None, self.BREAK), owner)
        return found

    def test_every_40th_call(self):
        self.assertEqual({x[0] for x in self.check(1, 40)}, {"NO_APPLY", "CANCELLED", None})

    def test_the_answer_of_autocad(self):
        """The break after the input is closed, where C3D writes down the times of the start."""
        def play(case):
            mechanisms.opened(case)
            drawing, out = kept(case), []
            for places in ((), ("c3d-r19k-report",)):
                native(case, drawing)
                result, _, _ = self.escape(case, *places)
                self.closed(case, drawing)
                zero = case.field(result, "zero-frame-read")
                out.append((*case.told(result, "status", "reason", "recovery", "geometry-recovery", "input-cleanup"),
                            case.field(case.field(zero, "first"), "ok"), case.field(zero, "retried"),
                            [x for x in case.performance(result) if x.startswith(("start", "reconcile", "cancel"))]))
            return out

        start = ["start-total-ms", "start-source-ms", "start-open-ms", "start-verify-ms", "start-io",
                 "start-reconcile-ms", "reconcile-io"]
        cancel = ["cancel-total-ms", "cancel-check-ms", "cancel-io"]
        whole, broken = self.run_one("slider", play, NEW)
        same = [TRUE], [TRUE], [TRUE], TRUE, None
        self.assertEqual(whole, ("NO_APPLY", "JOG_INPUT_CANCEL: ['CANCEL', 'USER_CANCELLED']", *same, start + cancel))
        self.assertEqual(broken, ("NO_APPLY", self.BREAK, *same, cancel))


class SessionTests(mechanisms.MechanismCase):
    """U over C3DMATE. The ledger holds fewer mates than the session, which is restored from it."""
    def prepare(self, case):
        """Three arms on three pins. The fourth pin closes the loop later."""
        pins = case.pins
        case.pins = pins[:3]
        mechanisms.TABLE["linked"].prepare(case)
        case.pins = pins

    def mate(self, case):
        """What C3DMATE does after the picks: plan and publish one more pin.

        This only prepares the case, so it compares the fast way. In the mock it would take 40 seconds.
        """
        case.host.vars["CMDNAMES"] = "C3DMATE"
        fast = {"*r19b-io*": TRUE, "*r19c-io*": TRUE, "*r19c-io-cache*": None, "*r19d-live*": None,
                "*r19e-still*": Sym("off")}
        before = {name: case.g.get(name) for name in fast}
        case.g.update(fast)
        source, last = case.call("c3d-g6w-source"), case.field(case.field(case.call("c3d-db"), "parts")[-1], "id")
        axis = cells.deep([[Sym("origin"), *case.pins[3]], [Sym("axis"), 0., 0., 1.]])
        plan = case.call("c3d-mm-plan", source, last, "WORLD", "PIN", axis)
        self.assertEqual(case.told(case.call("c3d-g6x-run", Sym("c3d-mm-commit"), [plan]), "status"), ("EDITED",))
        case.g.update(before)

    def both(self, play):
        old, new = (self.run_one("fourbar", play, x, prepare=lambda case: self.prepare(case)) for x in (OLD, NEW))
        self.assertEqual(new, old)
        return new

    def test_the_session_follows_the_drawing(self):
        def play(case):
            count = lambda: len(case.field(case.call("c3d-db"), "mates"))
            start, first = mechanisms.opened(case), kept(case)
            self.mate(case)
            closed, fourth, out = case.state(), kept(case), [count()]
            native(case, first)
            out += [case.run_drag((), "ESC"), count(), case.state() == start]
            native(case, fourth, "REDO")
            return out + [case.run_drag((), "ESC"), count(), case.state() == closed, start, closed]

        four, undone, three, same, redone, again, equal, start, closed = self.both(play)
        self.assertEqual((four, three, again), (4, 3, 4))
        self.assertEqual((undone[0], redone[0]), ("NO_APPLY", "NO_APPLY"))
        self.assertEqual((same, equal), (True, True))
        self.assertNotEqual(start, closed)

    def check(self, *changes):
        """Changes from outside while C3D restores the session. Nothing of the session may change."""
        def play(case):
            mechanisms.opened(case)
            first, out = kept(case), []
            self.mate(case)
            native(case, first)
            session = exact(case.g["*c3d-session*"])
            plain = case.view, case.g["c3d_jog_blocktypes_25"]
            for source, count, kind in changes:
                watch = Counted(case, kind, source, count)
                output = case.run_drag()
                out.append((source, count, kind, *output, watch.changed, exact(case.g["*c3d-session*"]) == session))
                case.view, case.g["c3d_jog_blocktypes_25"] = plain
                case.g["*c3d-g6b-context*"] = None
            return out, case.run_drag((), "ESC")

        changed, after = self.both(play)
        for row in changed:
            with self.subTest(row[:3]):
                self.assertEqual((row[3], *row[6:8], *row[-2:]), ("HOLD", [], [], True, True))
        self.assertEqual(after[0], "NO_APPLY")

    def test_the_ledger_changes(self):
        self.check(("ledger", 6, "ledger type"), ("ledger", 8, "another record"))

    def test_the_solids_change(self):
        self.check(("solids", 1, "solid text"), ("solids", 2, "integer as real"))

    def test_the_last_look(self):
        self.check(("ledger", 12, "ledger code type"), ("solids", 3, "extra solid row"))

    def test_a_session_of_unknown_origin(self):
        """C3D restores a session only if it is the one that it last saw with this ledger."""
        def play(case):
            mechanisms.opened(case)
            first = kept(case)
            self.mate(case)
            native(case, first)
            case.g["*c3d-g6x-witness*"] = None
            before = case.state(), exact(case.g["*c3d-session*"])
            return case.run_drag(), (case.state(), exact(case.g["*c3d-session*"])) == before

        output, same = self.both(play)
        self.assertEqual((*output[:2], *output[3:5], same), ("HOLD", "JOINT_RESTORE_WITNESS", [], [], True))


class DamagedTests(mechanisms.MechanismCase):
    """A stored record that this session has not decoded yet, in the first CMOVE and after U.

    Some of these records decode to exactly the right value. Only the row that
    C3D would not write in this way tells them from a record of its own.
    """
    @staticmethod
    def damages(rows):
        """Name, changed rows."""
        head = next(i for i, r in enumerate(rows) if not isinstance(r, list) and r.car == 1 and r.cdr == "C3D_G6_TYPED_V1")
        body = rows[head+1:]
        lists = [i for i, r in enumerate(body) if r.car == 90 and r.cdr == 6]
        single = [i for i in lists if body[i+1].cdr == 1]
        spots = {"the whole record": lists[0], "a list in the middle": lists[len(lists)//2], "the last list": lists[-1],
                 "a list of one": single[len(single)//2]}
        for name, at in spots.items():
            yield name + " as a pair", [*rows[:head+1], *as_pair(body, at)]
        put = lambda i, row: [*rows[:i], row, *rows[i+1:]]
        number = max(i for i, r in enumerate(rows) if r.car == 91)
        yield "heading with another type of code", put(head, cons(1., "C3D_G6_TYPED_V1"))
        yield "another heading", put(head, cons(1, "C3D_G6_TYPED_V2"))
        yield "another number", put(number, cons(91, rows[number].cdr + 1))
        yield "integer as real", put(number, cons(91, float(rows[number].cdr)))
        yield "last row gone", rows[:-1]
        yield "one row more", [*rows, cons(90, 0)]
        yield "nothing after the heading", rows[:head+1]

    def check(self, name, after_undo):
        def play(case):
            mechanisms.opened(case)
            whole, out = kept(case), []
            for label, rows in self.damages(whole[1]):
                case.forget()
                case.record_rows()[:] = rows
                if after_undo:
                    native(case, (whole[0], rows))
                before = case.state()
                output = case.run_drag()
                out.append((label, output, case.state() == before))
                # The record as it was: the same session goes on at once.
                case.forget()
                native(case, whole)
            return out, case.run_drag(), case.state()

        (old, *last), (new, *again) = (self.run_one(name, play, x) for x in (OLD, NEW))
        for a, b in zip(old, new, strict=True):
            with self.subTest(b[0]):
                self.assertEqual(b, a)
                self.assertEqual((b[1][0], *b[1][3:5], b[2]), ("HOLD", [], [], True))
                if "as a pair" in b[0] or "type of code" in b[0]:
                    self.assertEqual(b[1][1], "BIND_STORE_SCHEMA")
        self.assertEqual(again, last)
        self.assertEqual(again[0][0], "DRAG_COMMITTED")

    def test_the_first_cmove(self):
        self.check("push", False)

    def test_after_undo(self):
        self.check("push", True)


def end(rows, at):
    """The row after the value that starts at AT."""
    tag = rows[at].cdr
    if tag in (2, 3, 4, 5):
        return at+2
    if tag in (0, 1):
        return at+1
    count, at = (rows[at+1].cdr, at+2) if tag == 6 else (2, at+1)
    for _ in range(count):
        at = end(rows, at)
    return at


def as_pair(rows, at):
    """The list at AT written as a pair of its first element and the rest. The value stays the same."""
    first, stop, count = end(rows, at+2), end(rows, at), rows[at+1].cdr
    rest = [cons(90, 6), cons(92, count-1), *rows[first:stop]] if count > 1 else [cons(90, 0)]
    return [*rows[:at], cons(90, 7), *rows[at+2:first], *rest, *rows[stop:]]


for _source, _count, _kind in ChangeTests.table():
    setattr(ChangeTests, steady._case(f"{_source} {_count}", _kind),
            lambda self, source=_source, count=_count, kind=_kind: self.check(source, count, kind))


for _source, _count in InterruptedTests.table():
    setattr(InterruptedTests, f"test_{_source}_{_count}",
            lambda self, source=_source, count=_count: self.check(source, count))


for _part in range(1, EscapeTests.PARTS+1):
    setattr(EscapeTests, f"test_every_call_{_part}",
            lambda self, part=_part: self.check(part, self.PARTS))


def load_tests(loader, tests, pattern):
    every = bool(os.environ.get("RUN_ALL"))
    suite = TestSuite([ChangeTests("test_the_numbers_of_readings")])
    for case in (DamagedTests, SessionTests):
        suite.addTests(loader.loadTestsFromTestCase(case))
    suite.addTests(InterruptedTests(f"test_{source}_{count}") for source, count in
                   (InterruptedTests.table() if every else InterruptedTests.SELECTED))
    suite.addTests(EscapeTests(name) for name in ("test_the_answer_of_autocad", *(
        [f"test_every_call_{part}" for part in range(1, EscapeTests.PARTS+1)] if every else ["test_every_40th_call"])))
    for case in (SameResultTests, WorkTests):
        suite.addTests(case("test_" + name) for name in (mechanisms.TABLE if every else case.SELECTED))
    suite.addTests(ChangeTests(steady._case(f"{source} {count}", kind))
                   for source, count, kind in (ChangeTests.table() if every else ChangeTests.SELECTED))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
