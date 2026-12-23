"""R19H: typed comparison of definitions, one encoding per value, and the start scope."""
from random import Random
from unittest.mock import patch

import cells
from full_drawing import Ename
from lisp import Runtime, Sym, TRUE, cons
from start import start_core
from test_profile_once import definition, edits, ledger
from test_profile_quick import exact
from test_profile_steady import Host

SCOPE = ("*r19h-scope*", "*r19h-fast*", "*r19h-record*", "*r19h-io*", "*r19h-ms*", "*r19h-exact*")


class StartHost(Host):
    core = staticmethod(start_core)

    def setUp(self):
        super().setUp()
        self.clock = 0
        self.g.update(dict.fromkeys(SCOPE))
        self.g.update({"*r19g-proved*": None, "*r19g-defs*": None, "*c3d-g6b-record-cache*": None,
                       "getvar": self.getvar, "*c3d-bi-timing*": None})

    def getvar(self, name):
        self.clock += 5
        return self.clock

    def calls(self, *names):
        """Count the calls of these functions inside one action."""
        count, apply = dict.fromkeys(names, 0), Runtime._apply

        def wrap(vm, name, args):
            if isinstance(name, str) and name in count:
                count[name] += 1
            return apply(vm, name, args)
        self.enterContext(patch.object(Runtime, "_apply", wrap))
        return count


class DefinitionTests(StartHost):
    def setUp(self):
        super().setUp()
        self.g["*r19h-fast*"] = TRUE

    def canonical(self, value):
        return self.call("c3d-g6b-canonical", cells.deep(value))

    def agree(self, live, saved):
        """The new comparison must answer exactly as the general typed one."""
        fast = self.call("c3d-r19h-definition-p", live, saved) is TRUE
        self.assertEqual(fast, self.call("c3d-au1-same-p", live, saved) is TRUE)
        self.assertEqual(fast, exact(live) == exact(saved))
        return fast

    def test_equal_definitions_from_drawing_and_ledger(self):
        for seed in range(4):
            tree = definition("A", seed, 60, definition("B", seed+9, 45, definition("C", 3, 2)))
            self.assertTrue(self.agree(self.canonical(tree), self.canonical(tree)))
        self.assertTrue(self.agree(None, None))

    def test_text_rows_are_not_walked_one_by_one(self):
        cost = []
        for rows in (40, 400):
            tree = ["A", [cons(0, "BLOCK")], [[[cons(1, f"sat {i}") for i in range(rows)], None]]]
            live, saved = self.canonical(tree), self.canonical(tree)
            count = self.calls("c3d-au1-same-p")
            self.assertEqual(self.call("c3d-r19h-definition-p", live, saved), TRUE)
            cost.append(count["c3d-au1-same-p"])
        self.assertEqual(cost[0], cost[1])

    def test_every_single_difference_is_found_on_either_side(self):
        base = definition("A", 5, 50, definition("B", 6, 40))
        raw = base[2][0][0]
        at = {code: next(i for i, r in enumerate(raw) if not isinstance(r, list) and r.car == code) for code in (70, 1, 40)}
        put = lambda i, row: [base[0], base[1], [[[*raw[:i], row, *raw[i+1:]], base[2][0][1]], base[2][1]]]
        n, t, x = (raw[at[c]].cdr for c in (70, 1, 40))
        inner = base[2][0][1]

        def nested(code, new):
            rows = inner[2][0][0]
            i = next(i for i, r in enumerate(rows) if not isinstance(r, list) and r.car == code)
            rows = [*rows[:i], new(rows[i]), *rows[i+1:]]
            return [*base[:2], [[raw, [*inner[:2], [[rows, *inner[2][0][1:]], *inner[2][1:]]]], *base[2][1:]]]
        changed = {
            "integer value": put(at[70], cons(70, n+1)), "integer as real": put(at[70], cons(70, float(n))),
            "code as real": put(at[70], cons(70., n)), "text code as real": put(at[1], cons(1., t)),
            "text": put(at[1], cons(1, t + "x")), "text code": put(at[1], cons(3, t)), "real": put(at[40], cons(40, x+1e-9)),
            "nested": [*base[:2], [[raw, definition("B", 7, 40)], base[2][1]]], "nested gone": [*base[:2], [[raw, None], base[2][1]]],
            "nested integer as real": nested(70, lambda r: cons(70, float(r.cdr))),
            "nested text code as real": nested(1, lambda r: cons(1., r.cdr)),
            "one row less": [*base[:2], [[raw[:-1], base[2][0][1]], base[2][1]]], "name": ["B", *base[1:]],
            "table row type": [base[0], [cons(0, "BLOCK"), cons(2, "A"), [10, 0, 0., 0.]], base[2]],
            "last object gone": [*base[:2], base[2][:1]], "two rows swapped": [*base[:2], [[[raw[1], raw[0], *raw[2:]], base[2][0][1]], base[2][1]]]}
        first = self.canonical(base)
        for name, other in changed.items():
            with self.subTest(name):
                other = self.canonical(other)
                self.assertFalse(self.agree(first, other))
                self.assertFalse(self.agree(other, first))
                self.assertFalse(self.agree(None, other))
                self.assertFalse(self.agree(other, None))

    def test_a_saved_value_of_another_shape_is_refused_not_an_error(self):
        live = self.canonical(definition("A", 5, 40))
        for saved in (1, "text", [1], [1, 2, 3], [live], [live[0], live[1], 7], [live[0], live[1], [7]], [live[0], live[1], [[7, None]]]):
            with self.subTest(str(saved)[:30]):
                self.assertFalse(self.agree(live, cells.deep(saved)))

    def test_rows_that_are_no_lists_are_compared_the_old_way(self):
        for rows in ([7]*40, [cons(1, "a")]*39 + ["text"]):
            self.assertEqual(self.call("c3d-r19h-rows-p", cells.deep(rows), cells.deep(rows)), TRUE)
            self.assertIsNone(self.call("c3d-r19h-rows-p", cells.deep(rows), cells.deep([*rows[:-1], 8.])))

    def test_random_type_changes(self):
        pick = Random(1)
        rows = [cons(pick.choice((1, 70, 40)), "x") for _ in range(40)]
        rows = [cons(r.car, {1: f"t{i}", 70: i, 40: float(i)}[r.car]) for i, r in enumerate(rows)]
        first = self.canonical(["A", None, [[rows, None]]])
        for i, r in enumerate(rows):
            swapped = [cons(float(r.car), r.cdr)] + ([cons(r.car, float(r.cdr) if isinstance(r.cdr, int) else int(r.cdr))]
                                                     if not isinstance(r.cdr, str) else [])
            for row in swapped:
                self.assertFalse(self.agree(first, self.canonical(["A", None, [[[*rows[:i], row, *rows[i+1:]], None]]])))

    def test_codes_without_bitwise_not_and_calls_outside_the_start(self):
        tree = definition("A", 5, 60)
        live, saved = self.canonical(tree), self.canonical(tree)
        real = self.canonical([*tree[:2], [[[cons(0., "3DSOLID"), *tree[2][0][0][1:]], None], tree[2][1]]])
        self.g["~"] = lambda value: ~int(value)
        self.assertTrue(self.agree(live, saved))
        self.assertFalse(self.agree(live, real))
        self.g["*r19h-fast*"] = None
        count = self.calls("c3d-r19h-rows-p")
        self.assertTrue(self.agree(live, saved))
        self.assertEqual(count["c3d-r19h-rows-p"], 0)


class RecordTests(StartHost):
    """The first read takes every type, later ones every code and value."""
    def setUp(self):
        super().setUp()
        self.live = ledger()
        self.value_edits, self.type_edits = edits(ledger())
        # The reader itself refuses another object kind; change a stored text instead.
        self.value_edits["text"] = [cons(1, "texT") if r.car == 1 else r for r in ledger()]
        self.g.update({"*r19h-scope*": TRUE, "c3d-r19d-ledger-link": lambda: "record",
                       "entget": lambda *_: cells.deep(self.live), "namedobjdict": lambda: Ename("nod"),
                       "dictsearch": lambda *_: cells.deep(self.live), "c3d-g6b-envelope": self.envelope})
        self.live.insert(1, cons(330, Ename("nod")))
        self.decoded = 0

    def envelope(self, raw):
        self.call("c3d-g6b-unpack", raw)
        self.decoded += 1
        return cells.deep(["C3D_G6_LEGACY_V1", [cons(Sym("schema"), 1)]])

    def run_part(self, key, fn, *args):
        return self.call("c3d-r19h-run", Sym(key), Sym(fn), list(args) or None)

    def start(self):
        self.g["c3d-g6n-unpack"] = lambda payload: cells.deep([["value", len(payload)]])
        # A record of an earlier command, proved there.
        self.call("c3d-g6b-record", cells.deep(self.live))
        return self.run_part("source", "c3d-r19h-source")

    def edited(self, table):
        for name, rows in table.items():
            yield name, [rows[0], cons(330, Ename("nod")), *rows[1:]]

    def test_a_changed_first_read_is_decoded_and_checked_anew(self):
        for table in (self.value_edits, self.type_edits):
            for name, rows in self.edited(table):
                with self.subTest(name):
                    self.live = [ledger()[0], cons(330, Ename("nod")), *ledger()[1:]]
                    self.g.update({"*c3d-g6b-record-cache*": None, "*c3d-g6b-unpack-cache*": None})
                    self.start()
                    before, self.live = self.decoded, rows
                    self.run_part("source", "c3d-r19h-source")
                    self.assertEqual(self.decoded, before+1)

    def test_an_unchanged_first_read_uses_both_caches(self):
        raw, record = self.start()
        self.assertEqual(self.decoded, 1)
        self.assertIs(self.g["*r19h-record*"], raw)
        self.assertEqual(record[0].cdr, 1)

    def test_a_decoded_value_of_another_record_is_checked_with_types_too(self):
        self.start()
        other = next(rows for name, rows in self.edited(self.type_edits) if name == "integer value as real")
        value = cells.deep(["other"])
        self.g["*c3d-g6b-unpack-cache*"] = cells.deep([Ename("space"), other])+[value]
        self.run_part("source", "c3d-r19h-source")
        self.assertIsNot(self.g["*c3d-g6b-unpack-cache*"][2], value)
        self.assertIs(self.g["*c3d-g6b-unpack-cache*"][1], self.g["*r19h-record*"])

    def test_a_later_read_gives_the_proved_record_or_itself(self):
        raw, _ = self.start()
        self.assertIs(self.run_part("open", "c3d-g6b-raw"), raw)
        for name, rows in self.edited(self.value_edits):
            with self.subTest(name):
                self.live = rows
                got = self.run_part("open", "c3d-g6b-raw")
                self.assertIsNot(got, raw)
                self.assertEqual(exact(got), exact(rows))
        # Approved: only a type differs. The commit receives the proved record.
        for name, rows in self.edited(self.type_edits):
            with self.subTest(name):
                self.live = rows
                self.assertIs(self.run_part("open", "c3d-g6b-raw"), raw)
                self.g["*r19c-io-cache*"] = None
                self.assertIsNone(self.call("c3d-g6n-flat-equal-p", self.call("c3d-g6b-raw"), raw))
        self.live = None
        self.assertIsNone(self.run_part("open", "c3d-g6b-raw"))

    def test_outside_the_start_every_read_is_a_new_object(self):
        raw, _ = self.start()
        self.assertIsNot(self.call("c3d-g6b-raw"), raw)
        self.g["*r19h-scope*"] = None
        self.assertIsNot(self.run_part("open", "c3d-g6b-raw"), raw)
        again, _ = self.run_part("source", "c3d-r19h-source")
        self.assertIsNot(again, raw)
        self.assertIs(self.g["*r19h-record*"], raw, "another command never moves the proved record")


class ScopeTests(StartHost):
    INSIDE = ("*r19h-fast*", "*r19b-io*", "*r19c-io*", "*c3d-bi-timing*")

    def setUp(self):
        super().setUp()
        for name in (*self.INSIDE, "*r19e-still*", "*r19e-stored*", "*r19g-proved*"):
            self.g[name] = None

    def value(self, name):
        return next((f[Sym(name)] for f in reversed(self.vm.frames) if name in f), None)

    def test_the_switches_hold_for_one_part_only(self):
        self.g.update({"*r19h-scope*": TRUE, "*r19h-record*": "proved"})
        seen = []

        def work(arg):
            seen.append([self.value(x) for x in self.INSIDE] + [self.value("*r19g-proved*"), self.value("*r19e-still*")])
            self.call("c3d-bi-time", Sym("guard"), None)
            return arg
        self.g["work"] = work
        run = lambda key, x: self.call("c3d-r19h-run", Sym(key), Sym("work"), [x])
        self.assertEqual([run("verify", 7), run("verify", 8), run("open", None)], [7, 8, None])
        self.assertEqual(seen, [[TRUE]*4 + ["proved", None]]*3)
        self.assertEqual([self.g[x] for x in self.INSIDE], [None]*4)
        ms = {str(x.car): x.cdr for x in self.g["*r19h-ms*"]}
        self.assertEqual(set(ms), {"verify", "open"})
        self.assertGreater(ms["verify"], ms["open"])
        guard = next(x for x in self.g["*r19h-io*"] if isinstance(x, list) and x[0] == "guard")
        self.assertEqual(next(x.cdr for x in guard[1:] if x.car == "calls"), 3)

    def test_a_failed_part_restores_every_switch(self):
        self.g["*r19h-scope*"] = TRUE

        def work():
            raise ValueError("stopped")
        self.g["work"] = work
        with self.assertRaisesRegex(ValueError, "stopped"):
            self.call("c3d-r19h-run", Sym("open"), Sym("work"), None)
        self.assertEqual([self.value(x) for x in self.INSIDE], [None]*4)
        self.assertIsNone(self.g["*r19h-io*"])

    def test_without_the_scope_it_is_a_plain_call(self):
        self.g["work"] = lambda *args: [*args, self.value("*r19c-io*"), self.value("*r19h-fast*")]
        self.assertEqual(self.call("c3d-r19h-run", Sym("verify"), Sym("work"), [1, 2]), [1, 2, None, None])
        self.assertIsNone(self.g["*r19h-ms*"])


class ExactTests(StartHost):
    """One decoded value is encoded again once, and only that very object skips it."""
    def setUp(self):
        super().setUp()
        self.g["*r19h-fast*"] = TRUE
        self.data = cells.deep(["value", 1, 2.5, ["text"]])
        payload = self.call("c3d-g6n-pack", self.data)
        self.raw = cells.deep([cons(-1, Ename("record")), cons(0, "XRECORD"), cons(100, "AcDbXrecord"), cons(280, 1), *payload])
        self.g["*c3d-g6b-unpack-cache*"] = cells.Cells([Ename("space"), self.raw, self.data])
        self.count = self.calls("c3d-g6n-pack")

    def packs(self, data, raw):
        self.count["c3d-g6n-pack"] = 0
        return self.call("c3d-r19e-exact-p", data, raw), self.count["c3d-g6n-pack"]

    def test_the_second_check_of_the_same_objects(self):
        self.assertEqual([self.packs(self.data, self.raw) for _ in range(3)], [(TRUE, 1), (TRUE, 0), (TRUE, 0)])
        # Equal copies are other objects.
        self.assertEqual(self.packs(self.data, cells.deep(self.raw)), (TRUE, 1))
        self.assertEqual(self.packs(cells.deep(self.data), self.raw), (TRUE, 1))
        self.g["*r19h-fast*"] = None
        self.packs(self.data, self.raw)
        self.assertEqual(self.packs(self.data, self.raw), (TRUE, 1), "other commands encode as before")

    def test_a_value_that_differs_from_the_proved_one_by_type_is_encoded(self):
        self.assertEqual(self.packs(self.data, self.raw), (TRUE, 1))
        other = cells.deep(["value", 1., 2.5, ["text"]])
        self.g["*c3d-g6b-unpack-cache*"] = cells.Cells([Ename("space"), self.raw, other])
        self.assertEqual(self.packs(other, self.raw), (None, 1))

    def test_a_refused_value_is_never_remembered(self):
        for bad in (["value", 1, 2.5, ["texT"]], ["value", 1., 2.5, ["text"]]):
            bad = cells.deep(bad)
            self.g["*c3d-g6b-unpack-cache*"] = cells.Cells([Ename("space"), self.raw, bad])
            self.assertEqual([self.packs(bad, self.raw) for _ in range(2)], [(None, 1), (None, 1)])
            self.assertIsNone(self.g["*r19h-exact*"])


if __name__ == "__main__":
    from unittest import main
    main()
