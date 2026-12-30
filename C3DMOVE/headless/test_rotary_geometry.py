"""Compare the R14 contact law against the actual corners and an analytic inverse."""
from math import asin, atan, cos, hypot, nextafter, pi, radians, sin
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym
from support import rotary_core


def inverse(y):
    return max(0., asin(y / hypot(20., 2.)) - atan(.1))


def top(angle):
    return max(x*sin(angle) + y*cos(angle) for x in (-2., 20.) for y in (-2., 2.))


class RotaryGeometryTests(TestCase):
    def setUp(self):
        vm = rotary_core()
        self.call, self.g = vm.call, vm.globals
        forbidden = Mock(side_effect=AssertionError("Unexpected drawing or host access"))
        self.enterContext(patch.dict(vm.globals, {name: forbidden for name in (
            "getvar", "setvar", "command-s", "entget", "entmod", "ssget", "c3d-ci-capture",
            "c3d-ci-probe", "c3d-jm-permit", "c3d-jm-native", "c3d-g6-motion-transact",
        )}))

    def get(self, result, field):
        return self.call("c3d-get", Sym(field), result)

    def solve(self, a, y, driver, delta):
        return self.call("c3d-r14-solve", a, y, driver, delta)

    def step(self, a, y, driver, delta, status, angle, pos):
        result = self.solve(a, y, driver, delta)
        self.assertEqual(self.get(result, "status"), status, result)
        self.assertIsNone(self.get(result, "block-reason"))
        new_a, new_y = self.get(result, "angle"), self.get(result, "y")
        self.assertAlmostEqual(new_a, angle, delta=3.e-12)
        self.assertAlmostEqual(new_y, pos, delta=4.e-12)
        self.assertTrue(self.call("c3d-r14-safe", new_a, new_y))
        self.assertTrue(0. <= new_a <= pi / 3. and 2. <= new_y <= 16.)
        self.assertLessEqual(top(new_a), new_y+1.e-12)
        da, dy = new_a-a, new_y-y
        drive, follow = (da, dy) if driver == "LEVER" else (dy, da)
        self.assertEqual(self.get(result, "drive"), abs(drive))
        self.assertEqual(self.get(result, "follow"), abs(follow))
        self.assertGreaterEqual(drive*delta, 0.)
        self.assertLessEqual(abs(drive), abs(delta)+1.e-14)
        if follow:
            self.assertGreater(drive*follow, 0.)
            self.assertAlmostEqual(top(new_a), new_y, delta=4.e-12)
        bracket = self.get(result, "bisection")
        if status != "STOP":
            self.assertIsNone(bracket)
        else:
            self.assertEqual(self.get(bracket, "method"), "ROTARY_SUPPORT")
            self.assertEqual(self.get(bracket, "unit"), "RAD" if driver == "LEVER" else "MM")
            self.assertEqual(self.get(bracket, "safe"), abs(drive))
            self.assertEqual(self.get(bracket, "safe-y"), new_y)
            self.assertLessEqual(self.get(bracket, "safe"), self.get(bracket, "blocked"))
            self.assertLessEqual(self.get(bracket, "blocked"), abs(delta)+1.e-14)
            self.assertGreaterEqual(self.get(bracket, "blocked-y"), 16.)
            self.assertLessEqual(self.get(bracket, "width"), self.get(bracket, "tolerance"))
            self.assertLessEqual(self.get(bracket, "iterations"), 60)
            self.assertAlmostEqual(self.get(bracket, "width-mm"), self.get(bracket, "blocked-y")-new_y)
            self.assertLessEqual(self.get(bracket, "width-mm"), .001)
        return new_a, new_y

    def test_support_point_is_inside_the_slider_and_height_is_strictly_increasing(self):
        last = 0.
        for degrees in range(61):
            a = radians(degrees)
            self.assertTrue(6. < 20.*cos(a)-2.*sin(a) < 24.)
            actual = self.call("c3d-r14-height", a)
            self.assertEqual(actual, top(a))
            self.assertGreater(actual, last)
            last = actual

    def test_translated_scaled_lever_in_both_directions_and_dynamic_scope(self):
        default = [20., 2., 0., 16.]
        self.assertEqual(self.call("c3d-r14g-profile"), default)
        with patch.dict(self.g, {"*r14-profile*": None}):
            self.assertEqual(self.call("c3d-r14g-profile"), default)
        p = [30., 3., 5., 29.]
        with patch.dict(self.g, {"*r14-profile*": p}):
            self.assertEqual(self.call("c3d-r14g-profile"), p)
            self.assertEqual(self.call("c3d-r14-height", 0.), 8.)
            self.assertFalse(self.call("c3d-r14-safe", 0., 7.999999))
            self.assertFalse(self.call("c3d-r14-safe", 0., 29.000001))
            self.assertTrue(self.call("c3d-r14-safe", 0., 29.))
            lifted = self.solve(0., 17., "LEVER", .5)
            y = 5.+30.*sin(.5)+3.*cos(.5)
            self.assertEqual(self.get(lifted, "status"), "PUSH")
            self.assertAlmostEqual(self.get(lifted, "y"), y, delta=1.e-13)
            self.assertAlmostEqual(self.get(lifted, "follow"), y-17., delta=1.e-13)
            back = self.solve(.5, y, "SLIDER", 17.-y)
            self.assertEqual(self.get(back, "status"), "PUSH")
            self.assertAlmostEqual(self.get(back, "angle"), inverse(8.), delta=2.e-15)
            low = self.solve(.5, y, "SLIDER", -100.)
            self.assertEqual(self.get(low, "status"), "LIMIT")
            self.assertEqual((self.get(low, "angle"), self.get(low, "y")), (0., 8.))
            stop = self.solve(0., 17., "LEVER", 1.)
            self.assertAlmostEqual(self.get(stop, "angle"), inverse(16.), delta=2.e-15)
            for result in (stop, self.solve(.5, y, "SLIDER", 20.)):
                self.assertEqual(self.get(result, "status"), "STOP")
                self.assertAlmostEqual(self.get(result, "y"), 29., delta=1.e-12)
                self.assertLessEqual(self.get(result, "y"), 29.)
                self.assertGreaterEqual(self.get(self.get(result, "bisection"), "blocked-y"), 29.)
        self.assertEqual(self.call("c3d-r14g-profile"), default)
        self.assertEqual(self.call("c3d-r14-height", 0.), 2.)

    def test_long_lever_precision_negative_origins_and_ceiling_at_sixty_degrees(self):
        for length, tip, pivot, ceiling in (
                (10000., 100., -150., 8500.),
                (10000., 5000., 300., 11100.),
                (15., .75, -22., -11.),
                (20., 2., 0., top(pi/3.))):
            p = [length, tip, pivot, ceiling]
            with self.subTest(profile=p), patch.dict(self.g, {"*r14-profile*": p}):
                self.assertEqual(self.call("c3d-r14g-profile"), p)
                floor = pivot+tip
                lever = self.solve(0., floor, "LEVER", 2.)
                slider = self.solve(0., floor, "SLIDER", 1.e6)
                for result in (lever, slider):
                    self.assertEqual(self.get(result, "status"), "STOP")
                    b = self.get(result, "bisection")
                    self.assertLessEqual(self.get(b, "iterations"), 60)
                    self.assertLessEqual(self.get(b, "width"), self.get(b, "tolerance"))
                    self.assertLessEqual(self.get(b, "safe-y"), ceiling)
                    self.assertGreaterEqual(self.get(b, "blocked-y"), ceiling)
                    self.assertLessEqual(self.get(b, "width-mm"), 2.e-11)
                self.assertLessEqual(self.get(self.get(lever, "bisection"), "width"), 1.e-15)
                cap = asin((ceiling-pivot)/hypot(length, tip))-atan(tip/length)
                self.assertAlmostEqual(self.get(lever, "angle"), cap, delta=3.e-15)
                target = (ceiling+floor)*.5
                down = self.solve(self.get(lever, "angle"), ceiling, "SLIDER", target-ceiling)
                a, y = self.get(down, "angle"), self.get(down, "y")
                self.assertEqual(self.get(down, "status"), "PUSH")
                self.assertAlmostEqual(pivot+length*sin(a)+tip*cos(a), y, delta=2.e-11)
                self.assertTrue(self.call("c3d-r14-safe", a, y))

    def test_bad_profiles_are_never_replaced_by_the_example_dimensions(self):
        for profile in ("wrong", [20., 2., 0.], [20., 2., 0., 16., 8.],
                        [20., None, 0., 16.], [20., 2., float("nan"), 16.],
                        [20., 2., 0., float("inf")], [0., 2., 0., 16.],
                        [10000.001, 2., 0., 16.], [20., 0., 0., 16.],
                        [20., 12., 0., 16.], [20., (10.-.000009)/sin(pi/3.), 0., 16.],
                        [20., 2., 0., 2.], [20., 2., 0., 19.]):
            with self.subTest(profile=profile), patch.dict(self.g, {"*r14-profile*": profile}):
                self.assertIsNone(self.call("c3d-r14g-profile"))
                self.assertIsNone(self.call("c3d-r14-height", 0.))
                self.assertFalse(self.call("c3d-r14-safe", 0., 8.))
                result = self.solve(0., 8., "LEVER", .5)
                self.assertEqual(self.get(result, "status"), "BLOCKED")
                self.assertEqual(self.get(result, "block-reason"), "INVALID_PROFILE")
                self.assertEqual(self.get(result, "drive"), 0.)
                self.assertEqual(self.get(result, "follow"), 0.)

    def test_exact_touch_is_stationary_until_the_next_inward_step(self):
        touch = inverse(8.)
        self.step(0., 8., "LEVER", touch, "FREE", touch, 8.)
        self.step(touch, 8., "LEVER", .01, "PUSH", touch+.01, top(touch+.01))
        self.step(touch, 9., "SLIDER", -1., "FREE", touch, 8.)
        self.step(touch, 8., "SLIDER", -.01, "PUSH", inverse(7.99), 7.99)
        for driver in ("LEVER", "SLIDER"):
            self.step(touch, 8., driver, 0., "FREE", touch, 8.)

    def test_lower_limits_never_reverse_or_drag(self):
        for d in (-.1, -1.e12):
            self.step(0., 8., "LEVER", d, "LIMIT", 0., 8.)
            self.step(0., 2., "SLIDER", d, "LIMIT", 0., 2.)
        self.step(.5, 13., "LEVER", -.5, "LIMIT", 0., 13.)
        self.step(.5, 13., "SLIDER", -11., "LIMIT", 0., 2.)
        self.step(.5, 13., "SLIDER", -20., "LIMIT", 0., 2.)
        self.step(.5, 13., "LEVER", -.25, "FREE", .25, 13.)
        self.step(.5, 13., "SLIDER", 1., "FREE", .5, 14.)

    def test_upper_stop_is_conservative_for_both_drivers_and_huge_requests(self):
        cap = inverse(16.)
        for angle in (cap, pi/3., 2.*pi, 1.e20):
            a, y = self.step(0., 8., "LEVER", angle, "STOP", cap, 16.)
            self.assertLessEqual(a, cap+1.e-15)
            self.step(a, y, "LEVER", .2, "STOP", cap, 16.)
            self.step(a, y, "LEVER", -.2, "FREE", a-.2, y)
        for dy in (8., 9., 1.e20):
            self.step(.25, 8., "SLIDER", dy, "STOP", .25, 16.)
        self.step(.25, 16., "SLIDER", 1., "STOP", .25, 16.)
        self.step(.25, 16., "LEVER", .1, "FREE", .35, 16.)
        self.step(.25, 16., "LEVER", 1., "STOP", cap, 16.)
        self.step(cap, 16., "LEVER", .1, "STOP", cap, 16.)
        self.step(nextafter(cap, 1.), 16., "LEVER", .1, "STOP", cap, 16.)

    def test_analytic_inverse_matches_downward_push_at_intermediate_positions(self):
        a, y = inverse(16.), 16.
        for position in (15.99, 14., 12.4, 9.2, 8., 5., 3.2, 2.01, 2.000001):
            a, y = self.step(a, y, "SLIDER", position-y, "PUSH", inverse(position), position)
            self.assertLessEqual(top(a), y)
        self.step(a, y, "SLIDER", -1., "LIMIT", 0., 2.)

    def test_dense_strokes_follow_the_contact_curve_without_chord_penetration(self):
        # h is concave. A straight interpolation of both contact coordinates
        # would overrun the slider at midstroke. Recompute contact each step.
        self.assertGreater(top(.5), .5*(top(.3)+top(.7)))
        a, y = 0., 8.
        for i in range(1, 81):
            target = i*.01
            predicted = max(8., top(target))
            a, y = self.step(a, y, "LEVER", target-a, "PUSH" if predicted > y else "FREE",
                             target, predicted)
        self.step(a, y, "LEVER", -.1, "FREE", a-.1, y)
        self.step(a, y, "SLIDER", .1, "FREE", a, y+.1)
        self.step(a, y, "SLIDER", -.1, "PUSH", inverse(y-.1), y-.1)

    def test_invalid_inputs_and_initial_overlap_fail_closed(self):
        for bad in (None, "0.0", [1.], float("inf"), float("nan"), 1.e60):
            self.assertFalse(self.call("c3d-r14-safe", bad, 8.))
            self.assertFalse(self.call("c3d-r14-safe", 0., bad))
            result = self.solve(0., 8., "LEVER", bad)
            self.assertEqual(self.get(result, "status"), "BLOCKED")
            self.assertEqual(self.get(result, "block-reason"), "INVALID_INPUT")
        for a, y, driver in ((0., 8., "OTHER"), (-1.e-10, 8., "LEVER"), (pi/3., 16., "SLIDER"),
                             (0., 1.999999, "LEVER"), (0., 16.000001, "SLIDER"),
                             (.55, top(.55)-1.e-10, "LEVER")):
            result = self.solve(a, y, driver, .2)
            self.assertEqual(self.get(result, "status"), "BLOCKED")
            self.assertEqual(self.get(result, "angle"), a)
            self.assertEqual(self.get(result, "y"), y)
            self.assertEqual(self.get(result, "drive"), 0.)
            self.assertEqual(self.get(result, "follow"), 0.)
            self.assertIsNone(self.get(result, "bisection"))
