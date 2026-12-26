"""R19J: the check after Esc or a refusal, a break of that check by Esc, and its report."""
from unittest.mock import patch

import cells
import test_cancel_recovery as before
import test_profile_click as clicking
from lisp import Sym, TRUE, cons
from oncancel import cancel_core
from test_profile_once import edits, ledger

OUTER = clicking.OUTER
BREAK = ValueError("Function cancelled")


class CancelHost(clicking.ClickHost):
    core = staticmethod(cancel_core)

    def setUp(self):
        super().setUp()
        self.g.update(dict.fromkeys(("*r19j-stop*", "*r19j-check*")))
        self.g["*c3d-ik-request*"] = TRUE    # A CMOVE is running.

    def unwritten(self, cancel=TRUE):
        return self.call("c3d-r19j-unwritten", "START", cancel)


class UnwrittenTests(CancelHost):
    ON = [TRUE, TRUE, "off", None, None, TRUE, None]
    ANSWER = cells.deep([TRUE])

    def setUp(self):
        super().setUp()
        self.seen = []

        def observe(last):
            self.seen.append([self.value(x) for x in OUTER[:6]] + [self.call("c3d-r19e-commit-p")])
            self.assertEqual(last, "START")
            self.call("c3d-bi-time", Sym("guard"), None)
            return self.ANSWER
        self.g["c3d-g6u-observe-unwritten"] = observe

    def test_the_switches_hold_for_the_check_only(self):
        # Something proved earlier must not count inside, and stays as it was.
        self.g["*r19g-proved*"] = proved = cells.deep(["proved"])
        self.assertIs(self.unwritten(), self.ANSWER)
        self.assertEqual(self.seen, [self.ON])
        self.assertIs(self.g["*r19g-proved*"], proved)
        self.assertEqual([self.g[x] for x in OUTER if x != "*r19g-proved*"], [None]*6)
        ms, work = self.g["*r19j-check*"]
        self.assertGreater(ms, 0)
        self.assertEqual([x[0] for x in work if isinstance(x, list)], ["guard"])

    def test_a_click_that_moved_nothing_has_no_cancel_report(self):
        self.assertIs(self.unwritten(None), self.ANSWER)
        self.assertEqual((self.seen, self.g["*r19j-check*"]), ([self.ON], None))

    def test_a_refusal_is_passed_on_as_it_is(self):
        self.ANSWER = cons(None, "BIND_LEDGER_CHANGED")
        self.assertIs(self.unwritten(), self.ANSWER)
        self.assertTrue(self.g["*r19j-check*"], "the time of a refused check is shown as well")

    def test_a_plain_call_outside_cmove_and_inside_a_commit(self):
        plain = [None]*7
        for name in ("*c3d-ik-request*",):
            self.g[name] = None
            self.assertIs(self.unwritten(), self.ANSWER)
            del self.g[name]
            self.assertIs(self.unwritten(), self.ANSWER)
        self.assertEqual(self.seen, [plain]*2)
        # The commit has its own switches, counts and approved places. They stay.
        self.g.update({"*c3d-ik-request*": TRUE, "*r19c-io*": TRUE, "*r19b-io*": TRUE})
        self.assertIs(self.unwritten(None), self.ANSWER)
        self.assertEqual(self.seen[2], [TRUE, TRUE, None, None, None, None, TRUE])
        self.assertIsNone(self.g["*r19j-check*"])

    def test_a_broken_check_restores_every_switch(self):
        def observe(last):
            raise BREAK
        self.g["c3d-g6u-observe-unwritten"] = observe
        with self.assertRaisesRegex(ValueError, "cancelled"):
            self.unwritten()
        self.assertEqual([self.value(x) for x in (*OUTER, "*r19j-check*")], [None]*8)

    def test_every_difference_and_every_type_of_the_ledger_is_refused(self):
        kept = cells.deep(ledger())
        values, types = edits(ledger())
        tables, found = self.calls("c3d-r19c-row-types"), []
        for warm in (False, True):
            for name, rows in {"same": ledger(), **values, **types}.items():
                with self.subTest(name, table_of_the_command=warm):
                    if not warm:
                        self.g["*r19c-io-cache*"] = None
                    # The guard asks in this order: what was read, what is held.
                    self.g["c3d-g6u-observe-unwritten"] = lambda last, rows=cells.deep(rows): found.append(
                        self.call("c3d-g6n-flat-equal-p", rows, kept))
                    self.unwritten()
                    self.assertEqual(found.pop(), TRUE if name == "same" else None)
        # One table for each cold comparison of equal values, none once it is there.
        self.assertEqual(tables["c3d-r19c-row-types"], 1 + len(types))


class CodeTests(CancelHost):
    """VL-EVERY broken off by Esc must not look like a code of another type."""
    def broken(self, times=1):
        plain, left = self.g["vl-catch-all-apply"], [times]

        def catch(fn, args):
            if fn == "vl-every" and left[0]:
                left[0] -= 1
                return BREAK
            return plain(fn, args)
        return patch.dict(self.g, {"vl-catch-all-apply": catch})

    def test_only_integer_codes_pass_with_and_without_a_break(self):
        lists = {"integers": ([90, 1, -3, 330], TRUE), "one real": ([90, 1., 330], None), "text": ([90, "1"], None),
                 "nothing": ([90, None], None), "a real at the end": ([90, 1, 40.], None), "empty": (None, None)}
        for name, (codes, answer) in lists.items():
            with self.subTest(name):
                self.assertEqual(self.call("c3d-r19j-ints-p", codes), answer)
                with self.broken():
                    self.assertEqual(self.call("c3d-r19j-ints-p", codes), answer)

    def test_types_are_taken_only_after_the_quick_test_fails(self):
        count = self.calls("type")
        self.assertEqual(self.call("c3d-r19j-ints-p", [90, 1, 330]), TRUE)
        self.assertEqual(count["type"], 0)
        with self.broken():
            self.call("c3d-r19j-ints-p", [90, 1, 330])
        self.assertEqual(count["type"], 3)

    def test_a_break_in_the_ledger_refuses_the_changed_record_only(self):
        kept = cells.deep(ledger())
        values, types = edits(ledger())
        self.g.update({"*r19b-io*": TRUE, "*r19c-io*": TRUE, "*r19c-io-cache*": None})
        same = lambda rows: self.call("c3d-g6n-flat-equal-p", cells.deep(rows), kept)
        self.assertEqual(same(ledger()), TRUE)    # The type table is there from now on.
        for name, rows in {"same": ledger(), **values, **types}.items():
            with self.subTest(name), self.broken():
                self.assertEqual(same(rows), TRUE if name == "same" else None)


class RecoveryTests(before.CancelRecoveryTests):
    """All cases of the repeated read, and a break after the reading."""
    @classmethod
    def setUpClass(cls):
        cls.vm = cancel_core()

    def comparison(self, replies, expected_reads, breaks=1):
        """The drawing answers with REPLIES. The comparison of the mates breaks BREAKS times."""
        left, seen = [breaks], []

        def check(snapshot):
            seen.append(snapshot)
            if left[0]:
                left[0] -= 1
                raise BREAK
            return TRUE
        with patch.dict(self.g, {"c3d-g6-motion-check": check}):
            result = self.observe(replies, expected_reads)
            self.zero_read = self.g["*c3d-g6u-zero-read*"]
        return result

    def note(self, key):
        return self.field(key, self.zero_read)

    def test_a_break_after_the_reading_is_repeated_once(self):
        self.assertEqual(self.comparison([self.ok, self.ok], 2), [TRUE])
        self.assertTrue(self.note("RETRIED"))
        self.assertEqual([self.field(x, self.note("FIRST")) for x in ("OK", "REASON")], [None, "Function cancelled"])
        self.assertEqual([self.field(x, self.note("FIRST-READ")) for x in ("KIND", "REASON", "DETAIL")],
                         ["EXCEPTION", "Function cancelled", "COMPARISON"])
        self.assertEqual(self.field("OK", self.note("RETRY")), TRUE)

    def test_a_second_break_is_a_refusal(self):
        self.assertEqual(self.comparison([self.ok]*3, 2, breaks=2), self.interrupt)
        # Any mixture of both kinds counts as two.
        self.assertEqual(self.comparison([self.interrupt, self.ok, self.ok], 2), self.interrupt)
        self.assertEqual(self.comparison([self.ok, self.interrupt, self.ok], 2), self.interrupt)

    def test_a_change_met_by_the_repeated_check_is_refused(self):
        changed = cons(TRUE, self.vm.call("c3d-put", Sym("serial"), 2, self.start))
        for reply in (changed, cons(None, "BIND_OBJECT_CHANGED"), cons(None, "BIND_LEDGER_CHANGED"), None):
            self.assertIsNone(self.vm.call("car", self.comparison([self.ok, reply, self.ok], 2)))

    def test_a_violated_mate_is_no_break(self):
        with patch.dict(self.g, {"c3d-g6-motion-check": lambda snapshot: None}):
            self.assertEqual(self.observe([self.ok, self.ok], 1), cons(None, "READBACK_MATE_VIOLATION"))

    def test_the_old_conditions_hold_for_it_too(self):
        for key in ("*sm-g6-written*", "*sm-g6-blocked*", "*sm-g6-ended*", "*c3d-owned-undo*",
                    "*c3d-jm-token*", "*c3d-jm-pending-close*", "*c3d-pv-confirmed*"):
            with self.subTest(key=key), patch.dict(self.g, {key: TRUE}):
                self.assertEqual(self.comparison([self.ok]*2, 1), self.interrupt)
        for key in ("open", "blocked", "frame", "start", "last"):
            context = self.vm.call("c3d-put", Sym(key), TRUE, self.state)
            with self.subTest(key=key), patch.dict(self.g, {"*c3d-g6b-context*": context}):
                self.assertEqual(self.comparison([self.ok]*2, 1), self.interrupt)
        with patch.dict(self.g, {"getvar": {"UNDOCTL": 61}.get}):
            self.assertEqual(self.comparison([self.ok]*2, 1), self.interrupt)


class CmoveRecoveryTests(RecoveryTests):
    """The same cases inside a CMOVE, where the fast comparison is on."""
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(self.g, {"*c3d-ik-request*": TRUE, "*r19j-check*": None}))

        self.clock = iter(range(1000, 90000, 5))
        self.g["getvar"] = {"UNDOCTL": 53, "MILLISECS": 1000}.get

    def observe(self, replies, expected_reads):
        plain, self.g["getvar"] = self.g["getvar"], self.timed(self.g["getvar"])
        try:
            self.backend.reset_mock()
            self.backend.side_effect = replies
            result = self.vm.call("c3d-r19j-unwritten", self.start, TRUE)
        finally:
            self.g["getvar"] = plain
        self.assertEqual(self.backend.call_args_list, [before.call(Sym("read"), None)]*expected_reads)
        self.assertGreater(self.g["*r19j-check*"][0], 0)
        return result

    def timed(self, plain):
        return lambda name: next(self.clock) if name == "MILLISECS" else plain(name)


class ReportTests(CancelHost):
    FIELDS = ["cancel-total-ms", "cancel-check-ms", "cancel-io"]
    RESULT = cells.deep([cons("STATUS", "NO_APPLY")])

    def rows(self, stop, check):
        self.g.update({"*c3d-if-profile*": cells.deep([cons(Sym("before"), 1)]), "*r19j-stop*": stop, "*r19j-check*": check})
        self.assertIs(self.call("c3d-r19j-report", self.RESULT), self.RESULT)
        return self.g["*c3d-if-profile*"]

    def names(self, rows):
        return [str(x.car) if not isinstance(x, list) else str(x[0]) for x in rows]

    def test_the_wait_follows_the_other_fields(self):
        work = cells.deep([[Sym("guard"), cons(Sym("calls"), 1)]])
        rows = self.rows(1, cells.deep([110., work]))
        self.assertEqual(self.names(rows), ["before", *self.FIELDS])
        self.assertGreater(rows[1].cdr, 0)
        self.assertEqual([rows[2].cdr, rows[3][1:]], [110., work])

    def test_without_the_end_of_a_drag_only_the_check_is_shown(self):
        # The input or the preview did not start.
        rows = self.rows(None, cells.deep([110., None]))
        self.assertEqual(self.names(rows), ["before", *self.FIELDS[1:]])

    def test_nothing_is_reported_without_such_a_check(self):
        for stop in (None, 1000):
            self.assertEqual(self.rows(stop, None), [cons(Sym("before"), 1)])


if __name__ == "__main__":
    from unittest import main
    main()
