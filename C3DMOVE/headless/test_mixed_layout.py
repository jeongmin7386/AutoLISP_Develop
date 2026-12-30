"""Independent tests of the five-leaf continuous-contact certificate."""
import unittest
from copy import deepcopy
from unittest.mock import patch

import support
from lisp import BUILTINS, Sym
from test_branch_hotfix import strict_nth
from test_mixed_prep import HANDLES, PATHS


class MixedLayoutTests(unittest.TestCase):
    def setUp(self):
        self.vm = support.mixed_core()
        self.call = self.vm.call
        self.raw = [
            [PATHS[0], [-2., -2., 0.], [22., 2., 10.]],
            [PATHS[1], [16., 5., 0.], [24., 10., 10.]],
            [PATHS[2], [8., 12., 0.], [36., 16., 10.]],
            [PATHS[3], [28., 21., 0.], [39., 26., 10.]],
            [PATHS[4], [28., 34., 0.], [39., 38., 10.]],
        ]
        self.profiles = {PATHS[0]: ["PROFILE", [-2., -2., 0.], [22., 2., 10.]],
                         PATHS[2]: ["PROFILE", [-2., -2., 0.], [26., 2., 10.]]}
        self.origins = [[0., 0., 0.], [16., 5., 0.], [10., 14., 0.], [28., 21., 0.]]
        self.v = [0., 5., 0., 21.]
        for p in (patch.dict(BUILTINS, {"nth": strict_nth}),
                  patch.dict(self.vm.globals, {"c3d_ci22_box_8": lambda path: "BOX",
                      "vl-string-search": lambda part, s: s.index(part) if part in s else None,
                      "substr": lambda s, i, n: s[i-1:i-1+n],
                      "c3d_ci22_lever_8": lambda path, angle, pivot: self.profiles.get(path)})):
            p.start()
            self.addCleanup(p.stop)

    def layout(self, raw=None):
        scan = self.call("c3d-ci22-decode", ["OK", 0, *deepcopy(raw or self.raw)], HANDLES)
        bodies = [self.call("c3d-r14-leaf", handle, scan) for handle in HANDLES + ["4C"]]
        return self.call("c3d-r15-dimensions", bodies, scan, self.origins, self.v)

    def test_dimensions_come_from_native_proofs_even_for_rescaled_and_offset_drawing(self):
        for _, lo, hi in self.raw:
            for p in (lo, hi):
                p[:] = [2. * x + offset for x, offset in zip(p, (11., -25., 5.))]
        for _, lo, hi in self.profiles.values():
            for p in (lo, hi):
                p[:] = [2.*v for v in p]
        for p in self.origins:
            p[:] = [2. * x + offset for x, offset in zip(p, (11., -25., 5.))]
        self.v = [0., -15., 0., 17.]
        dims = self.layout(list(reversed(self.raw)))
        profile = self.call("c3d-get", Sym("profile"), dims)
        self.assertEqual(profile, [44., 4., -25., 3., 12., 4., 52., 10., 33.])
        step = self.call("c3d-r15-solve", profile, self.v, 0, .6)
        self.assertEqual(self.call("c3d-get", Sym("status"), step), "STOP")
        self.assertAlmostEqual(self.call("c3d-get", Sym("values"), step)[3], 33.)

    def test_reject_overhang_at_start_or_end_of_either_swept_arc(self):
        self.assertIsNotNone(self.layout())
        for slide, side, edge in [(1, 2, 21.9), (3, 2, 35.9), (3, 1, 32.)]:
            with self.subTest(slide=slide, edge=edge):
                raw, x = deepcopy(self.raw), self.origins[slide][0]
                raw[slide][side][0] = edge
                if side == 1:
                    self.origins[slide][0] = edge
                self.assertIsNone(self.layout(raw))
                self.origins[slide][0] = x

    def test_stationary_and_nonadjacent_bodies_must_stay_separated(self):
        for i, side, axis, v in [(1, 2, 0, 28.1), (4, 1, 0, 21.),
                                (4, 1, 2, 10.), (4, 1, 1, 25.5)]:
            with self.subTest(index=i, axis=axis):
                raw = deepcopy(self.raw)
                raw[i][side][axis] = v
                self.assertIsNone(self.layout(raw))
        # Extending C behind its pivot invalidates the A/C separation proof.
        self.raw[2][1][0] = 4.
        self.profiles[PATHS[2]][1][0] = -6.
        self.assertIsNone(self.layout())

    def test_unproven_asymmetric_or_extra_geometry_cannot_enter_mixed_mode(self):
        self.assertIsNone(self.layout(self.raw + [["4D", [65., 0., 0.], [70., 5., 5.]]]))
        self.profiles[PATHS[2]][1][1] = -1.75
        self.raw[2][1][1] = 12.25
        self.assertIsNone(self.layout())
        self.profiles[PATHS[2]] = ["PROFILE"]
        self.assertIsNone(self.layout())
