"""R19K: what changed against R19J, and the report of a drag without a profile cam."""
from math import pi
from unittest import TestCase
from unittest.mock import patch

import cells
from lisp import Sym, TRUE, cons
from oncancel import cancel_core
from onevery import every_core
from test_collision import record


def plain(form):
    """A definition as text, without the release name in its messages."""
    return repr(form).replace("R19J", "R19K")


class SourceTests(TestCase):
    CHANGED = {"c3d-ik-events", "c3d-r19c-commit", "c3d-r19c-frame-p", "c3d-r19c-publish"}
    ADDED = {"c3d-r19k-model", "c3d-r19k-path", "c3d-r19k-report"}

    def test_only_these_functions_differ_from_r19j(self):
        old, new = cancel_core().functions, every_core().functions
        self.assertEqual(set(new) - set(old), self.ADDED)
        self.assertEqual(set(old) - set(new), set())
        self.assertEqual({str(name) for name in old if plain(old[name]) != plain(new[name])}, self.CHANGED)

    def test_cmove_has_one_way_to_confirm(self):
        found = []

        def walk(name, form):
            if isinstance(form, list):
                if form and form[0] in ("c3d-r19c-commit", "c3d-pv-commit"):
                    found.append((str(name), str(form[0])))
                for part in form:
                    walk(name, part)
        for name, (_, body) in every_core().functions.items():
            walk(name, body)
        # The older route is left for C3D-R19B-PUBLISH alone. No command calls that one.
        self.assertCountEqual(found, [("c3d-ik-events", "c3d-r19c-commit"), ("c3d-r19b-publish", "c3d-pv-commit")])
        callers = [str(name) for name, (_, body) in every_core().functions.items() if "'c3d-r19b-publish'" in repr(body)]
        self.assertEqual(callers, [])

    def test_the_words_of_the_transaction_stay(self):
        # Rollback, recovery and the reason codes go by the operation name of R19C.
        text = repr(every_core().functions[Sym("c3d-r19c-publish")])
        self.assertIn("'PROFILE_COMMIT'", text)
        for name in ("c3d-g6b-publish", "c3d-g6b-rollback", "c3d-g6b-block", "c3d-g6-motion-transact"):
            self.assertEqual(plain(every_core().functions[Sym(name)]), plain(cancel_core().functions[Sym(name)]))


class Host(TestCase):
    def setUp(self):
        vm = every_core()
        self.call, self.g = vm.call, vm.globals
        profile = cells.deep(["FLAT", 0, 0, 0, 0, 0, [[0., 0.], [1., 0.], [0., 1.]]])
        self.pair = cells.deep([[Sym("layout"), cons(Sym("polygon"), TRUE)]])
        self.enterContext(patch.dict(self.g, {
            "getvar": lambda name: {"DWGNAME": "C3DEX15_LEVER.dxf", "MILLISECS": 700}[name],
            "*r17-profile*": profile, "*r17-pair*": None, "c3d-r17-active": lambda: self.g["*r17-pair*"],
            "*r19b-prime-ms*": None, "*r19b-fast*": None, "*r19b-full*": None, "*r19b-hits*": None,
            "*r19c-tally*": [0, 0., 0., 0., 0.], "*r19c-show-ms*": 0., "*r19h-ms*": None, "*r19h-io*": None,
            "*c3d-g6b-context*": cells.deep([[Sym("bodies"), ["a"], ["b"], ["c"]], [Sym("raw"), *[[i] for i in range(9)]]]),
        }))

    def rows(self, name, *args):
        return [(str(x[0]), x[1:] or None) if isinstance(x, list) else (str(x.car), x.cdr)
                for x in self.call(name, *args) or []]


class ReportTests(Host):
    MODEL = [("drawing", "C3DEX15_LEVER.dxf"), ("blocks", 3), ("ledger-rows", 9)]

    def test_the_profile_cam_keeps_its_names_and_the_others_have_none(self):
        names = ("SINGLE_PUBLISH", "NO_CHANGE")
        self.assertEqual([self.call("c3d-r19k-path", x) for x in names], list(names))
        # A round cam runs on the same functions, but its layout holds no polygon.
        self.g["*r17-pair*"] = cells.deep([[Sym("layout"), cons(Sym("polygon"), None)]])
        self.assertEqual([self.call("c3d-r19k-path", x) for x in names], list(names))
        self.g["*r17-pair*"] = self.pair
        self.assertEqual([self.call("c3d-r19k-path", x) for x in names], ["PROFILE_SINGLE_PUBLISH", "PROFILE_NO_CHANGE"])

    def test_size_of_the_drawing(self):
        self.assertEqual(self.rows("c3d-r19k-model"), self.MODEL)
        self.g["*r17-pair*"] = self.pair
        self.assertEqual(self.rows("c3d-r19k-model"), [self.MODEL[0], ("kind", "FLAT"), ("facets", 3), *self.MODEL[1:]])
        self.g["*c3d-g6b-context*"] = None
        self.assertEqual(self.rows("c3d-r19k-model")[-2:], [("blocks", 0), ("ledger-rows", 0)])

    def test_the_order_of_r19j_stays_for_the_profile_cam(self):
        self.g.update({"*r17-pair*": self.pair, "*r19b-prime-ms*": 16., "*r19b-fast*": 4, "*r19b-full*": 0,
                       "*r19b-hits*": 2, "*r19c-tally*": [2, 8., 2., 4., 6.], "*r19c-show-ms*": 5.})
        self.assertEqual(self.rows("c3d-r19k-report", 31.), [
            ("profile-prime-ms", 16.), ("preview-sampleat", 4), ("preview-track", 0), ("preview-reuse", 2),
            ("drive-start-ms", 31.), ("mean-plan-ms", 4.), ("mean-input-check-ms", 1.), ("mean-final-check-ms", 2.),
            ("mean-display-ms", 3.), ("mean-show-ms", 2.5), self.MODEL[0], ("kind", "FLAT"), ("facets", 3), *self.MODEL[1:]])

    def test_another_mechanism_has_the_shared_fields_only(self):
        # The counters of the profile sampler are bound in every CMOVE, but empty.
        self.g["*r19c-tally*"] = [2, 8., 2., 4., 6.]
        self.assertEqual([x for x, _ in self.rows("c3d-r19k-report", 31.)], [
            "drive-start-ms", "mean-plan-ms", "mean-input-check-ms", "mean-final-check-ms", "mean-display-ms",
            "mean-show-ms", "drawing", "blocks", "ledger-rows"])


class DecisionTests(Host):
    @staticmethod
    def snapshot(x, angle, **more):
        turn = [Sym("rotation"), [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]
        return cells.deep(record(poses=[["PART_001", [Sym("position"), x, 0., 0.], turn]], coordinates=[angle], **more))

    def test_a_whole_turn_is_a_move(self):
        """It ends in the same place with another angle. Only a confirmation without either writes nothing."""
        done = []
        note = lambda name: lambda *args: done.append(name) or [TRUE]
        self.g.update({
            "*c3d-pv-active*": TRUE, "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "*c3d-pv-confirmed*": ["PREVIEW_CONFIRMED", "tok", 3], "*c3d-pv-sequence*": 3,
            "*sm-g6-state*": cells.deep(record(last=self.snapshot(4., .5, serial=1))), "c3d-g6u-verify": lambda: TRUE,
            "c3d-r19c-publish": note("publish"), "c3d-g6u-end": note("end"), "c3d-r19c-stats": lambda *_: None})
        for label, x, angle, way in (("unmoved", 4., .5, "end"), ("a whole turn", 4., .5+2*pi, "publish"),
                                     ("another place", 5., .5, "publish"), ("both", 5., .7, "publish")):
            with self.subTest(label):
                done.clear()
                self.g["*c3d-pv-last*"] = self.snapshot(x, angle)
                self.assertEqual((self.call("c3d-r19c-commit"), done), ([TRUE], [way]))


if __name__ == "__main__":
    from unittest import main
    main()
