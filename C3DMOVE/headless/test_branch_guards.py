"""Test R12 proposal validation and legacy motions on the assembled R12 core."""
from math import sqrt
from unittest import TestCase
from unittest.mock import patch

import support
import test_relay_guards
from lisp import Sym, TRUE
from test_arrow_loop import tick
from test_branch_loop import BranchFixture, DOWN, X, Y
from test_relay_demo import slide, wall
from test_relay_loop import RelayFixture
from test_wedge_loop import WedgeFixture


class BranchProof(BranchFixture, TestCase):
    def test_parent_direction_time_and_rate_must_agree_with_actual_slopes(self):
        self.sliders()
        bodies, walls = self.g["*r12-branch*"]
        slides = [self.call("c3d-r11-slide", s, self.get(self.source, "poses")) for s in bodies]
        axes = [X, Y, Y]
        limits = [[None, None] for _ in slides]
        step = self.call("c3d-r12-solve", slides, walls, axes, X, 14., 0., limits, None)
        def valid(s):
            return self.call("c3d-r12-valid-tree", s, slides, axes, X, 14., limits)
        def edit(s, **fields):
            for key, value in fields.items():
                s = self.call("c3d-put", Sym(key), value, s)
            return s
        self.assertTrue(valid(step))
        for data in (dict(parents=[None, 2, 1], fanout=1), dict(parents=[None, 0, 1], fanout=1),
                     dict(parents=[None, 0, None], fanout=1), dict(parents=[1, 0, 0]),
                     dict(directions=[X, Y, Y]), dict(directions=[X, DOWN, DOWN]),
                     dict(ratios=[1., 1., .5], distances=[14., 4., 2.]),
                     dict(entries=[0., 8., 10.], distances=[14., 3., 2.]),
                     dict(fanout=1), dict(distances=[14., 2., 0.])):
            self.assertIsNone(valid(edit(step, **data)), data)

    def test_roundoff_retry_reduces_both_siblings_equally(self):
        self.sliders()
        slides = self.call("c3d-branch-demo-parts", 0., 0., 0.)
        step = self.call("c3d-r12-solve", slides, None, [X, Y, Y], X, 14., 0., [[None, None]]*3, None)
        result = self.call("c3d-r11-trim", step)
        a, b, c = self.get(result, "distances")
        self.assertLess(a, 14.)
        self.assertLess(b, 2.)
        self.assertEqual(b, c)
        self.assertGreater(2.*b, a-10.)
        self.assertEqual(self.call("c3d-r12-level", 3, [0, 2, 1, 3], [None, 0, 0, 2]), 2)
        self.assertEqual(self.call("c3d-r12-level", 3, [0, 2, 1, 3], None), 3)

    def test_only_current_assembly_pairs_can_receive_an_exception(self):
        self.sliders()
        bodies, walls = self.g["*r12-branch*"]
        a, b, c, other = [self.call("c3d-put", Sym("moving"), TRUE, row)
                          for row in bodies + walls]
        other = self.call("c3d-put", Sym("part"), "A", other)
        def check(first, second, gap=0., phase="PREVIEW"):
            return self.call("c3d-r12-verify-pair", first, second, gap, phase)
        self.assertIsNone(check(a, b))
        keys = [[self.call("c3d-r9-key", row) for row in pair] for pair in
                ((a, b), (a, c), (other, b))]
        self.g["*r11-verified*"] = ["PREVIEW", 0., keys]
        self.assertTrue(check(a, b))
        self.assertTrue(check(c, a))
        self.assertIsNone(check(b, c))
        self.assertIsNone(check(other, b))
        self.assertIsNone(check(a, b, gap=1.))
        self.assertIsNone(check(a, c, phase="COMMIT"))

    def test_fractional_two_sided_stroke_with_retreat_and_renewed_contact(self):
        self.sliders()
        xs = (9.981, 10.013, 10.5271, 11.53, 12.85, 13.90123, 12.943, 13.611, 14.11, 15.824)
        self.events(*(tick(30+i*20, 0, x) for i, x in enumerate(xs)), ["CLICK", "tok", 250.])
        self.assertEqual(len(self.draws), len(xs))
        peak = 10.
        for i, x in enumerate(xs):
            peak = max(peak, x)
            self.frame(i, x, 6.+.5*(peak-10.), -9.-.5*(peak-10.))
        self.accepted(len(xs), "PUSH")
        self.assertEqual(self.detail("branch-frames"), 7)

    def test_one_stroke_drives_two_orthogonal_targets_at_unequal_rates(self):
        # Two support planes x+2y=42 and x+z=32. Separate the targets
        # along the extrusion directions to prevent cross contact.
        k, h = 1./sqrt(5.), 1./sqrt(2.)
        z = [0., 0., 1.]
        slides = [
            slide("A", [0., 0., 0.], [12., 10., 10.]),
            slide("B", [16., 6., 0.], [30., 19., 3.], [-k, -2.*k, 0.], [16., 13., 0.]),
            slide("C", [16., 0., 2.], [30., 3., 21.], [-h, 0., -h], [16., 0., 16.])]
        axes = [X, Y, z]
        limits = [[None, None]]*3
        ceiling = wall("D", [16., 0., 26.], [30., 3., 28.])
        for request, distance, state in [(14., 14., "PUSH"), (21., 15., "STOP")]:
            step = self.call("c3d-r12-solve", slides, [ceiling], axes, X, request, 0., limits, None)
            self.assertEqual(self.get(step, "status"), state)
            self.assertEqual(self.get(step, "directions"), axes)
            self.assertEqual(self.get(step, "ratios"), [1., .5, 1.])
            self.assertEqual(self.get(step, "parents"), [None, 0, 0])
            self.assertTrue(self.call("c3d-r12-valid-tree", step, slides, axes, X, request, limits))
            for actual, target in zip(self.get(step, "distances"),
                                      [distance, (distance-10.)*.5, distance-10.], strict=True):
                self.assertAlmostEqual(actual, target, delta=.001)


class R12Host:
    def setUp(self):
        with patch.object(support, "relay_core", support.branch_core):
            super().setUp()
        for key in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                    "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[key + "_23"] = self.g.pop(key + "_22")

    def dispatch(self):
        self.box.reset_mock()
        self.call("c3d-r12-start")
        self.assertIsNone(self.g["*r12-branch*"])
        self.assertIsNone(self.g["*r12-guard*"])
        self.ramp.assert_not_called()


class ParallelPair(R12Host, test_relay_guards.ParallelPair):
    pass


class ParallelChain(R12Host, test_relay_guards.ParallelChain):
    pass


class WedgePair(R12Host, test_relay_guards.R11Host, WedgeFixture, TestCase):
    def test_two_sliders_still_lift_on_one_ramp(self):
        self.sliders()
        self.call("c3d-r12-start")
        self.assertIsNone(self.g["*r12-branch*"])
        self.events(tick(30, 0, 16.), ["CLICK", "tok", 50.])
        self.frame(0, 16., 13.)
        self.accepted(1, "PUSH")


class SerialRelay(R12Host, RelayFixture, TestCase):
    def test_r11_example_remains_a_serial_relay(self):
        self.sliders()
        self.call("c3d-r12-start")
        self.events(tick(30, 0, 20.), ["CLICK", "tok", 50.])
        self.frame(0, 20., 17., 26.)
        self.accepted(1, "PUSH")
        self.assertEqual(self.detail("parents"), [None, 0, 1])
        self.assertEqual(self.detail("max-fanout"), 1)
        self.assertEqual(self.detail("branch-frames"), 0)
