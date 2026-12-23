"""R19I: the check after the click, the first type table and the click report."""
import cells
import test_profile_start as opening
from lisp import Sym, TRUE, cons
from onclick import click_core
from test_profile_once import edits, ledger

OUTER = ("*r19b-io*", "*r19c-io*", "*r19e-still*", "*r19e-stored*", "*r19g-proved*", "*c3d-bi-timing*", "*c3d-bi-profile*")


class ClickHost(opening.StartHost):
    core = staticmethod(click_core)

    def setUp(self):
        super().setUp()
        self.g.update(dict.fromkeys((*OUTER, "*r19i-click*", "*r19i-check*", "*c3d-if-profile*")))

    def value(self, name):
        return next((f[Sym(name)] for f in reversed(self.vm.frames) if name in f), None)

    def check(self, key="CLICK"):
        return self.call("c3d-r19i-check", Sym(key))


class CheckTests(ClickHost):
    def test_the_switches_hold_for_the_check_only(self):
        seen = []

        def verify():
            seen.append([self.value(x) for x in OUTER[:6]] + [self.call("c3d-r19e-commit-p")])
            self.call("c3d-bi-time", Sym("guard"), None)
            return [TRUE]
        self.g["c3d-g6u-verify"] = verify
        # Something proved earlier must not count inside, and stays as it was.
        self.g["*r19g-proved*"] = proved = cells.deep(["proved"])
        self.assertEqual([self.check("ORBIT"), self.g["*r19i-check*"], self.check()], [TRUE, None, TRUE])
        self.assertEqual(seen, [[TRUE, TRUE, "off", None, None, TRUE, None]]*2)
        self.assertIs(self.g["*r19g-proved*"], proved)
        self.assertEqual([self.g[x] for x in OUTER if x != "*r19g-proved*"], [None]*6)
        ms, work = self.g["*r19i-check*"]
        self.assertGreater(ms, 0)
        self.assertEqual([x[0] for x in work if isinstance(x, list)], ["guard"])

    def test_a_refused_check_restores_every_switch(self):
        def verify():
            raise ValueError("changed")
        self.g["c3d-g6u-verify"] = verify
        for key in ("CLICK", "ORBIT"):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.check(key)
        self.assertEqual([self.value(x) for x in (*OUTER, "*r19i-check*")], [None]*8)

    def test_every_difference_and_every_type_of_the_ledger_is_refused(self):
        kept = cells.deep(ledger())
        values, types = edits(ledger())
        tables, found = self.calls("c3d-r19c-row-types"), []
        for warm in (False, True):
            for name, rows in {"same": ledger(), **values, **types}.items():
                with self.subTest(name, table_of_the_start=warm):
                    if not warm:
                        self.g["*r19c-io-cache*"] = None
                    # The guard asks in this order: what was read, what is held.
                    self.g["c3d-g6u-verify"] = lambda rows=cells.deep(rows): found.append(
                        self.call("c3d-g6n-flat-equal-p", rows, kept))
                    self.check()
                    self.assertEqual(found.pop(), TRUE if name == "same" else None)
        # One table for each cold comparison of equal values, none once it is there.
        self.assertEqual(tables["c3d-r19c-row-types"], 1 + len(types))


class FirstReadTests(opening.RecordTests):
    """All R19H cases of the first read, and the type table that now stays with it."""
    core = staticmethod(click_core)

    def test_the_table_belongs_to_the_record_in_use(self):
        self.start()
        count = self.calls("c3d-r19c-row-types")
        found = []
        for command in (1, 2, 3):
            self.g["*r19c-io-cache*"] = None    # A local of the command.
            raw, _ = self.run_part("source", "c3d-r19h-source")
            self.assertIs(raw, self.g["*c3d-g6b-record-cache*"][0])
            live = {"same": self.live, **dict(self.edited(self.type_edits))}
            for name, rows in live.items():
                self.g["c3d-g6u-verify"] = lambda rows=cells.deep(rows): found.append(
                    [name, self.call("c3d-g6n-flat-equal-p", rows, raw)])
                self.call("c3d-r19i-check", Sym("orbit"))
            self.assertEqual(found, [[x, TRUE if x == "same" else None] for x in live])
            found.clear()
            self.assertEqual(count["c3d-r19c-row-types"], command, "the check after the click needs no second one")

    def test_the_decoded_value_stays_the_same_object(self):
        _, first = self.start()
        for _ in range(2):
            self.assertIs(self.run_part("source", "c3d-r19h-source")[1], first)
        self.assertEqual(self.decoded, 1)

    def test_outside_the_start_it_is_the_plain_record(self):
        self.start()
        count = self.calls("c3d-g6n-flat-equal-p")
        seen = []
        for name in ("c3d-g6b-record", "c3d-r19i-first"):
            before = count["c3d-g6n-flat-equal-p"]
            seen.append([self.call(name, cells.deep(self.live)), count["c3d-g6n-flat-equal-p"]-before])
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0][1], 1)


class ReportTests(ClickHost):
    FIELDS = ["click-total-ms", "click-check-ms", "click-io"]

    def rows(self, click, check):
        self.g.update({"*c3d-if-profile*": cells.deep([cons(Sym("before"), 1)]), "*r19i-click*": click, "*r19i-check*": check})
        self.assertEqual(self.call("c3d-r19i-report"), TRUE)
        return self.g["*c3d-if-profile*"]

    def test_the_wait_follows_the_other_fields(self):
        work = cells.deep([[Sym("guard"), cons(Sym("calls"), 1)]])
        rows = self.rows(1000, cells.deep([170., work]))
        self.assertEqual([str(x.car) if not isinstance(x, list) else str(x[0]) for x in rows], ["before", *self.FIELDS])
        self.assertEqual([rows[2].cdr, rows[3][1:]], [170., work])

    def test_nothing_is_reported_without_a_finished_check(self):
        for click, check in ((None, None), (1000, None), (None, cells.deep([170., None]))):
            self.assertEqual(self.rows(click, check), [cons(Sym("before"), 1)])
        for name in ("*r19i-click*", "*r19i-check*"):
            del self.g[name]
        self.assertEqual(self.call("c3d-r19i-report"), TRUE)


if __name__ == "__main__":
    from unittest import main
    main()
