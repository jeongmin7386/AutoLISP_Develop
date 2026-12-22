"""R19E guard token, envelope proof and code types against the R19D definitions."""
from unittest import TestCase, TestSuite
from unittest.mock import patch

import cells
from full_drawing import Ename
from lisp import Sym, TRUE, Unsupported, codes_text, cons
from quick import quick_core
from steady import steady_core
from test_collision import record
from test_profile_quick import TOL, exact

KEPT = "guard-same"


class Host(TestCase):
    """One core with the plain functions a commit needs around it."""
    core = staticmethod(steady_core)

    def setUp(self):
        self.enterContext(cells.shared())
        self.vm = self.core()
        self.g = self.vm.globals
        before = self.g.copy()
        self.addCleanup(lambda: (self.g.clear(), self.g.update(before)))

        def catch(fn, args):
            try:
                return self.vm.call(fn, *(args or [])) if isinstance(fn, str) else fn(*(args or []))
            except ValueError as error:
                return error

        def stop():
            raise ValueError(str(self.g.get("*g6n-error*") or self.g.get("*dc-error*") or "exit"))

        self.g.update(TOL)
        self.g.update({"vl-catch-all-apply": catch, "exit": stop, "chr": chr,
                       "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
                       "vl-catch-all-error-message": str, "vl-symbol-name": str.upper,
                       "substr": lambda s, i, n=None: s[i-1:] if n is None else s[i-1:i-1+n],
                       "type": lambda v: Sym("ename") if isinstance(v, Ename) else cells.ltype(v),
                       "tblobjname": lambda *_: Ename("space"), "logand": lambda a, b: a & b,
                       "*r19c-io*": TRUE, "*r19b-io*": TRUE, "*r19c-io-cache*": None, "*r19d-live*": None,
                       "*r19e-still*": None, "*r19e-stored*": None, "*r19e-strict*": None, "*r19c-tally*": None,
                       "*c3d-g6b-unpack-cache*": None, "*c3d-rp-pack-cache*": None, "*c3d-rp-pack-active*": None})

    def call(self, name, *args):
        return self.vm.call(name, *args)


class GuardTests(Host):
    def setUp(self):
        super().setUp()
        self.reads, self.timers, self.undo, self.env = [], [], 0, record(doc="one")
        self.live = [cons(90, 1)]
        self.solids = [record(id="33", entity=Ename("33"), raw=[cons(70, 1)], definition=None),
                       record(id="3A", entity=Ename("3A"), raw=[cons(70, 2)], definition=None)]

        def read(kind, value):
            self.reads.append(kind)
            return cells.deep(value)

        self.g.update({
            "c3d-g6b-raw": lambda: read("ledger", self.live), "c3d-g6b-all-bodies": lambda: read("bodies", self.solids),
            "c3d-g6b-environment": lambda: cells.deep(self.env), "getvar": lambda _: self.undo,
            "c3d-bi-clock": lambda: 1, "c3d-bi-time": lambda key, _: self.timers.append(str(key)),
            "c3d-g6b-record": lambda raw: record(handles=[cons("33", 0)], raw=raw),
            "c3d-dxf-write-equal-p": lambda a, b: TRUE if exact(a) == exact(b) else None,
            "c3d-g6n-fail": self.fail_guard,
            "*c3d-g6b-context*": self.context(),
        })

    def context(self):
        return cells.deep(record(raw=self.live, env=self.env, open=None, blocked=None,
                                 bodies=self.solids[:1], outside=self.solids[1:]))

    @staticmethod
    def fail_guard(reason):
        raise ValueError(reason)

    def guard(self, keep=False):
        self.reads.clear()
        self.timers.clear()
        value = self.call("c3d-r19e-keep", Sym("c3d-g6b-guard"), None) if keep else self.call("c3d-g6b-guard")
        self.kept = not self.reads
        self.assertEqual(self.timers, [KEPT] if self.kept else ["guard"])
        return value

    def proved(self):
        """A full guard whose result the next marked guard does keep."""
        self.guard()
        self.guard(keep=True)
        self.assertTrue(self.kept)

    def put(self, key, value):
        self.g["*c3d-g6b-context*"] = self.call("c3d-put", Sym(key), value, self.g["*c3d-g6b-context*"])

    def test_only_a_marked_call_after_a_full_read_is_kept(self):
        self.guard(keep=True)
        self.assertFalse(self.kept, "the first guard always reads")
        full = self.guard()
        self.assertFalse(self.kept, "an unmarked guard always reads")
        self.assertIs(self.guard(keep=True), full)
        self.assertTrue(self.kept)
        self.guard()
        self.assertFalse(self.kept, "the mark ended with its call")

    def test_nothing_is_kept_outside_the_profile_commit(self):
        self.proved()
        for value in (None, "other"):
            self.g["*r19c-io*"] = value
            self.guard(keep=True)
            self.assertFalse(self.kept)
        del self.g["*r19c-io*"], self.g["*r19e-still*"]
        self.guard(keep=True)
        self.assertFalse(self.kept)
        self.assertNotIn("*r19e-still*", self.g)

    def test_cheap_checks_still_run_for_a_kept_guard(self):
        for name, edit, back, reason in (
                ("document", lambda: setattr(self, "env", record(doc="two")),
                 lambda: setattr(self, "env", record(doc="one")), "BIND_ENV_CHANGED"),
                ("undo", lambda: setattr(self, "undo", 8), lambda: setattr(self, "undo", 0), "BIND_UNDO_OWNERSHIP"),
                ("blocked", lambda: self.put("blocked", TRUE), lambda: self.put("blocked", None),
                 "BIND_NOT_OPEN_OR_BLOCKED")):
            with self.subTest(name):
                self.proved()
                edit()
                with self.assertRaisesRegex(ValueError, reason):
                    self.guard(keep=True)
                back()

    def test_replaced_context_objects_force_the_full_read(self):
        for key, same in (("raw", self.live), ("bodies", self.solids[:1]), ("outside", self.solids[1:])):
            with self.subTest(key):
                self.proved()
                self.put(key, cells.deep(same))
                self.guard(keep=True)
                self.assertFalse(self.kept, "equal but not the proved object")
        self.proved()
        self.put("open", TRUE)
        self.undo = 8
        self.guard(keep=True)
        self.assertFalse(self.kept, "another Undo state")

    def test_every_outside_route_drops_the_kept_guard(self):
        native = lambda *_: ["OK"]
        self.g.update({"c3d_jog_info_25": native, "command-s": lambda *_: None, "setvar": lambda *_: None,
                       "entmod": lambda rows: None, "entget": lambda *_: None, "entupd": lambda *_: None})
        body = cells.deep(self.solids[0])
        routes = {
            "input DLL": ("c3d-jb-dispatch", Sym("c3d_jog_info_25"), None),
            "undo command": ("c3d-owned-undo-command", "_BEGIN"),
            "entity write": ("c3d-g6b-body-write", body, [cons(70, 9)]),
            "ledger write": ("c3d-g6b-set-core", None, None),
            "undo close": ("c3d-g6b-close-undo",),
            "collision scan": ("c3d-ci22-capture", None),
            "collision selection": ("c3d-ci22-static-scene", None, TRUE),
            "collision pair": ("c3d-ci22-probe", [[self.solids[0], self.solids[1]]]),
            "contact track": ("c3d-r19b-track", None, 0., 0.),
            "prism": ("c3d-r19b-prism", "33"),
        }
        for name, (fn, *args) in routes.items():
            with self.subTest(name):
                self.proved()
                context = self.g["*c3d-g6b-context*"]
                try:
                    self.call(fn, *args)
                except (ValueError, TypeError, KeyError, AttributeError, IndexError, Unsupported):
                    pass    # Only the entry matters here; the double CAD ends it.
                # The proved objects are still in place, so only the entry can drop the guard.
                self.g["*c3d-g6b-context*"] = context
                self.guard(keep=True)
                self.assertFalse(self.kept)

    def test_a_failed_guard_leaves_nothing_to_stand_on(self):
        self.proved()
        good, self.live = self.live, [cons(90, 2)]
        with self.assertRaisesRegex(ValueError, "BIND_LEDGER_CHANGED"):
            self.guard()
        self.live = good
        self.guard(keep=True)
        self.assertFalse(self.kept)

    def test_recovery_reads_everything_for_the_rest_of_the_commit(self):
        self.g.update({"namedobjdict": lambda: Ename("nod"), "entget": lambda *_: None})
        for name in ("c3d-g6b-rollback", "c3d-g6b-block"):
            with self.subTest(name):
                self.g["*r19e-still*"] = None
                self.proved()
                try:
                    self.call(name, *([None] if name.endswith("rollback") else []))
                except (ValueError, TypeError, KeyError, AttributeError, Unsupported):
                    pass
                self.g["*c3d-g6b-context*"] = self.context()
                self.assertEqual(self.g["*r19e-still*"], "off")
                for _ in range(2):
                    self.guard()
                    self.guard(keep=True)
                    self.assertFalse(self.kept)
                    self.call("c3d-r19e-moved")


class EnvelopeTests(Host):
    """A record may skip the second encode only with its own proved value."""
    def setUp(self):
        super().setUp()
        self.value = cells.deep([[Sym("schema"), 7], [["A", 1., 2., 3.], ["B", 0., -4.5, 1e-9]], None, TRUE, "x",
                                 cons(1, 2.), [1, "TEXT", ["a", "b"]]])
        self.packs = 0
        pack = self.vm.functions["c3d-g6n-pack"]
        self.g["*c3d-rp-pack-active*"] = TRUE
        apply = type(self.vm)._apply

        def count(vm, name, args):
            if name == "c3d-g6n-pack":
                self.packs += 1
            return apply(vm, name, args)
        self.assertIsNotNone(pack)
        self.enterContext(patch.object(type(self.vm), "_apply", count))

    def raw(self, value):
        self.payload = self.call("c3d-g6n-pack", value)
        return cells.deep([cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")),
                           cons(100, "AcDbXrecord"), cons(280, 1), *self.payload])

    def exact_p(self, data, raw):
        self.packs = 0
        return self.call("c3d-r19e-exact-p", data, raw)

    def store(self, raw, value):
        self.g["*c3d-rp-pack-cache*"] = cells.Cells([value, self.payload])
        self.call("c3d-r19e-stored", raw, self.payload)

    def test_own_record_is_proved_without_encoding_again(self):
        raw = self.raw(self.value)
        self.store(raw, self.value)
        decoded = self.call("c3d-g6n-unpack", cells.deep(self.payload))
        self.assertIsNot(decoded, self.value)
        self.assertEqual(self.exact_p(decoded, raw), TRUE)
        self.assertEqual(self.packs, 0)

    def test_every_other_record_takes_the_complete_comparison(self):
        raw = self.raw(self.value)
        self.store(raw, self.value)
        self.assertEqual(self.exact_p(self.value, cells.deep(raw)), TRUE)
        self.assertGreater(self.packs, 0, "equal rows of another read")
        other = cells.deep([[Sym("schema"), 8], *self.value[1:]])
        self.assertIsNone(self.exact_p(other, raw))
        self.assertGreater(self.packs, 0, "a decode that differs")
        self.call("c3d-r19e-stop")
        self.assertEqual(self.exact_p(self.value, raw), TRUE)
        self.assertGreater(self.packs, 0, "after recovery began")
        self.g.update({"*r19e-still*": None, "*r19c-io*": None})
        self.store(raw, self.value)
        self.assertEqual(self.exact_p(self.value, raw), TRUE)
        self.assertGreater(self.packs, 0, "outside the profile commit")

    def test_a_payload_that_is_not_the_cached_encoding_is_never_trusted(self):
        raw = self.raw(self.value)
        self.g["*c3d-rp-pack-cache*"] = cells.Cells([self.value, self.payload])
        for payload in (cells.deep(self.payload), None):
            self.call("c3d-r19e-stored", raw, payload)
            self.assertIsNone(self.g.get("*r19e-stored*"))
        self.call("c3d-r19e-stored", raw, self.payload)
        self.assertIs(self.g["*r19e-stored*"][0], raw)
        self.g["*c3d-rp-pack-active*"] = None
        self.call("c3d-r19e-stored", raw, self.payload)
        self.assertIsNone(self.g.get("*r19e-stored*"))


class CodeTypeTests(Host):
    """vl-list->string replaces a TYPE pass only where it refuses a real number."""
    def rows(self, count=40):
        payload = [cons(1, "C3D_G6_TYPED_V1"), *(cons((90, 40, 1)[i % 3], (i, float(i), str(i))[i % 3]) for i in range(count))]
        return [cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")), cons(100, "AcDbXrecord"),
                cons(280, 1), *payload]

    def edits(self, rows):
        real = lambda i: [*rows[:i], cons(float(rows[i].car), rows[i].cdr), *rows[i+1:]]
        out = {f"real code {i}": real(i) for i in (0, 1, 2, 3, 4, 5, 6, 20, len(rows)-1)}
        out.update({"same": rows, "value type": [*rows[:-1], cons(rows[-1].car, "text")],
                    "real value": [*rows[:7], cons(rows[7].car, 1.5), *rows[8:]], "short": rows[:-1],
                    "no marker": rows[:5] + rows[6:], "code 0": [*rows[:-1], cons(0, rows[-1].cdr)],
                    "large code": [*rows[:-1], cons(1071, rows[-1].cdr)]})
        return out

    def answers(self, live, reference):
        self.g["*r19c-io-cache*"] = None
        return exact(self.call("c3d-g6n-flat-equal-p", cells.deep(live), cells.deep(reference)))

    def table(self):
        out = {}
        for whole in (True, False):
            rows = self.rows() if whole else self.rows()[5:]
            for name, live in self.edits(rows).items():
                out[whole, name] = self.answers(live, rows)
        return out

    def test_same_decision_as_r19d_for_every_change(self):
        new = self.table()
        old = PreviousTable("runTest")
        self.addCleanup(old.doCleanups)
        old.setUp()
        self.assertEqual(new, old.table())
        self.assertEqual({name for (whole, name), ok in new.items() if whole and ok == exact(TRUE)}, {"same"})

    def test_lenient_or_missing_native_keeps_the_type_pass(self):
        rows = self.rows()
        expected = self.table()
        lenient = lambda codes: "".join(chr(int(c)) for c in codes)

        def broken(_):
            raise ValueError("no function definition")
        for name, native in (("rounds", lenient), ("always fails", broken), ("no string", lambda _: None)):
            with self.subTest(name):
                self.g["vl-list->string"], self.g["*r19e-strict*"] = native, None
                self.assertFalse(self.call("c3d-r19e-strict-p"))
                self.assertEqual(self.table(), expected)
        self.assertEqual(self.answers(rows, rows), exact(TRUE))

    def test_the_native_is_proved_once_per_commit(self):
        calls = []
        self.g["vl-list->string"] = lambda codes: (calls.append(len(codes)), codes_text(codes))[1]
        rows = self.rows()
        for _ in range(3):
            self.answers(rows, rows)
        self.assertEqual(calls.count(2), 3, "three probes, once")
        self.assertEqual(self.g["*r19e-strict*"], "yes")


class PreviousTable(CodeTypeTests):
    core = staticmethod(quick_core)

    def runTest(self):
        pass


def load_tests(loader, tests, pattern):
    return TestSuite(loader.loadTestsFromTestCase(case) for case in (GuardTests, EnvelopeTests, CodeTypeTests))


if __name__ == "__main__":
    from unittest import main
    main()
