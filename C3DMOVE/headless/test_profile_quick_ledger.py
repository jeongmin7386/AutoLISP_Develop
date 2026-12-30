"""Reading the live Xrecord and block rows: same rows, same refusals, no stale reuse."""
from types import SimpleNamespace

import cells
from full_drawing import Ename
from lisp import Sym, TRUE, cons
from test_profile_quick import BothCores, exact


class LiveReadTests(BothCores):
    def setUp(self):
        super().setUp()
        self.drawing = {}
        self.reads = []

        def entget(name, *_):
            self.reads.append(str(name))
            rows = self.drawing.get(str(name))
            return cells.deep(rows) if rows else None

        for vm in self.cores:
            vm.globals.update({
                "entget": entget, "namedobjdict": lambda: Ename("nod"), "chr": chr,
                "type": lambda v: Sym("ename") if isinstance(v, Ename) else cells.ltype(v),
                "vl-string->list": lambda s: list(map(ord, s)), "vl-string-search": lambda a, b: b.find(a) if a in b else None,
                "dictsearch": self.search, "*r19c-io*": TRUE, "*r19b-io*": TRUE,
                "*r19c-io-cache*": None, "*r19d-live*": None, "*r19c-tally*": None,
            })
        self.old, self.new = self.cores

    def search(self, nod, key):
        if not self.drawing.get("nod"):
            return None
        link = next((r for r in self.drawing["nod"] if r.car in (350, 360)), None)
        return cells.deep(self.drawing.get(str(link.cdr))) if link else None

    def record(self):
        self.drawing = {
            "nod": [cons(-1, Ename("nod")), cons(0, "DICTIONARY"), cons(3, "C3D_G6_LEGACY_V1"), cons(350, Ename("record"))],
            "record": [cons(-1, Ename("record")), cons(0, "XRECORD"), cons(330, Ename("nod")), cons(100, "AcDbXrecord"),
                       cons(280, 1), cons(1, "C3D_G6_TYPED_V1"), cons(90, 0)]}

    def test_the_named_record_and_every_refusal_are_unchanged(self):
        self.record()
        self.assertIsInstance(self.same("c3d-g6b-raw"), list)
        nod, rows = self.drawing["nod"], self.drawing["record"]
        cases = {
            "other link code": {"nod": [*nod[:3], cons(360, Ename("record"))]},
            "links in another order": {"nod": [nod[0], nod[3], nod[1], nod[2]]},
            "no such record": {"nod": nod[:2]}, "erased record": {"record": None}, "no dictionary": {"nod": None},
            "other object": {"record": [rows[0], cons(0, "DICTIONARY"), *rows[2:]]},
            "other owner": {"record": [*rows[:2], cons(330, Ename("other")), *rows[3:]]},
            "no data marker": {"record": [*rows[:3], *rows[4:]]},
        }
        results = {}
        for name, edit in cases.items():
            with self.subTest(name):
                self.record()
                self.drawing.update(edit)
                results[name] = self.same("c3d-g6b-raw")
        for name in ("other object", "other owner", "no data marker"):
            self.assertEqual(results[name], ("stopped", "STORE_OBJECT"))
        self.assertEqual(results["erased record"], exact(None))

    def test_the_record_is_read_completely_once(self):
        self.record()
        for vm, count in ((self.old, 1), (self.new, 1)):
            self.reads.clear()
            vm.call("c3d-g6b-raw")
            self.assertEqual(self.reads.count("record"), count)
        self.new.globals["dictsearch"] = lambda *_: self.fail("DICTSEARCH copies the whole record")
        self.assertEqual(len(self.new.call("c3d-g6b-raw")), 7)

    def solid(self):
        self.drawing = {"owner": [cons(5, "1E")], "other": [cons(5, "2F")], "gone": None}
        return [cons(-1, Ename("solid")), cons(0, "3DSOLID"), cons(330, Ename("owner")), cons(5, "33"), cons(70, 1),
                *(cons(1, f"row {i}") for i in range(40)), cons(40, 2.), [10, 1., 2., 3.], cons(350, Ename("gone")),
                [-3, ["APP", cons(1000, "x"), cons(1005, "33")]]]

    def test_each_live_read_returns_the_rows_of_the_original(self):
        rows = self.solid()
        edits = [("same", None), ("same", None),
                 ("text", (7, cons(1, "other"))), ("back", None),
                 ("integer as real", (4, cons(70, 1.))), ("real as integer", (45, cons(40, 2))), ("back", None),
                 ("point type", (46, [10, 1., 2, 3.])), ("pointer", (2, cons(330, Ename("other")))), ("back", None),
                 ("null pointer", (47, cons(350, Ename("other")))), ("xdata", (48, [-3, ["APP", cons(1000, "y")]])),
                 ("code", (4, cons(71, 1))), ("back", None)]
        for name, edit in edits:
            with self.subTest(name):
                data = rows[:]
                if edit:
                    data[edit[0]] = edit[1]
                self.same("c3d-r19b-io-raw", data)
        for data in (rows[:-1], rows + [cons(290, 1)], rows[:3], rows):
            self.same("c3d-r19b-io-raw", data)

    def test_pointer_targets_are_resolved_on_every_read(self):
        rows = self.solid()
        for target, handles in (("owner", ("1E", "1E", "AA", "1E")), ("gone", (None, "7", "7", None))):
            for handle in handles:
                with self.subTest(target=target, handle=handle):
                    self.drawing[target] = [cons(5, handle)] if handle else None
                    self.reads.clear()
                    result = self.new.call("c3d-r19b-io-raw", cells.deep(rows))
                    self.assertIn("owner", self.reads)
                    self.assertIn("gone", self.reads)
                    self.assertEqual(exact(result), exact(self.old.call("c3d-r19b-io-raw", cells.deep(rows))))
        self.drawing["owner"] = [cons(5, "not a handle")]
        self.same("c3d-r19b-io-raw", rows)

    def test_identical_reads_hand_out_one_object_only_inside_a_commit(self):
        rows = self.solid()
        read = lambda: self.new.call("c3d-r19b-io-raw", cells.deep(rows))
        first = read()
        self.assertIs(read(), first)
        # The rows just compared with the reference are handed out as the reference.
        reference = cells.deep(first)
        self.assertEqual(self.new.call("c3d-r19c-child-p", [first, None], [reference, None]), TRUE)
        self.assertIs(read(), reference)
        changed = cells.deep(rows[:7] + [cons(1, "other")] + rows[8:])
        other = self.new.call("c3d-r19b-io-raw", changed)
        self.assertIsNone(self.new.call("c3d-r19c-child-p", [other, None], [reference, None]))
        self.assertIsNot(self.new.call("c3d-r19b-io-raw", cells.deep(changed)), reference)
        self.new.globals["*r19c-io*"] = None
        self.assertIsNot(read(), read())

    def test_forty_objects_stay_correct_beyond_the_table(self):
        for turn in range(2):
            for i in range(40):
                self.solid()
                rows = [cons(-1, Ename(f"solid{i}")), cons(0, "3DSOLID"), cons(330, Ename("owner")),
                        *(cons(1, f"{i} row {j} {turn}") for j in range(4))]
                self.same("c3d-r19b-io-raw", rows)
        self.assertEqual(len(self.new.globals["*r19d-live*"]), 32)

    def test_typed_comparison_is_the_same_for_every_kind_of_row(self):
        base = [cons(1, f"row {i}") for i in range(36)] + [cons(70, 1), cons(40, 2.), [10, 1., 2., 3.], cons(330, Ename("a"))]
        rows = [base, base[:-1], base[1:] + base[:1], None]
        for i, row in ((0, cons(1, "x")), (0, cons(1., "row 0")), (36, cons(70, 1.)), (37, cons(40, 2)),
                       (38, [10, 1, 2., 3.]), (38, [10, 1., 2., 4.]), (39, cons(330, Ename("b"))), (39, cons(330, "a")), (5, None)):
            rows.append(base[:i] + [row] + base[i+1:])
        for a in rows:
            for b in rows:
                for vm in self.cores:
                    vm.globals["*r19c-io-cache*"] = None
                first = self.same("c3d-g6n-flat-equal-p", a, b)
                self.assertEqual(self.same("c3d-g6n-flat-equal-p", a, b), first)

    def test_variants_name_their_type_unless_the_default_is_proved(self):
        variant = lambda value, kind=None: SimpleNamespace(value=value, kind=kind or {int: 3, float: 5, str: 8}[type(value)])
        payload = [cons(1, "a"), cons(90, 6), cons(40, 2.), cons(92, 1)]
        g = self.new.globals
        g.update({"vlax-vbstring": 8, "vlax-vbdouble": 5, "vlax-vblong": 3, "vlax-make-variant": variant,
                  "vlax-variant-type": lambda v: v.kind, "vl-catch-all-apply": lambda fn, args: self.new.call(fn, *(args or []))})
        kinds = lambda rows: [(v.value, v.kind) for v in self.new.call("c3d-r19d-variants", cells.deep(rows))]
        expected = [("a", 8), (6, 3), (2., 5), (1, 3)]
        self.assertEqual(kinds(payload), expected)
        g["vlax-variant-type"] = lambda v: 2 if v.value == 1 else v.kind
        self.assertEqual(kinds(payload), expected, "another default falls back to the named types")
        g["vl-catch-all-apply"] = lambda *_: "error object"
        self.assertEqual(kinds(payload), expected)
        self.assertEqual(kinds([cons(40, 2)]), [(2, 5)], "an unexpected value keeps its original conversion")


if __name__ == "__main__":
    from unittest import main
    main()
