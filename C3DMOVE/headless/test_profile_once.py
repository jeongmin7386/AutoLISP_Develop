"""R19G: the types of a ledger record are proved once, a definition is encoded once."""
from math import inf
from random import Random
from unittest.mock import patch

import cells
from full_drawing import Ename
from lisp import Runtime, Sym, TRUE, cons
from once import once_core
from steady import steady_core
from test_collision import record
from test_profile_quick import BothCores, exact
from test_profile_steady import Host


def ledger(count=60):
    """Rows of a stored record: header, then the five kinds of token."""
    rows = [cons(-1, Ename("record")), cons(0, "XRECORD"), cons(100, "AcDbXrecord"), cons(280, 1)]
    kinds = (cons(90, 2), cons(91, 7), cons(90, 3), cons(40, 2.), cons(90, 4), cons(1, "text"), cons(92, 3))
    return rows + [kinds[i % len(kinds)] for i in range(count)]


def edits(rows):
    """Every way one row may differ: (what EQUAL sees, what only TYPE sees)."""
    last = len(rows) - 1
    number = next(i for i in range(last, 0, -1) if rows[i].car == 91)
    real = next(i for i in range(last, 0, -1) if rows[i].car == 40)
    put = lambda i, row: [*rows[:i], row, *rows[i+1:]]
    return ({"value": put(number, cons(91, 8)), "real value": put(real, cons(40, 2.0000001)),
             "text": put(1, cons(0, "XRECORE")), "code": put(number, cons(92, 7)), "shorter": rows[:-1],
             "longer": [*rows, rows[-1]], "value kind": put(number, cons(91, "7")), "no value": put(number, cons(91, None)),
             "order": [*rows[:number-1], rows[number], rows[number-1], *rows[number+1:]]},
            {"integer value as real": put(number, cons(91, 7.)), "real value as integer": put(real, cons(40, 2)),
             "code as real": put(number, cons(91., 7))})


class RecordTypeTests(Host):
    core = staticmethod(once_core)

    def setUp(self):
        super().setUp()
        self.g["*r19g-proved*"] = None
        self.rows = cells.deep(ledger())
        self.value_edits, self.type_edits = edits(ledger())

    def same(self, live, ref=None):
        return self.call("c3d-g6n-flat-equal-p", cells.deep(live), self.rows if ref is None else ref) is TRUE

    def refused(self, cases, expected=True):
        for name, rows in cases.items():
            with self.subTest(name):
                self.assertEqual(self.same(rows), not expected)
                self.assertEqual(self.call("c3d-g6n-flat-equal-p", self.rows, cells.deep(rows)) is TRUE, not expected)

    def test_a_new_record_is_compared_with_every_type(self):
        self.assertTrue(self.same(ledger()))
        self.refused(self.value_edits)
        self.refused(self.type_edits)

    def test_a_proved_record_still_compares_every_code_and_value(self):
        self.call("c3d-r19g-prove", self.rows)
        self.assertTrue(self.same(ledger()))
        self.refused(self.value_edits)
        # The one approved difference: a later read of this record repeats no TYPE.
        self.refused(self.type_edits, expected=False)

    def test_an_equal_record_that_is_not_the_proved_object_keeps_all_types(self):
        self.call("c3d-r19g-prove", self.rows)
        self.rows = cells.deep(ledger())
        self.refused(self.type_edits)
        # The payload is another list than its record.
        self.call("c3d-r19g-prove", self.rows)
        payload = self.call("c3d-g6n-payload", self.rows)
        for name, rows in self.type_edits.items():
            with self.subTest(name):
                self.assertFalse(self.same(rows[4:], payload))
        self.assertTrue(self.same(ledger()[4:], payload))

    def test_only_a_later_record_replaces_the_proved_one(self):
        other = cells.deep([*ledger(), cons(90, 1)])
        self.call("c3d-r19g-prove", self.rows)
        self.call("c3d-r19g-prove", None)
        self.assertIs(self.g["*r19g-proved*"], self.rows)
        self.call("c3d-r19g-prove", other)
        self.assertIs(self.g["*r19g-proved*"], other)
        self.refused(self.type_edits)

    def test_nothing_is_proved_outside_the_commit_or_after_recovery(self):
        def outside():
            self.g["*r19c-io*"] = None

        def recovery():
            self.call("c3d-r19e-stop")
        for name, leave in (("outside", outside), ("recovery", recovery)):
            for late in (False, True):
                with self.subTest(name, proved_before=late):
                    self.g.update({"*r19c-io*": TRUE, "*r19e-still*": None, "*r19g-proved*": None})
                    if late:
                        self.call("c3d-r19g-prove", self.rows)
                        self.assertIs(self.g["*r19g-proved*"], self.rows)
                    leave()
                    if not late:
                        self.call("c3d-r19g-prove", self.rows)
                        self.assertIsNone(self.g["*r19g-proved*"])
                    self.refused(self.type_edits)
        del self.g["*r19c-io*"], self.g["*r19g-proved*"]
        self.call("c3d-r19g-prove", self.rows)
        self.assertNotIn("*r19g-proved*", self.g)

    def test_codes_are_proved_by_bitwise_not_only_where_it_refuses_reals(self):
        proof = lambda codes: self.call("c3d-r19g-ints-p", codes)
        self.assertEqual(proof([90, 1, -3, 0]), TRUE)
        for codes in ([90., 1], [1, 90.], [1.5], [1, "a"], [None], None):
            self.assertIsNone(proof(codes), codes)
        self.assertEqual(self.call("c3d-r19c-row-types", self.rows)[0], TRUE)
        # An AutoCAD that rounds a real here must not prove anything.
        self.g["~"] = lambda value: ~int(value)
        self.assertIsNone(proof([90, 1]))
        self.assertEqual(set(self.call("c3d-r19c-row-types", self.rows)[0]), {"int"})
        self.assertTrue(self.same(ledger()))
        self.refused(self.type_edits)
        self.refused(self.value_edits)

    def test_the_guard_and_the_stored_record_prove_their_own_reads(self):
        """Both callers prove the live object that the context then holds."""
        live = {"rows": ledger()}
        self.g.update({"c3d-g6b-raw": lambda: cells.deep(live["rows"]), "c3d-g6b-all-bodies": lambda: None,
                       "c3d-g6b-environment": lambda: None, "getvar": lambda _: 0, "c3d-bi-clock": lambda: None,
                       "c3d-g6b-record": lambda raw: record(handles=None), "c3d-g6n-fail": self.fail_guard,
                       "*c3d-g6b-context*": cells.deep(record(raw=ledger(), env=None, open=None, blocked=None,
                                                          bodies=None, outside=None))})
        live["rows"] = self.type_edits["integer value as real"]
        with self.assertRaisesRegex(ValueError, "BIND_LEDGER_CHANGED"):
            self.call("c3d-g6b-guard")
        self.assertIsNone(self.g["*r19g-proved*"], "a refused record is never proved")
        live["rows"] = ledger()
        self.call("c3d-g6b-guard")
        self.assertIs(self.g["*r19g-proved*"], self.call("c3d-get", Sym("raw"), self.g["*c3d-g6b-context*"]))
        stored = cells.deep(ledger(80))
        self.call("c3d-r19e-stored", stored, stored)
        self.assertIs(self.g["*r19g-proved*"], stored)

    @staticmethod
    def fail_guard(reason):
        raise ValueError(reason)


def definition(name, seed=1, rows=40, child=None):
    """One block as C3D-PD-BLOCK-TREE returns it: name, table row, objects."""
    pick = Random(seed)
    raw = [cons(0, "3DSOLID"), cons(330, [Sym("handle"), "1F"]), cons(5, "2A"), [10, 1., 2, -0.]]
    raw += [pick.choice((cons(1, "sat " + str(pick.random())*pick.randint(1, 14)), cons(40, pick.random()),
                         cons(70, pick.randint(0, 9)), cons(3, ""), cons(290, 1))) for _ in range(rows)]
    return [name, [cons(0, "BLOCK"), cons(2, name), [10, 0., 0., 0.]], [[raw, child], [[cons(0, "LINE"), cons(8, "0")], None]]]


def envelope(vm, *definitions):
    """The value C3D-R19B-IO-PACK encodes; definitions stand at depth 3."""
    bodies = [record(id=str(i), handle=f"3{i}", raw=[cons(-1, Ename("e")), cons(0, "INSERT"), cons(41, 1.)],
                     definition=x, pose=[[1., 0., 0.], [0., 1., 0.]]) for i, x in enumerate(definitions)]
    proof = vm.call("c3d-g6b-proof", cells.deep(bodies))
    return cells.deep(["C3D_G6_LEGACY_V1", None, None]) + [proof] + cells.deep([1, [1e-7, 1e-9], None])


class DefinitionTests(BothCores):
    kinds = steady_core, once_core

    def setUp(self):
        super().setUp()
        self.old, self.new = self.cores
        for vm in self.cores:
            vm.globals.update({"*r19g-defs*": None, "*r19c-io*": TRUE, "*r19c-io-cache*": None, "*r19d-live*": None,
                               "*c3d-rp-pack-cache*": None, "*c3d-rp-pack-active*": None,
                               "vl-catch-all-apply": self.catch(vm),
                               "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None})

    @staticmethod
    def catch(vm):
        def call(fn, args):
            try:
                return vm.call(fn, *(args or []))
            except ValueError as error:
                return error
        return call

    def payload(self, vm, *definitions):
        return exact(vm.call("c3d-g6n-pack", envelope(vm, *definitions)))

    def both(self, *definitions):
        old, new = (self.payload(vm, *definitions) for vm in self.cores)
        self.assertEqual(new, old)
        return new

    def known(self):
        return self.new.globals["*r19g-defs*"]

    def work(self, *definitions):
        """How many nodes the encoder and the canonical form visit."""
        count, apply = [0, 0], Runtime._apply

        def counted(vm, name, args):
            if name in ("c3d-g6n-encode-node", "c3d-g6b-canon-node"):
                count[name == "c3d-g6b-canon-node"] += 1
            return apply(vm, name, args)
        with patch.object(Runtime, "_apply", counted):
            payload = self.payload(self.new, *definitions)
        return payload, count

    def test_the_stream_is_identical_and_the_second_one_walks_no_definition(self):
        a, b = definition("A", 1, 400), definition("B", 2, 300, definition("C", 3))
        for fast in (TRUE, None):
            with self.subTest(inside_commit=bool(fast)):
                self.new.globals.update({"*r19g-defs*": None, "*r19c-io*": fast})
                first, before = self.work(a, b)
                self.assertEqual(first, self.payload(self.old, a, b))
                second, after = self.work(a, b)
                self.assertEqual(second, first)
                self.assertEqual(len(first), len(self.both(b, a)))
                self.assertGreater(before[0], after[0]*8)
                self.assertGreater(before[1], after[1]*8)
                small = definition("A", 1, 1), definition("B", 2, 1)
                self.payload(self.new, *small)
                self.assertEqual(self.work(*small)[1], after, "the work left does not depend on the definitions")

    def test_every_changed_definition_is_encoded_again(self):
        base = definition("A", 5)
        first = self.both(base)
        raw = base[2][0][0]
        number, text = (next(i for i, r in enumerate(raw) if not isinstance(r, list) and r.car == code) for code in (70, 1))
        put = lambda i, row: [base[0], base[1], [[[*raw[:i], row, *raw[i+1:]], None], base[2][1]]]
        changed = {
            "value": put(number, cons(70, 77)), "type": put(number, cons(70, float(raw[number].cdr))),
            "text": put(text, cons(1, raw[text].cdr + "x")), "code type": put(number, cons(70., raw[number].cdr)),
            "minus zero": put(3, [10, 1., 2, 0.5]), "child": [*base[:2], [[raw, definition("D", 9)], base[2][1]]],
            "table row": [base[0], [*base[1], cons(70, 2)], base[2]], "object order": [*base[:2], base[2][::-1]],
            "one object less": [*base[:2], base[2][:1]]}
        for name, other in changed.items():
            with self.subTest(name):
                self.assertNotEqual(self.both(other), first)
                self.assertEqual(len(self.known()), 1, "the older state of a block makes room")
                self.assertEqual(self.both(base), first)

    def test_equal_definitions_of_two_blocks_stay_apart(self):
        a, b = definition("A", 5), definition("B", 5)
        self.assertNotEqual(self.both(a, b), self.both(b, a))
        self.both(a, a)
        self.assertEqual([x[0][0] for x in self.known()], ["A", "B"])

    def test_the_table_keeps_the_eight_newest(self):
        names = "ABCDEFGHIJK"
        self.both(*(definition(x, ord(x)) for x in names))
        self.assertEqual("".join(x[0][0] for x in self.known()), names[:2:-1])
        self.both(*(definition(x, ord(x)) for x in names))
        self.assertEqual(len(self.known()), 8)

    def test_only_the_identical_canonical_object_takes_the_known_tokens(self):
        value = envelope(self.new, definition("A", 5))
        first = exact(self.new.call("c3d-g6n-pack", value))
        row = self.known()[0]
        # Mark the kept tokens. An equal copy must not use them.
        self.new.globals["*r19g-defs*"] = cells.Cells([cells.Cells([row[0], row[1], cells.deep([cons(1, "MARK")])])])
        self.assertEqual(exact(self.new.call("c3d-g6n-pack", cells.deep(value))), first)
        self.assertIn(exact(cons(1, "MARK")), exact(self.new.call("c3d-g6n-pack", value)))
        # The same object at another depth is encoded as usual.
        for value in (row[1], cells.Cells([row[1]]), cells.Cells([cells.Cells([row[1]])])):
            self.assertEqual(exact(self.new.call("c3d-g6n-pack", value)), exact(self.old.call("c3d-g6n-pack", value)))

    def test_a_refused_definition_is_never_kept_as_encoded(self):
        bad = definition("A", 5)
        with self.assertRaisesRegex(ValueError, "BIND_SOURCE_NUMBER"):
            self.payload(self.new, [*bad, inf])
        self.assertIsNone(self.known())
        value = envelope(self.new, bad)
        canonical = self.known()[0][1]
        canonical.append(Sym("unknown"))
        with self.assertRaisesRegex(ValueError, "STORE_TYPE"):
            self.new.call("c3d-g6n-pack", value)
        self.assertIsNone(self.known()[0][2])

    def test_the_size_limit_counts_the_reused_tokens(self):
        def smaller(form):
            if isinstance(form, list):
                return [smaller(x) for x in form]
            return 900 if type(form) is int and form == 100000 else form
        for vm in self.cores:
            params, body = vm.functions["c3d-g6n-pack"]
            self.enterContext(patch.dict(vm.functions, {"c3d-g6n-pack": (params, smaller(body))}))
        a, b = definition("A", 1, 80), definition("B", 2, 80)
        self.both(a)
        self.both(b)
        for vm in (self.old, self.new, self.new):
            with self.assertRaisesRegex(ValueError, "STORE_SIZE"):
                self.payload(vm, a, b)

    def test_nesting_ends_at_the_same_depth(self):
        def outcome(vm, value):
            try:
                return self.payload(vm, value)
            except ValueError as error:
                return str(error)
        # Canonical depth 24 ends first. A smaller encoder limit shows its own depth.
        for limit in (32, 14):
            for vm in self.cores:
                params, body = vm.functions["c3d-g6n-encode-node"]
                smaller = lambda form: [smaller(x) for x in form] if isinstance(form, list) else \
                    limit if type(form) is int and form == 32 else form
                self.enterContext(patch.dict(vm.functions, {"c3d-g6n-encode-node": (params, smaller(body))}))
            results = set()
            for depth in range(1, 28):
                value = 1
                for _ in range(depth):
                    value = [value]
                self.new.globals["*r19g-defs*"] = None
                old, new = (outcome(vm, ["A", value]) for vm in self.cores)
                self.assertEqual(new, old, (limit, depth))
                results.add(old if isinstance(old, str) else "stored")
            self.assertEqual(results, {"stored", "BIND_SOURCE_BUDGET" if limit == 32 else "STORE_DEPTH"}
                             | ({"BIND_SOURCE_BUDGET"} if limit == 14 else set()))

    def test_a_body_without_a_definition_is_unchanged(self):
        self.both(None, definition("A", 1), None)
        self.assertEqual(len(self.known()), 1)


if __name__ == "__main__":
    from unittest import main
    main()
