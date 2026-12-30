"""Exercise the L24 G6 solver and mate residuals using analytic geometry."""

import math
import unittest

from lisp import Sym
from support import core


ORIGIN = [0.0, 0.0, 0.0]
Z = [0.0, 0.0, 1.0]
IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
QUARTER_TURN = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]


class SolverAndMateTests(unittest.TestCase):
    def setUp(self):
        self.call = core().call
        self.world = self.call("c3d-g6-world-pose")

    def assertVectorClose(self, vector, expected, tolerance=1e-8):
        self.assertEqual(len(vector), len(expected))
        for actual, target in zip(vector, expected):
            self.assertAlmostEqual(actual, target, delta=tolerance)

    def test_driven_pin_recovers_offset_pivot_motion(self):
        # The origin must translate as the body rotates around (2, 0, 0).
        # This checks an actual LM solve including its Jacobian and pivoted QR.
        pivot = [2.0, 0.0, 0.0]
        edges = [["WORLD", "LINK", pivot, Z, pivot, Z]]
        angle = 0.35
        result = self.call("c3d-g6-graph-solve-at", edges, ["LINK"], [self.world],
                           0, Z, angle, 6, 1e-6, 1e-6)
        self.assertEqual(self.call("c3d-get", Sym("STATUS"), result), "CONVERGED")
        self.assertLess(self.call("c3d-get", Sym("RESIDUAL-NORM"), result), 1e-9)
        self.assertVectorClose(self.call("c3d-get", Sym("X"), result), [
            2 * (1 - math.cos(angle)), -2 * math.sin(angle), 0.0, 0.0, 0.0, angle,
        ])

    def test_pin_allows_spin_but_measures_origin_and_axis_errors(self):
        spin = self.call("c3d-g6-pose", ORIGIN, QUARTER_TURN)
        def residual(pose, axis):
            return self.call("c3d-g6-pin-residual", pose, ORIGIN, axis,
                             self.world, ORIGIN, Z)

        self.assertVectorClose(residual(spin, Z), [0.0] * 5)
        moved = self.call("c3d-g6-pose", [1.0, -2.0, 3.0], IDENTITY)
        self.assertVectorClose(residual(moved, [1.0, 0.0, 0.0]), [1.0, -2.0, 3.0, 0.0, -1.0])

    def test_duplicate_constraint_rows_do_not_increase_rank(self):
        # Only the second coordinate is observable, even with three measurements.
        reduced = self.call("c3d-g6-qr-reduce", [[0, 1], [0, 2], [0, -1]], [3, 6, -3])
        self.assertEqual(self.call("c3d-get", Sym("RANK"), reduced), 1)
        self.assertEqual(self.call("c3d-get", Sym("PERM"), reduced), [1, 0])

    def test_concentric_mate_allows_axial_motion_and_detects_radial_error(self):
        for xy, lateral in [([0.0, 0.0], 0.0), ([3.0, 4.0], 5.0)]:
            with self.subTest(xy=xy):
                moved = self.call("c3d-g6-pose", xy + [7.0], QUARTER_TURN)
                residual = self.call("c3d-g6-concentric-residual", moved, ORIGIN, Z,
                                     self.world, ORIGIN, Z)
                self.assertEqual(len(residual), 4)
                self.assertVectorClose(residual[:2], [0.0, 0.0])
                self.assertAlmostEqual(math.hypot(*residual[2:]), lateral)

    def test_slider_allows_travel_but_detects_twist(self):
        for rotation, twist in [(IDENTITY, 0.0), (QUARTER_TURN, 1.0)]:
            with self.subTest(twist=twist):
                moved = self.call("c3d-g6-pose", [0.0, 0.0, 7.0], rotation)
                residual = self.call("c3d-g6-slider-residual", self.world, ORIGIN, Z,
                                     moved, ORIGIN, IDENTITY)
                self.assertVectorClose(residual, [0.0, 0.0, 0.0, 0.0, twist])

    def test_plane_mate_reports_signed_normal_gap(self):
        for gap in [-2.5, 0.0, 2.5]:
            with self.subTest(gap=gap):
                moved = self.call("c3d-g6-pose", [3.0, 4.0, gap], QUARTER_TURN)
                residual = self.call("c3d-g6-plane-residual", moved, ORIGIN, Z,
                                     self.world, ORIGIN, Z)
                self.assertVectorClose(residual, [gap, 0.0, 0.0])
