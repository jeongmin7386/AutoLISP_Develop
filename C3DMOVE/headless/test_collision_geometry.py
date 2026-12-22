"""Independent fixtures for the CMOVE solid transforms and screw-step bounds."""
from copy import deepcopy
from itertools import product
import math
import unittest
from unittest.mock import patch

from lisp import Sym, cons
from support import core


def body(box, base=None, chain=None):
    rows = [cons(Sym("id"), "1:A1:B"), cons(Sym("owner"), "A"),
            cons(Sym("box"), box), cons(Sym("chain"), chain)]
    if base is not None:
        rows.extend([cons(Sym("part"), "arm"), cons(Sym("base"), base)])
    return rows


def field(row, key):
    return core().call("c3d-get", Sym(key), row)


def pose(origin, rotation=None):
    if rotation is None:
        rotation = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]
    return core().call("c3d-g6-pose", origin, rotation)


def screw(axis, pivot, angle, travel=0.):
    """Generate the absolute motion about a line, independently of the LSP."""
    x, y, z = [v / math.hypot(*axis) for v in axis]
    c, s = math.cos(angle), math.sin(angle)
    k = 1 - c
    r = [[c + k*x*x, k*x*y - s*z, k*x*z + s*y],
         [k*y*x + s*z, c + k*y*y, k*y*z - s*x],
         [k*z*x - s*y, k*z*y + s*x, c + k*z*z]]
    origin = [p + travel*v - sum(a*b for a, b in zip(row, pivot))
              for p, v, row in zip(pivot, (x, y, z), r)]
    return origin, r


def transform(point, origin, rotation):
    return [t + sum(a*b for a, b in zip(row, point))
            for t, row in zip(origin, rotation)]


class CollisionGeometryTests(unittest.TestCase):
    def assert_contains(self, bounds, point):
        for low, value, high in zip(bounds[0], point, bounds[1]):
            self.assertLessEqual(low, value)
            self.assertLessEqual(value, high)

    def test_stationary_and_unbound_keep_original_bounds(self):
        call = core().call
        bounds = [[-2., 0., -3.], [0., 2., 1.]]
        for origin in (None, pose([0., 0., 0.])):
            solid = body(bounds, origin)
            self.assertEqual(call("c3d-ci-placed", solid, origin), solid)
            self.assertEqual(call("c3d-ci-sweep", solid, origin, origin), bounds)

    def test_nested_leaf_preserves_scale_and_applies_world_delta_last(self):
        call = core().call
        # Source leaf (x,y,z) -> (2x+1,y-2,z). Parent then turns +90
        # degrees about Z and translates by (10,20,30).
        leaf = [[2., 0., 0., 1.], [0., 1., 0., -2.], [0., 0., 1., 0.], [0., 0., 0., 1.]]
        root = [[0., -1., 0., 10.], [1., 0., 0., 20.], [0., 0., 1., 30.], [0., 0., 0., 1.]]
        base = pose([10., 20., 30.], [r[:3] for r in root[:3]])
        solid = body([[11., 21., 30.], [12., 23., 31.]], base, [leaf, root])
        original = deepcopy(solid)
        target = pose([-4., 3., 9.], [[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
        placed = call("c3d-ci-placed", solid, target)
        self.assertEqual(solid, original)
        for key in ("owner", "id", "base", "part"):
            self.assertEqual(field(placed, key), field(solid, key))
        for x, y, z in product((0., 1.), repeat=3):
            p = [x, y, z]
            for matrix in field(placed, "chain"):
                p = call("c3d-d6-map-point", matrix, p)
            expected = [2*x-3, 3-z, 7+y]
            self.assertLess(math.dist(p, expected), 1e-12)
            self.assert_contains(field(placed, "box"), expected)

    def test_slider_crossing_thin_obstacle_only_interior_intersects(self):
        call = core().call
        solid = body([[0., 1., 0.], [1., 2., 1.]], pose([0., 0., 0.]))
        a, b = pose([-5., 0., 0.]), pose([8., 0., 0.])
        obstacle = [[0.021, 1.1, 0.3], [0.022, 1.2, 0.5]]
        for endpoint in (a, b):
            bounds = field(call("c3d-ci-placed", solid, endpoint), "box")
            self.assertGreater(call("c3d-d6-gap", bounds, obstacle), 0.)
        swept = call("c3d-ci-sweep", solid, a, b)
        self.assertEqual(call("c3d-d6-gap", swept, obstacle), 0.)
        self.assertLess(math.dist(swept[0], [-5., 1., 0.]), 1e-8)
        self.assertLess(math.dist(swept[1], [9., 2., 1.]), 1e-8)

    def test_half_turn_about_distant_pin_encloses_both_arc_directions(self):
        call = core().call
        base = pose([0., 0., 0.])
        solid = body([[11., 7., 1.], [11.1, 7.1, 1.1]], base)
        target = pose(*screw([0., 0., 1.], [3., 7., 1.], math.pi))
        swept = call("c3d-ci-sweep", solid, base, target)
        for middle in ([3., 15.1, 1.], [3., -1.1, 1.]):
            self.assert_contains(swept, middle)

    def test_oblique_screw_sweep_contains_intermediate_xyz_of_all_corners(self):
        call = core().call
        box = [[-3., 5., 2.], [0., 5.5, 4.]]
        solid = body(box, pose([0., 0., 0.]))
        for angle in (-2.61, .0000001, .29, math.pi - 1e-7):
            def motion(fraction):
                return screw([1., -4., 2.], [9., .2, -1.], .42 + angle*fraction, 2.1*fraction)

            a, b = pose(*motion(0)), pose(*motion(1))
            swept = call("c3d-ci-sweep", solid, a, b)
            self.assertEqual(call("c3d-ci-sweep", solid, b, a), swept)
            for i in range(101):
                frame = motion(i / 100)
                for corner in product(*zip(*box)):
                    self.assert_contains(swept, transform(corner, *frame))

    def test_invalid_boxes_chains_and_poses_do_not_turn_into_static_geometry(self):
        # D6C records a reason and invokes EXIT. Keep this handler local.
        def reject():
            raise ValueError(core().globals["*dc-error*"])

        bounds = [[0., 0., 0.], [1., 1., 1.]]
        base = pose([0., 0., 0.])
        reflected = pose([0., 0., 0.], [[-1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
        with patch.dict(core().globals, {"exit": reject}):
            for invalid, candidate in ((body(bounds[::-1]), None),
                                       (body(bounds, base, [[[0.]]]), base),
                                       (body(bounds, base), None),
                                       (body(bounds), base),
                                       (body(bounds, base), reflected)):
                with self.assertRaisesRegex(ValueError, "^COLLISION_"):
                    core().call("c3d-ci-placed", invalid, candidate)
            with self.assertRaisesRegex(ValueError, "^COLLISION_"):
                core().call("c3d-ci-sweep", body(bounds, base), base, None)
