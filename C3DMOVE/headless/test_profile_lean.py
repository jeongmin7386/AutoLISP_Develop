"""R19P: guards that a full one follows before the next write, and the record that a commit has encoded itself."""
from unittest import TestCase, TestSuite
from unittest.mock import patch

import build_profile_lean
import cells
import test_profile_once as once
import test_profile_steady as steady
from full_drawing import Ename
from lisp import Runtime, Sym, TRUE, Unsupported, cons
from onlean import lean_core
from ontyped import typed_core
from test_profile_quick import exact

AHEAD, STILL, OWN, KNOWN, CACHE = "c3d-r19p-ahead", "*r19e-still*", "*r19p-own*", "*r19g-defs*", "*r19c-io-cache*"
GUARD = Sym("c3d-g6b-guard")


def forms(tree, name):
    """All calls of one function in a definition."""
    if isinstance(tree, (list, tuple)):
        if tree and tree[0] == name:
            yield tree
        for part in tree:
            yield from forms(part, name)


class SourceTests(TestCase):
    """The approval names its places. They stand here once more."""
    def test_which_functions_differ_from_r19o(self):
        old, new = typed_core().functions, lean_core().functions
        plain = lambda form: repr(form).replace("R19O", "R19P")
        self.assertEqual(set(old) - set(new), set())
        self.assertEqual({str(name) for name in set(new) - set(old)}, set(build_profile_lean.LEAN_REQUIRED))
        self.assertEqual({str(name) for name in old if plain(old[name]) != plain(new[name])}, {
            "c3d-ci-commit", "c3d-g6-motion-frame-backend", "c3d-g6b-io-core", "c3d-g6b-apply-poses",
            "c3d-g6b-sync-publish", "c3d-g6b-guard", "c3d-r19e-moved", "c3d-r19e-still-p",    # The guards.
            "c3d-r19b-io-pack", "c3d-g6b-store-write",                                        # Two reads of the record.
            "c3d-jm-events-run", "c3d-orbit-resume", "c3d-r19i-check", "c3d-r19i-report", "c3d-ik-events",  # The click.
            "c3d-g6n-pack", "c3d-r19g-splice", "c3d-g6b-unpack", "c3d-bi-time", "c3d-r19c-commit"})  # The own record.

    def test_the_places(self):
        places = lambda name: {str(fn): [[str(x[1]) for x in form[1:3]] for form in forms(body, name)]
                               for fn, body in lean_core().functions.items() if any(forms(body, name))}
        observe, check = "c3d-g6-motion-observe", "c3d-g6b-frame-check"
        self.assertEqual(places(AHEAD), {
            "c3d-ci-commit": [["all", "c3d-g6u-verify"]],
            "c3d-g6-motion-frame-backend": [["all", observe]]*2,      # BEGIN and APPLY.
            "c3d-g6b-io-core": [["all", check]], "c3d-g6b-apply-poses": [["all", GUARD]],
            "c3d-g6b-sync-publish": [["solids", GUARD]]})
        kept = {str(fn): [str(form[1][1]) for form in forms(body, "c3d-r19e-keep")]
                for fn, body in lean_core().functions.items() if any(forms(body, "c3d-r19e-keep"))}
        self.assertEqual(kept, {"c3d-g6-motion-frame-backend": [observe], "c3d-g6b-begin": [check],
                                "c3d-g6b-publish": ["c3d-fio-frame-capture"], "c3d-g6b-sync-publish": [GUARD]})

    def test_the_click_has_no_check_of_its_own_and_the_orbit_keeps_it(self):
        users = {str(fn) for fn, body in lean_core().functions.items() if any(forms(body, "c3d-r19i-check"))}
        self.assertEqual(users, {"c3d-orbit-resume"})

    def test_what_a_commit_notes_is_local_to_it(self):
        params = lambda name: set(map(str, lean_core().functions[Sym(name)][0]))
        self.assertLessEqual({STILL, "*r19e-stored*", "*r19g-proved*", OWN}, params("c3d-r19c-commit"))
        self.assertIn("*r19p-ahead*", params(AHEAD))
        self.assertIn("*r19p-marks*", params("c3d-g6n-pack"))
        for name in ("*r19p-ahead*", "*r19p-marks*", OWN, "*r19i-check*"):
            self.assertIsNone(lean_core().globals.get(name))


class KeptGuardTests(steady.GuardTests):
    """The places of R19F: right behind a full guard, with no outside call in between. All cases as before."""
    core = staticmethod(lean_core)

    def setUp(self):
        super().setUp()
        # Since R19G a guard also counts a record whose types it has proved.
        self.g["c3d-bi-time"] = lambda key, _: str(key) == "record-types" or self.timers.append(str(key))


class AheadTests(KeptGuardTests):
    """The places of R19P. The cases of R19F run in KeptGuardTests."""
    def guard(self, mark="all"):
        self.reads.clear()
        self.timers.clear()
        value = self.call(AHEAD, Sym(mark), GUARD, None) if mark else self.call(GUARD)
        self.kept = not self.reads
        self.assertEqual(self.timers, [steady.KEPT] if self.kept else ["guard"])
        return value

    def test_only_a_marked_guard_behind_a_full_one_reads_nothing(self):
        for mark in ("all", "solids"):
            with self.subTest(mark):
                self.g[STILL] = None
                self.guard(mark)
                self.assertFalse(self.kept, "the first guard always reads")
                full = self.guard(None)
                self.assertFalse(self.kept, "an unmarked guard always reads")
                for _ in range(3):
                    out = self.guard(mark)
                    self.assertTrue(self.kept)
                    self.assertIs(self.solids_of(out), self.solids_of(full))
                self.guard(None)
                self.assertFalse(self.kept, "the mark ended with its call")

    def solids_of(self, packet):
        return self.call("c3d-get", Sym("all-bodies"), packet)

    def test_outside_calls_in_between_are_allowed_here_only(self):
        full = self.guard(None)
        self.assertEqual(len(self.g[STILL]), 5)
        for _ in range(3):
            self.call("c3d-r19e-moved")
        self.assertEqual(len(self.g[STILL]), 6)
        self.assertIs(self.guard(), full)
        # A place of R19F reads now. That packet counts again for both.
        self.reads.clear()
        fresh = self.call("c3d-r19e-keep", GUARD, None)
        self.assertEqual(self.reads, ["ledger", "bodies"])
        self.assertEqual(len(self.g[STILL]), 5)
        self.reads.clear()
        self.assertIs(self.call("c3d-r19e-keep", GUARD, None), fresh)
        self.assertIs(self.guard(), fresh)
        self.assertEqual(self.reads, [])

    def test_a_replaced_context_object_forces_the_full_read(self):
        same = {"raw": self.live, "bodies": self.solids[:1], "outside": self.solids[1:]}
        for mark, keys in (("all", ("raw", "bodies", "outside")), ("solids", ("bodies", "outside"))):
            for key in keys:
                with self.subTest(mark, key=key):
                    self.guard(None)
                    self.put(key, cells.deep(same[key]))
                    self.guard(mark)
                    self.assertFalse(self.kept, "equal but not the object that was compared with the drawing")

    def test_the_undo_group_may_have_begun_in_between(self):
        full = self.guard(None)
        self.put("open", TRUE)
        self.undo = 8
        self.assertIs(self.guard(), full)
        self.assertTrue(self.kept)
        self.undo = 0
        with self.assertRaisesRegex(ValueError, "BIND_UNDO_OWNERSHIP"):
            self.guard()

    def test_behind_the_stored_record_only_the_solids_are_handed_out(self):
        full = self.guard(None)
        self.live = [cons(90, 7)]
        self.put("raw", self.live)
        out = self.guard("solids")
        self.assertTrue(self.kept)
        self.assertEqual([str(x[0]) for x in out], ["all-bodies"])
        self.assertIs(self.solids_of(out), self.solids_of(full))
        for key in ("record", "bodies"):
            self.assertIsNone(self.call("c3d-get", Sym(key), out), "nothing of the older record")
        self.guard("all")
        self.assertFalse(self.kept, "the older record is of no use elsewhere")

    def test_the_next_full_guard_meets_what_changed_meanwhile(self):
        for change, reason in ((lambda: setattr(self, "live", [cons(90, 2)]), "BIND_LEDGER_CHANGED"),
                               (lambda: self.solids.__setitem__(1, {**self.solids[1]} if isinstance(self.solids[1], dict)
                                else steady.record(id="3A", entity=Ename("3A"), raw=[cons(70, 9)], definition=None)),
                                "BIND_OBJECT_CHANGED")):
            with self.subTest(reason):
                live, solids = self.live, self.solids[:]
                self.guard(None)
                change()
                self.guard()
                self.assertTrue(self.kept)
                with self.assertRaisesRegex(ValueError, reason):
                    self.guard(None)
                self.live, self.solids = live, solids
                self.guard()
                self.assertFalse(self.kept, "a refused guard leaves nothing to stand on")

    def test_the_cheap_checks_still_run(self):
        env = lambda name: setattr(self, "env", steady.record(doc=name))
        for name, edit, back, reason in (
                ("document", lambda: env("two"), lambda: env("one"), "BIND_ENV_CHANGED"),
                ("undo", lambda: setattr(self, "undo", 8), lambda: setattr(self, "undo", 0), "BIND_UNDO_OWNERSHIP"),
                ("blocked", lambda: self.put("blocked", TRUE), lambda: self.put("blocked", None),
                 "BIND_NOT_OPEN_OR_BLOCKED")):
            for mark in ("all", "solids"):
                with self.subTest(name, mark=mark):
                    self.guard(None)
                    edit()
                    with self.assertRaisesRegex(ValueError, reason):
                        self.guard(mark)
                    back()

    def test_nothing_is_kept_outside_a_commit(self):
        for value in (None, "other"):
            self.g["*r19c-io*"] = TRUE
            self.guard(None)
            self.g["*r19c-io*"] = value
            self.guard()
            self.assertFalse(self.kept)
        del self.g["*r19c-io*"], self.g[STILL]
        self.guard()
        self.assertFalse(self.kept)
        self.call("c3d-r19e-moved")
        self.assertNotIn(STILL, self.g)

    def test_nothing_is_kept_once_a_rollback_or_block_began(self):
        self.g.update({"namedobjdict": lambda: Ename("nod"), "entget": lambda *_: None})
        for name in ("c3d-g6b-rollback", "c3d-g6b-block"):
            with self.subTest(name):
                self.g[STILL] = None
                self.guard(None)
                self.call("c3d-r19e-moved")
                try:
                    self.call(name, *([None] if name.endswith("rollback") else []))
                except (ValueError, TypeError, KeyError, AttributeError, Unsupported):
                    pass        # Only its beginning matters here; the double CAD ends it.
                self.g["*c3d-g6b-context*"] = self.context()
                self.assertEqual(self.g[STILL], "off")
                for mark in (None, "all", "solids", "all"):
                    self.guard(mark)
                    self.assertFalse(self.kept)
                    self.call("c3d-r19e-moved")
                    self.assertEqual(self.g[STILL], "off")

    def test_the_mark_does_not_outlive_an_error(self):
        self.guard(None)
        self.env = steady.record(doc="two")
        with self.assertRaises(ValueError):
            self.guard()
        self.assertIsNone(self.g.get("*r19p-ahead*"))


class Records(steady.Host):
    """A commit that encodes the value of its record."""
    core = staticmethod(lean_core)

    def setUp(self):
        super().setUp()
        self.timers = []
        self.publishing = {"*r19c-io*": TRUE, "*r19c-single*": TRUE, "*c3d-rp-pack-active*": TRUE, STILL: None}
        self.g.update({**self.publishing, KNOWN: None, OWN: None, "*r19g-proved*": None,
                       "c3d-bi-time": lambda key, _: self.timers.append(str(key))})

    def value(self, *definitions):
        return cells.Cells(once.envelope(self.vm, *definitions))

    def pack(self, value):
        """Encoded as at the beginning of a commit. Returns the payload and what was proved about it."""
        self.g.update({"*c3d-rp-pack-cache*": None, CACHE: None, OWN: None})
        payload = self.call("c3d-g6n-pack", value)
        return payload, self.g[OWN], [row for row in self.g[CACHE] or [] if row[0] is payload]

    def raw(self, payload):
        return cells.deep([cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")),
                           cons(100, "AcDbXrecord"), cons(280, 1), *payload])

    def same(self, one, other, message="another code, value or type somewhere"):
        """Without the difference of two long lists, which takes minutes to work out."""
        self.assertTrue(exact(one) == exact(other), message)

    def work(self, call, *names):
        """What CALL returns and how often it runs each function."""
        count, apply = dict.fromkeys(names, 0), Runtime._apply

        def counted(vm, name, given):
            if isinstance(name, str) and name in count:
                count[name] += 1
            return apply(vm, name, given)
        with patch.object(Runtime, "_apply", counted):
            return call(), count


class OwnRecordTests(Records):
    A, B = once.definition("A", 1, 60), once.definition("B", 2, 45, once.definition("C", 3))

    def proved(self, value):
        """The types and the value that the commit goes on with are those that it had to work out before."""
        payload, own, known = self.pack(value)
        self.assertIs(own, value)
        (_, types), = known
        self.same(types, self.call("c3d-r19c-row-types", payload), "the types")
        self.same(self.call("c3d-g6n-unpack", cells.deep(payload)), value, "the value")
        return payload

    def unproved(self, value):
        payload, own, known = self.pack(value)
        self.assertEqual((own, known), (None, []))
        return payload

    def test_types_and_value_are_those_of_the_long_way(self):
        value = self.value(self.A, self.B)
        first = self.proved(value)
        self.same(self.proved(value), first)
        self.same(typed_core().call("c3d-g6n-pack", cells.deep(value)), first, "the record of R19O")
        self.proved(self.value(self.B, self.A))
        self.proved(self.value(self.A))
        self.proved(self.value(self.A, self.A))         # Two inserts of one block.
        self.proved([*value[:2], ["a", [1, 2.], cons(1, 2.5), TRUE, None], *value[3:], ["last", -0.5, 7]])

    def test_a_definition_is_decoded_once_per_session(self):
        """Behind that the work does not depend on its length."""
        def cost(rows):
            self.g[KNOWN] = None
            value = self.value(once.definition("A", 1, rows), once.definition("B", 2, rows))
            return [self.work(lambda: self.pack(value), "c3d-r19d-decode", "c3d-g6n-unpack")[1] for _ in range(3)]

        short, long = cost(20), cost(200)
        self.assertEqual([x["c3d-g6n-unpack"] for x in long], [3, 1, 1])
        self.assertGreater(long[0]["c3d-r19d-decode"], 400)
        self.assertEqual(long[1:], short[1:])
        self.assertLess(long[1]["c3d-r19d-decode"], 120)
        self.assertEqual([len(x) for x in self.g[KNOWN]], [4, 4])

    def test_a_changed_definition_starts_anew(self):
        value = self.value(self.A)
        self.proved(value)
        (_, _, tokens, types), = self.g[KNOWN]
        self.assertEqual(len(tokens), len(types))
        self.proved(self.value(once.definition("A", 7, 61)))
        (_, _, other, now), = self.g[KNOWN]
        self.assertEqual((len(other), len(now)), (len(tokens)+len(other)-len(tokens), len(other)))
        self.assertNotEqual(exact(now), exact(types))

    def test_without_kept_definitions_everything_is_worked_out_as_before(self):
        names = [once.definition(chr(65+i), i, 3) for i in range(9)]
        self.proved(self.value(*names[:8]))
        self.unproved(self.value(*names))               # The session keeps eight.
        self.unproved(self.value(self.A, None))         # A body without a definition.
        self.unproved(self.value())
        value = self.value(self.A)
        self.g[KNOWN] = None                            # As after a preparation command in between.
        self.unproved(value)

    def test_only_a_commit_that_publishes_proves_its_record(self):
        value = self.value(self.A, self.B)
        self.proved(value)
        for switch in ({"*r19c-io*": None}, {"*r19c-io*": "other"}, {"*r19c-single*": None}, {STILL: Sym("off")},
                       {"*c3d-rp-pack-active*": None}):
            with self.subTest(switch):
                self.g.update(switch)
                self.unproved(value)
                self.g.update(self.publishing)
        self.proved(value)

    def test_a_kept_encoding_that_does_not_decode_to_its_definition_proves_nothing(self):
        value = self.value(self.A, self.B)
        self.pack(value)
        rows = self.g[KNOWN]
        for edit in (lambda t: cells.deep([cons(91, 5), cons(90, 2)]), lambda t: cells.Cells([*t[:1], *t[2:], t[1]]),
                     lambda t: cells.Cells([cons(t[0].car, t[0].cdr), cons(90, 0), *t])):
            row = rows[0]
            self.g[KNOWN] = cells.Cells([cells.Cells([row[0], row[1], edit(row[2])]), rows[1]])
            try:
                _, own, known = self.pack(value)
            except ValueError as error:
                self.assertRegex(str(error), "^STORE_")     # Refused before anything is written.
            else:
                self.assertEqual((own, known), (None, []))
            self.assertIsNone(self.g[OWN])

    def test_another_value_is_never_taken_for_the_encoded_one(self):
        """The proof itself, with a value that differs from the encoded one in one place."""
        value, taken = self.value(self.A, self.B), []
        plain = Runtime._apply

        def seen(vm, name, given):
            if name == "c3d-r19p-own":
                taken.append((*given, vm.call("cdr", vm._eval(Sym("*g6n-stream*"))) and vm._eval(Sym("*g6n-stream*")),
                              vm._eval(Sym("*r19p-marks*"))))
            return plain(vm, name, given)
        with patch.object(Runtime, "_apply", seen):
            self.pack(value)
        (_, payload, stream, marks), = taken

        def proof(other):
            self.g.update({"*g6n-stream*": stream, "*r19p-marks*": marks, OWN: None, CACHE: None})
            self.call("c3d-r19p-own", other, payload)
            return self.g[OWN]

        self.assertIs(proof(value), value)
        swap = lambda i, x: [*value[:i], x, *value[i+1:]]
        rows = value[3]
        body = lambda i, x: swap(3, cells.Cells([cells.Cells([*rows[0][:i], x, *rows[0][i+1:]]), rows[1]]))
        others = {"head": swap(0, "C3D_G6_LEGACY_V2"), "units": swap(4, 2), "tail": swap(5, [1e-7, 2e-9]),
                  "longer": [*value, None], "handle": body(1, "3F"), "last of a body": body(4, 5),
                  "an equal copy of a definition": body(3, cells.deep(rows[0][3])), "no definition": body(3, None),
                  "one body": swap(3, cells.Cells([rows[0]])), "bodies in another order": swap(3, cells.Cells(rows[::-1])),
                  "no list": 5}
        for name, other in others.items():
            with self.subTest(name):
                self.assertIsNone(proof(other))
                self.assertIsNone(self.g[CACHE])
        self.assertIs(proof(value), value)

    def test_the_cache_of_types_keeps_its_eight_newest_rows(self):
        value = self.value(self.A)
        old = cells.deep([[[cons(90, i)], [TRUE, [Sym("int")], None]] for i in range(8)])
        self.g.update({"*c3d-rp-pack-cache*": None, CACHE: old})
        payload = self.call("c3d-g6n-pack", value)
        self.assertIs(self.g[CACHE][0][0], payload)
        self.assertEqual([x[0] for x in self.g[CACHE][1:]], [x[0] for x in old[:7]])


class StoredRecordTests(Records):
    """What the commit hands out instead of decoding, and when."""
    def stored(self):
        value = self.value(OwnRecordTests.A, OwnRecordTests.B)
        payload = self.pack(value)[0]
        raw = self.raw(payload)
        self.call("c3d-r19e-stored", raw, payload)
        return value, raw

    def unpack(self, raw):
        self.g["*c3d-g6b-unpack-cache*"] = None
        self.timers.clear()
        return self.work(lambda: self.call("c3d-g6b-unpack", raw), "c3d-g6n-unpack")

    def test_the_stored_record_is_not_decoded_again(self):
        value, raw = self.stored()
        out, count = self.unpack(raw)
        self.assertIs(out, value)
        self.assertEqual((count["c3d-g6n-unpack"], self.timers), (0, ["decode-same"]))
        doc, held, kept = self.g["*c3d-g6b-unpack-cache*"]
        self.assertEqual((doc, held is raw, kept is value), ("space", True, True))
        self.assertEqual(self.call("c3d-r19e-exact-p", out, raw), TRUE)

    def test_everything_else_is(self):
        value, raw = self.stored()
        whole = self.g.copy()
        for name, change, given in (
                ("an equal record of another read", {}, cells.deep(raw)),
                ("another value was proved", {OWN: cells.deep(value)}, raw),
                ("nothing was proved", {OWN: None}, raw), ("not stored by this commit", {"*r19e-stored*": None}, raw),
                ("a rollback began", {STILL: Sym("off")}, raw), ("outside of a commit", {"*r19c-io*": None}, raw)):
            with self.subTest(name):
                self.g.update({**whole, **change})
                out, count = self.unpack(given)
                self.assertEqual(count["c3d-g6n-unpack"], 1)
                self.assertNotIn("decode-same", self.timers)
                self.assertIsNot(out, value)
                self.same(out, value)

    def test_a_rollback_forgets_it(self):
        self.stored()
        self.call("c3d-r19e-stop")
        self.assertIsNone(self.g["*r19e-stored*"])

    def test_stored_types_are_compared_with_those_of_the_encoder(self):
        """The types are known without a look at the payload. Those of the stored rows are taken as before."""
        payload = self.pack(self.value(OwnRecordTests.A))[0]
        same = lambda live: self.call("c3d-g6n-flat-equal-p", payload, cells.deep(live)) is TRUE
        ((_, count)) = self.work(lambda: self.assertTrue(same(payload)), "c3d-r19c-row-types", "c3d-r19c-row-match")
        self.assertEqual(count, {"c3d-r19c-row-types": 0, "c3d-r19c-row-match": 1})
        places = {code: next(i for i, row in enumerate(payload) if row.car == code) for code in (90, 91, 40)}
        for name, code, row in (("integer as real", 91, lambda r: cons(91, float(r.cdr))),
                                ("real as integer", 40, lambda r: cons(40, int(r.cdr))),
                                ("tag as real", 90, lambda r: cons(90, float(r.cdr))),
                                ("code as real", 91, lambda r: cons(91., r.cdr))):
            i = next(i for i, r in enumerate(payload) if r.car == code and (code != 40 or r.cdr == int(r.cdr)))
            self.assertGreaterEqual(i, places[code])
            live = [*payload[:i], row(payload[i]), *payload[i+1:]]
            with self.subTest(name):
                self.assertFalse(same(live))
        # An AutoCAD whose BITWISE NOT takes a real proves codes by their types, as before.
        self.g["~"] = lambda value: ~int(value)
        self.assertTrue(same(payload))
        self.assertFalse(same([*payload[:i], cons(91., payload[i].cdr), *payload[i+1:]]))


def load_tests(loader, tests, pattern):
    """AheadTests takes the double CAD from R19F, not its cases."""
    suite = TestSuite(loader.loadTestsFromTestCase(case) for case in
                      (SourceTests, KeptGuardTests, OwnRecordTests, StoredRecordTests))
    suite.addTests(AheadTests(name) for name in vars(AheadTests) if name.startswith("test_"))
    return suite


if __name__ == "__main__":
    from unittest import main
    main()
