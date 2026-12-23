"""R19D returns the same values, errors and decisions as the R19C definitions."""
from math import cos, inf, nan, pi, sin
from random import Random
from unittest import TestCase
from unittest.mock import patch

import cells
from lisp import BUILTINS, Pair, Sym, TRUE, cons
from quick import quick_core
from test_collision import record
from test_profile_fast import fast_core

TOL = {"*c3d-position-tol*": 1e-7, "*c3d-linear-tol*": 1e-10, "*c3d-vector-tol*": 1e-12, "*c3d-angle-tol*": 1e-10}


def exact(value):
    """Type and bit pattern of every atom; a list and its tail stay distinct."""
    if isinstance(value, list):
        return [exact(x) for x in value] or None
    if isinstance(value, Pair):
        return "pair", exact(value.car), exact(value.cdr)
    return type(value).__name__, value.hex() if isinstance(value, float) else value


class BothCores(TestCase):
    kinds = fast_core, quick_core

    def setUp(self):
        self.enterContext(cells.shared())
        self.cores = tuple(kind() for kind in self.kinds)
        for vm in self.cores:
            before = vm.globals.copy()
            self.addCleanup(lambda vm=vm, before=before: (vm.globals.clear(), vm.globals.update(before)))
            vm.globals.update(TOL)
            vm.globals.update({"vl-symbol-name": str.upper, "exit": self.leave(vm),
                               "substr": lambda s, i, n=None: s[i-1:] if n is None else s[i-1:i-1+n]})

    @staticmethod
    def leave(vm):
        def stop():
            for name in ("*dc-error*", "*g6n-error*", "*pd-error*"):
                for frame in reversed(vm.frames):
                    if frame.get(Sym(name)):
                        raise ValueError(frame[Sym(name)])
            raise ValueError("exit")
        return stop

    def outcome(self, vm, name, *args):
        try:
            return exact(vm.call(name, *map(cells.deep, args)))
        except ValueError as error:
            return "stopped", str(error)
        except (TypeError, IndexError, AttributeError) as error:
            # A bad argument type ends the command in both releases.
            return "bad argument"

    def same(self, name, *args):
        old, new = (self.outcome(vm, name, *args) for vm in self.cores)
        self.assertEqual(new, old, (name, args))
        return new


VECTORS = [[1., 2., 3.], [1, 2, 3], [0, 0, 0], [0., -0., 0.], [1e-13, 0., 0.], [1e300, 1e300, 1.], [3, -4., 1e-9],
           [1e-200, 0., 2e-200], None, [], "text", 5, [1., 2.], [1., 2., 3., 4.], [1., None, 3.], ["a", 1, 2],
           cons(1., 2.), [nan, 0., 0.], [inf, 1., 0.], [[1.], 2., 3.]]


def turn(axis, angle):
    x, y, z = axis
    c, s, t = cos(angle), sin(angle), 1. - cos(angle)
    return [[t*x*x+c, t*x*y-s*z, t*x*z+s*y], [t*x*y+s*z, t*y*y+c, t*y*z-s*x], [t*x*z-s*y, t*y*z+s*x, t*z*z+c]]


class NumericEquivalenceTests(BothCores):
    def matrices(self):
        random = Random(19)
        for _ in range(40):
            v = [random.uniform(-1, 1) for _ in range(3)]
            size = sum(x*x for x in v) ** .5
            yield turn([x/size for x in v], random.uniform(-4, 4))
        good = turn([0., 0., 1.], .3)
        yield from ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[1., 0., 0.], [0., 1., 0.], [0., 0., -1.]],
                    [[0, 1, 0], [1, 0, 0], [0, 0, 1]], [[1., 1e-9, 0.], [0., 1., 0.], [0., 0., 1.]],
                    [[1., .5e-10, 0.], [-.5e-10, 1., 0.], [0., 0., 1.]], [[1., 1.05e-10, 0.], [0., 1., 0.], [0., 0., 1.]],
                    [[1.+.49e-10, 0., 0.], [0., 1., 0.], [0., 0., 1.]], [[1.+.51e-10, 0., 0.], [0., 1., 0.], [0., 0., 1.]],
                    [[2., 0., 0.], [0., .5, 0.], [0., 0., 1.]], [[nan, 0., 0.], [0., 1., 0.], [0., 0., 1.]],
                    [[inf, 0., 0.], [0., 1., 0.], [0., 0., 1.]], None, good[:2], good + [[0., 0., 0.]],
                    [good[0], good[1], [0., 1.]], [good[0], None, good[2]], [good[0], "row", good[2]])

    def test_vectors_keep_every_bit_and_every_refusal(self):
        for a in VECTORS:
            for name in ("c3d-vector-p", "c3d-vlength", "c3d-vnormalize", "c3d-m6f2-finite-vector-p"):
                self.same(name, a)
            for scalar in (2, -1., 0, None, "2"):
                self.same("c3d-vscale", a, scalar)
            for b in VECTORS:
                for name in ("c3d-v+", "c3d-v-", "c3d-vdot"):
                    self.same(name, a, b)

    def test_random_vectors_and_products_keep_every_bit(self):
        random = Random(7)
        for _ in range(150):
            a, b = ([random.choice((random.uniform(-1e3, 1e3), random.randint(-9, 9), 10.**random.randint(-9, 9)))
                     for _ in range(3)] for _ in "ab")
            for name in ("c3d-v+", "c3d-v-", "c3d-vdot"):
                self.same(name, a, b)
            for name in ("c3d-vlength", "c3d-vnormalize"):
                self.same(name, a)

    def test_rotation_decisions_and_products_are_unchanged(self):
        matrices = list(self.matrices())
        accepted = 0
        for i, m in enumerate(matrices):
            accepted += self.same("c3d-g6-rotation-valid-p", m) == exact(TRUE)
            self.same("c3d-g6-mat3-p", m)
            for v in ([1., 2., 3.], [1, 0, 0], [1., 2.], None):
                self.same("c3d-g6-mat3-apply", m, v)
            self.same("c3d-g6-mat3-multiply", m, matrices[i-1])
            self.same("c3d-g6-screw-pose-p", record(position=[1., 2, 3.], rotation=m))
        self.assertGreater(accepted, 40)
        self.assertLess(accepted, len(matrices))

    def test_records_need_exactly_the_named_keys(self):
        key = lambda *names: [cons(Sym(n), 1) for n in names]
        keys = [Sym(x) for x in "abc"]
        for data in (key("a", "b", "c"), key("c", "a", "b"), key("a", "b"), key("a", "b", "b"), key("a", "b", "d"),
                     key("a", "b", "c", "c"), None, "abc", key("a", "b") + ["c"], key("a", "b") + [None],
                     [[Sym("a")], [Sym("b"), 2], [Sym("c"), 3]], cons(Sym("a"), 1)):
            self.same("c3d-d6-record-p", data, keys)
        self.same("c3d-d6-record-p", None, None)

    def test_boxes_and_swept_rows_are_identical(self):
        identity = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]
        pose = lambda p, r=identity: record(position=p, rotation=r)
        moved = [[0., -1., 0., 4.], [1., 0., 0., -2.], [0., 0., 1., .5], [0., 0., 0., 1.]]
        body = lambda name, base, chain=None: record(part=name, handle="1", box=[[-1., -2., 0.], [3., 2., 1.]],
                                                     chain=chain, base=base)
        base = pose([0., 0., 0.])
        bodies = [body("A", base), body(None, None), body("B", pose([1., 2., 3.], turn([0., 0., 1.], .4)), [moved]),
                  body("C", base)]
        start = [cons(n, base) for n in "ABC"]
        ends = ([cons("A", pose([0., 0., 0.], turn([0., 0., 1.], .1))), cons("B", pose([1., 2.5, 3.])), start[2]],
                [cons("A", pose([1, 0, 0])), start[1], start[2]], start, start[:2],
                [cons("A", pose([1., 0., 0.], [[1., 0., 0.]]*3)), start[1], start[2]])
        for end in ends:
            for sweep in (TRUE, None):
                self.same("c3d-ci-rows", bodies, start, end, sweep)
        for broken in (body("A", None), body("A", base, "chain"), record(part="A", box=None, chain=None, base=base),
                       body("A", base) + [cons(Sym("part"), "A")]):
            self.same("c3d-ci-rows", [broken], start, ends[0], TRUE)
        for box in ([[-1., -2., 0.], [3., 2., 1.]], [[1, 2, 3], [4, 5, 6]], [[3., 0., 0.], [1., 1., 1.]]):
            self.same("c3d-d6-map-box", moved, box)
            self.same("c3d-d6-map-point", moved, box[0])


class ProofTests(BothCores):
    def setUp(self):
        super().setUp()
        self.vm = self.cores[1]
        self.g = self.vm.globals
        self.g.update({"*r19d-active*": TRUE, "*r19d-proofs*": None})
        self.runs = 0

        def rule(model):
            self.runs += 1
            return self.reason

        self.reason = None
        self.g["c3d-r19d-schema-reason"] = rule

    def ask(self, model):
        return self.vm.call("c3d-g6-assembly-schema-reason", model)

    def test_only_the_identical_list_reuses_a_proof(self):
        model = cells.deep([[Sym("schema"), 1]])
        self.assertEqual([self.ask(model), self.ask(model), self.runs], [None, None, 1])
        self.ask(cells.deep([[Sym("schema"), 1]]))
        self.assertEqual(self.runs, 2, "an equal copy must be checked again")

    def test_tolerance_scope_and_failure_are_never_reused(self):
        model = cells.deep([[Sym("schema"), 1]])
        self.ask(model)
        self.g["*c3d-angle-tol*"] = 1e-6
        self.ask(model)
        self.assertEqual(self.runs, 2)
        self.g["*r19d-active*"] = None
        self.ask(model)
        self.assertEqual(self.runs, 3)
        self.g.update({"*r19d-active*": TRUE, "*r19d-proofs*": None})
        self.reason = "ASSEMBLY_PARTS"
        self.assertEqual([self.ask(model), self.ask(model)], ["ASSEMBLY_PARTS"]*2)
        self.assertEqual(self.runs, 5)
        self.assertIsNone(self.g["*r19d-proofs*"])

    def test_marks_are_separate_and_the_table_is_bounded(self):
        models = [cells.deep([i]) for i in range(12)]
        for model in models:
            self.ask(model)
        self.assertEqual(len(self.g["*r19d-proofs*"]), 8)
        proved = lambda model, mark: self.vm.call("c3d-r19d-proved-p", model, Sym(mark))
        self.assertIsNone(proved(models[0], "schema"))
        self.assertEqual(proved(models[-1], "schema"), TRUE)
        self.assertIsNone(proved(models[-1], "structure"))
        self.vm.call("c3d-r19d-prove", models[-1], Sym("structure"))
        self.assertEqual([proved(models[-1], m) for m in ("schema", "structure", "data")], [TRUE, TRUE, None])

    def test_kept_proofs_read_only_their_argument_and_the_tolerances(self):
        """No CAD query, variable or changing state is reachable from a kept rule."""
        def symbols(form):
            if isinstance(form, list):
                for item in form:
                    yield from symbols(item)
            elif isinstance(form, Sym):
                yield form

        rules = ["c3d-r19d-schema-reason", "c3d-r19d-data-reason", "c3d-g6-joint-errors", "c3d-g6-part-component",
                 "c3d-g6-component-grounded-p", "c3d-g6-zero-coordinates"]
        pending, seen, used = rules[:], set(), set()
        while pending:
            name = pending.pop()
            if name not in seen:
                seen.add(name)
                params, body = self.vm.functions[name]
                found = set(symbols(body)) - set(params)
                used |= {s for s in found if s not in self.vm.functions}
                pending += [s for s in found if s in self.vm.functions]
        globals_used = {s for s in used if s.startswith("*") and len(s) > 1}
        transforms = {f"*c3d-ft-{x}*" for x in ("active", "cache", "hits", "runs")}
        self.assertEqual(globals_used - transforms, set(TOL))
        for query in ("entget", "handent", "getvar", "dictsearch", "namedobjdict", "tblobjname", "tblsearch",
                      "ssget", "vla-get-activedocument", "entnext"):
            self.assertNotIn(query, used)


def texts():
    return [cons(1, "short"), cons(3, "x"*120), cons(1, "y"*121), cons(1, "z"*255), cons(1, ""), cons(70, 1),
            cons(40, 2.5), [10, 1., 2, 3.], [Sym("schema"), TRUE, None], cons(1., "real code"), cons("a", "b"),
            cons(1, cons("a", 2)), [1, "TEXT", ["a"]], [1, "TEXT", ["a", "b"], 3], [1, "TEXT", "a"], [1, "TEXT", None],
            [1, "TEXT", ["a", 5]], [1., "TEXT", ["a"]], ["TEXT", "TEXT", ["a"]], [1, "text", ["a"]]]


class CodecEquivalenceTests(BothCores):
    def test_canonical_data_and_token_stream_are_identical(self):
        rows = texts()
        for value in (rows, [rows], [["id", "34", rows, [rows, None]]], cons(1, "pair"), rows[0], None, TRUE, 3, "s"*255):
            canonical = self.same("c3d-g6b-canonical", value)
            self.assertNotEqual(canonical[0], "stopped")
        for value in (rows, *rows, [1, "TEXT", ["q"*128]], [1, "TEXT", ["q"*129]], [Sym("unknown")], [nan], [inf], ["s"*129]):
            self.same("c3d-g6n-pack", value)

    def test_every_payload_decodes_to_the_same_value(self):
        for value in (texts(), [texts(), [texts()]], None, TRUE, 0, 1.5, "a", cons(1, 2.)):
            old, new = self.cores
            canonical = old.call("c3d-g6b-canonical", cells.deep(value))
            payload = old.call("c3d-g6n-pack", canonical)
            self.assertEqual(exact(new.call("c3d-g6n-unpack", payload)), exact(canonical))
            self.assertEqual(exact(old.call("c3d-g6n-unpack", payload)), exact(canonical))

    def test_every_damaged_token_is_refused_for_the_same_reason(self):
        value = [[1, "TEXT", ["a", "b"]], [70, "TEXT", ["c"]], cons(2, 3.), TRUE, None, Sym("schema"), "s", 7]
        payload = self.cores[0].call("c3d-g6n-pack", cells.deep(value))
        refused = 0
        for i, row in enumerate(payload):
            swapped = float(row.cdr) if isinstance(row.cdr, int) else row.cdr
            for bad in (cons(row.car, swapped), cons(float(row.car), row.cdr), cons(row.car+1, row.cdr), cons(row.car, 9),
                        cons(row.car, "Q"*129), cons(row.car, None), [row.car, 1., 2.], cons(row.car, -1), None):
                result = self.same("c3d-g6n-unpack", payload[:i] + [bad] + payload[i+1:])
                refused += result[0] == "stopped"
            self.same("c3d-g6n-unpack", payload[:i])
            self.same("c3d-g6n-unpack", payload[:i] + [payload[i]] + payload[i:])
        self.assertGreater(refused, 150)

    def test_depth_limits_apply_to_text_rows_too(self):
        for depth in range(20, 34):
            value = [1, "TEXT", ["deep"]]
            source = [cons(1, "deep")]
            for _ in range(depth):
                value, source = [value], [source]
            self.same("c3d-g6n-pack", value)
            self.same("c3d-g6b-canonical", source)
            payload = [cons(1, "C3D_G6_TYPED_V1")] + [cons(90, 6), cons(92, 1)]*depth + [
                cons(90, 6), cons(92, 3), cons(90, 2), cons(91, 1), cons(90, 4), cons(1, "TEXT"), cons(90, 6),
                cons(92, 1), cons(90, 4), cons(1, "deep")]
            self.same("c3d-g6n-unpack", payload)

    def limited(self, limit):
        """The size limits of both codecs with a small number in place of 100000."""
        def smaller(form):
            if isinstance(form, list):
                return [smaller(x) for x in form]
            return limit if type(form) is int and form == 100000 else form

        for vm in self.cores:
            names = ("c3d-g6b-canon-node", "c3d-g6n-emit", "c3d-g6n-pack")
            changed = {n: (vm.functions[n][0], smaller(vm.functions[n][1])) for n in names}
            self.enterContext(patch.dict(vm.functions, changed))

    def test_budgets_are_enforced_at_the_same_size(self):
        self.limited(60)
        for count in range(1, 24):
            # 3 canonical nodes for a text row; 10 tokens for its encoded form.
            self.same("c3d-g6b-canonical", [cons(1, "a")]*count)
            self.same("c3d-g6n-pack", [[1, "TEXT", ["a"]]]*count)
        self.assertIsInstance(self.same("c3d-g6n-pack", [[1, "TEXT", ["a"]]]*5), list)
        self.assertEqual(self.same("c3d-g6b-canonical", [cons(1, "a")]*20), ("stopped", "BIND_SOURCE_BUDGET"))
        self.assertEqual(self.same("c3d-g6n-pack", [[1, "TEXT", ["a"]]]*6), ("stopped", "STORE_SIZE"))

    def test_type_scan_accepts_only_the_five_ledger_tokens(self):
        typed = lambda *rows: self.cores[1].call("c3d-r19d-typed-p", list(rows) or None)
        good = [cons(90, 6), cons(92, 1), cons(91, 4), cons(40, 2.), cons(1, "a")]
        self.assertEqual(typed(*good), TRUE)
        for bad in (cons(90, 6.), cons(40, 2), cons(1, 5), cons(1., "a"), cons(70, 1), [90, 6], None, "x", cons(90, None)):
            self.assertIsNone(typed(*good, bad), bad)


if __name__ == "__main__":
    from unittest import main
    main()
