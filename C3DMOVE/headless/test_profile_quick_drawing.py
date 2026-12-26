"""The same drawing, drag and outside change on the complete R19C and R19D."""
from unittest import TestCase, TestResult

import cells
from full_drawing import FullDrawing
from lisp import Sym, cons
from quick import OnQuickCore
from test_profile_quick import exact

NEW_TIMERS = {"ledger-read", "compare", "decode", "guard"}


class PreviousDrawing(FullDrawing):
    cam_rows, follower_rows = 6, 4
    play = None

    def runTest(self):
        with cells.shared():
            self.output = self.play(self)

    def report(self, result):
        """Everything the command returned, except the four added timers."""
        def clean(value):
            if isinstance(value, list):
                return [clean(x) for x in value
                        if not (isinstance(x, list) and x and isinstance(x[0], Sym) and x[0] in NEW_TIMERS)]
            return value
        return exact(clean(result))

    def state(self):
        return exact([self.insert("34"), self.insert("3B"), self.record_rows(), self.g["*c3d-session*"]])


class QuickDrawing(OnQuickCore, PreviousDrawing):
    pass


class DrawingPair(TestCase):
    def both(self, play):
        outputs = []
        for case in (PreviousDrawing(), QuickDrawing()):
            case.play = play
            result = TestResult()
            case.run(result)
            for _, trace in result.errors + result.failures:
                self.fail(trace)
            outputs.append(case.output)
        old, new = outputs
        for part_old, part_new in zip(old, new, strict=True):
            self.assertEqual(part_new, part_old)
        return new


class SameResultTests(DrawingPair):
    def test_flat_drag_then_unmoved_click_then_escape(self):
        def play(case):
            case.open_drawing()
            out = [case.state()]
            for angles, end in (((.05, .1), "CLICK"), (None, "CLICK"), ((.05,), "ESC")):
                result = case.drag(angles or (case.pose()[0],), end)
                out.append((case.field(result, "status"), case.field(result, "reason"), case.report(result), case.writes[:],
                            case.actions[:], exact(case.shown), case.closed[:], case.state()))
            return out

        start, moved, still, escaped = self.both(play)
        self.assertEqual([x[0] for x in (moved, still, escaped)], ["DRAG_COMMITTED", "NO_CHANGE", "NO_APPLY"])
        self.assertEqual([x[3] for x in (moved, still, escaped)], [["34", "3B", "record"], [], []])
        self.assertNotEqual(moved[-1], start)
        self.assertEqual(still[-1], moved[-1])
        self.assertEqual(escaped[-1], moved[-1])

    def test_light_roller_drag(self):
        def play(case):
            case.open_drawing(light=True, roller=True)
            result = case.drag((-.05,))
            return (case.field(result, "status"), case.report(result), case.writes[:], case.actions[:],
                    exact(case.shown), case.state())

        self.assertEqual(self.both(play)[0], "DRAG_COMMITTED")



class OutsideChangeTests(DrawingPair):
    """One object differs from its n-th read after input has closed.

    Both releases read every object in the same order, so the same n is the same
    moment of the commit: before, between or after the entity and ledger writes.
    """
    def changed(self, entity, count, edit, reread=False):
        def play(case):
            case.open_drawing()
            before, plain, reads = case.state(), case.g["entget"], []

            def entget(name, *apps):
                rows = plain(name, *apps)
                if not case.closed:
                    return rows
                if name != "nod":
                    reads.append(str(name))
                return edit(rows) if name == entity and reads.count(entity) >= count else rows

            case.g["entget"] = entget
            result = case.drag((.05,))
            case.g["entget"] = plain
            return (case.field(result, "status"), case.field(result, "reason"), case.report(result), case.writes[:],
                    case.actions[:], case.state() == before, case.state(),
                    # A pointer that no longer matches is resolved once more to build the new rows.
                    reads.count(entity) >= count if reread else reads)

        output = self.both(play)
        self.assertTrue(output[-1] if reread else output[-1].count(entity) >= count, "the change was never read")
        self.assertNotEqual(output[0], "DRAG_COMMITTED")
        return output

    def test_solid_text_before_any_write(self):
        text = cons(1, "changed SAT row")
        output = self.changed("33", 1, lambda rows: [*rows[:9], text, *rows[10:]])
        self.assertEqual((output[3], output[5]), ([], True))

    def test_integer_becomes_real_between_the_two_block_writes(self):
        self.changed("33", 10, lambda rows: [cons(70, 1.) if r == cons(70, 1) else r for r in rows])

    def test_extra_solid_row_after_the_ledger_write(self):
        self.changed("3A", 15, lambda rows: [*rows, cons(290, 1)])

    def test_owner_handle_behind_an_unchanged_pointer(self):
        # The solid returns identical rows; only the object it points to differs.
        self.changed("space", 9, lambda rows: [cons(5, "1D") if r == cons(5, "1E") else r for r in rows],
                     reread=True)

    def test_ledger_real_becomes_integer_before_the_ledger_write(self):
        def edit(rows):
            i = next(i for i, r in enumerate(rows) if not isinstance(r, list) and r.car == 91)
            return [*rows[:i], cons(91, float(rows[i].cdr)), *rows[i+1:]]
        self.changed("record", 8, edit)

    def test_ledger_payload_after_publication(self):
        self.changed("record", 20, lambda rows: [*rows[:-1], cons(90, 1)])


if __name__ == "__main__":
    from unittest import main
    main()
