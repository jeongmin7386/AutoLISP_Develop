"""Independent lift, normal clearance and inverse checks for the R17 cam."""
from math import asin, cos, degrees, hypot, pi, radians, sin, sqrt
from random import Random
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym
from support import cam_core
from test_branch_hotfix import strict_nth


FLAT = ["FLAT", 4., 10., 0., 0., 13.]
ROLLER = ["ROLLER", 4., 10., 3., 0., 16.]
EXAMPLES = ((FLAT, 11.), (ROLLER, 14.))


def lift(p, a):
    kind, e, radius, roller, pivot, _ = p
    rise = radius if kind == "FLAT" else sqrt((radius+roller)**2-(e*cos(a))**2)
    return pivot+e*sin(a)+rise


def normal(p, a, y):
    kind, e, radius, roller, pivot, _ = p
    dy = y-pivot-e*sin(a)
    return dy-radius if kind == "FLAT" else hypot(e*cos(a), dy)-radius-roller


def inverse(p, y):
    """Eliminate cos² from the circle equation to solve directly for sin(a)."""
    kind, e, radius, roller, pivot, _ = p
    h = y-pivot
    s = (h-radius)/e if kind == "FLAT" else (h*h+e*e-(radius+roller)**2)/(2*e*h)
    return asin(max(0., min(1., s)))


class CamGeometryTests(TestCase):
    def setUp(self):
        vm = cam_core()
        self.call, self.g = vm.call, vm.globals
        forbidden = Mock(side_effect=AssertionError("Unexpected host access"))
        self.enterContext(patch.dict(self.g, {
            "nth": strict_nth,
            **{name: forbidden for name in (
                "getvar", "setvar", "command-s", "entget", "entmod", "ssget",
                "c3d-ci-probe", "c3d-ci-capture", "c3d-jm-native", "c3d-jm-permit",
            )},
        }))

    def get(self, row, field):
        return self.call("c3d-get", Sym(field), row)

    def step(self, p, prev, driver, delta, code=None):
        a, y = prev
        cam = driver == "CAM"
        floor, stop = lift(p, 0.), p[5]
        cap = inverse(p, stop)
        row = self.call("c3d-r17-solve", a, y, driver, delta)
        status = self.get(row, "status")
        self.assertIn(status, ("FREE", "PUSH", "STOP", "LIMIT"), row)
        self.assertIsNone(self.get(row, "block-reason"))
        if code:
            self.assertEqual(status, code, row)
        u, v = self.get(row, "angle"), self.get(row, "y")
        if cam:
            expected_a = max(0., min(cap, a+delta))
            expected_y = max(y, lift(p, expected_a))
        else:
            expected_y = max(floor, min(stop, y+delta))
            expected_a = min(a, inverse(p, expected_y))
        self.assertAlmostEqual(u, expected_a, delta=2.e-11)
        self.assertAlmostEqual(v, expected_y, delta=2.e-11)
        self.assertTrue(self.call("c3d-r17-safe", u, v))
        self.assertGreaterEqual(normal(p, u, v), -2.e-12)
        self.assertLessEqual(v, stop)
        self.assertTrue(0. <= u <= pi/2.)
        drive, follow = (u-a, v-y) if cam else (v-y, u-a)
        self.assertEqual(self.get(row, "drive"), abs(drive))
        self.assertEqual(self.get(row, "follow"), abs(follow))
        self.assertGreaterEqual(drive*delta, 0.)
        self.assertLessEqual(abs(drive), abs(delta)+1.e-13)
        if follow:
            self.assertGreater(drive*follow, 0.)
            self.assertAlmostEqual(normal(p, u, v), 0., delta=2.e-12)
        if (cam and delta < 0.) or (not cam and delta > 0.):
            self.assertEqual(follow, 0.)
        bracket = self.get(row, "bisection")
        if status != "STOP":
            self.assertIsNone(bracket)
        else:
            self.assertEqual(self.get(bracket, "method"), "CAM_SUPPORT")
            self.assertEqual(self.get(bracket, "unit"), "RAD" if cam else "MM")
            self.assertEqual(self.get(bracket, "status"), "CLIPPED" if drive > 1.e-9 else "AT_LIMIT")
            self.assertEqual(self.get(bracket, "safe"), drive)
            blocked = self.get(bracket, "blocked")
            self.assertTrue(drive <= blocked <= delta+1.e-13)
            width = self.get(bracket, "width")
            self.assertAlmostEqual(width, blocked-drive, delta=1.e-13)
            self.assertLessEqual(width, self.get(bracket, "tolerance"))
            self.assertLessEqual(self.get(bracket, "iterations"), 60)
            self.assertEqual(self.get(bracket, "safe-y"), v)
            self.assertGreaterEqual(self.get(bracket, "blocked-y"), stop)
            self.assertAlmostEqual(self.get(bracket, "width-mm"), self.get(bracket, "blocked-y")-v)
            self.assertLessEqual(self.get(bracket, "width-mm"), 1.e-8)
        return u, v

    def test_reference_angles_and_default_scope(self):
        self.assertEqual(self.call("c3d-r17g-profile"), FLAT)
        with patch.dict(self.g, {"*r17-profile*": None}):
            self.assertEqual(self.call("c3d-r17g-profile"), FLAT)
        for p, start, hit, cap in ((FLAT, 11., 14.4775121859, 48.5903778907),
                                   (ROLLER, 14., 22.5772407619, 53.5800862714)):
            with patch.dict(self.g, {"*r17-profile*": p}):
                self.assertEqual(self.call("c3d-r17g-profile"), p)
                self.assertAlmostEqual(self.call("c3d-r17-lower"), lift(p, 0.), delta=1.e-13)
                self.assertAlmostEqual(degrees(self.call("c3d-r17-upper")), cap)
                self.assertAlmostEqual(degrees(inverse(p, start)), hit)
                self.assertAlmostEqual(self.call("c3d-r17-height", inverse(p, start)), start)
        self.assertEqual(self.call("c3d-r17g-profile"), FLAT)

    def test_normal_gap_uses_centres_for_the_roller_and_plane_for_the_flat_face(self):
        for p, start in EXAMPLES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                last = -1.
                for deg in range(91):
                    a = radians(deg)
                    h = self.call("c3d-r17-height", a)
                    self.assertAlmostEqual(h, lift(p, a), delta=1.e-13)
                    self.assertGreater(h, last)
                    last = h
                    for y in (start, h-1., h, h+1.):
                        self.assertAlmostEqual(self.call("c3d-r17-gap", a, y), normal(p, a, y),
                                               delta=1.e-13)
                if p == ROLLER:
                    self.assertLess(self.call("c3d-r17-gap", 0., start), start-lift(p, 0.))
                    self.assertGreater(self.call("c3d-r17-gap", 0., -20.), 0.)
                    self.assertFalse(self.call("c3d-r17-safe", 0., -20.))

    def test_exact_touch_withdrawal_and_partial_reengagement(self):
        for p, start in EXAMPLES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                first = inverse(p, start)
                touch = self.step(p, (0., start), "CAM", first, "FREE")
                self.assertEqual(touch[1], start)
                high = self.step(p, touch, "CAM", .2, "PUSH")
                back = self.step(p, high, "CAM", -.1, "FREE")
                self.assertEqual(back[1], high[1])
                touch = self.step(p, back, "CAM", .1, "FREE")
                up = self.step(p, touch, "FOLLOWER", .5, "FREE")
                self.assertEqual(up[0], high[0])
                close = self.step(p, up, "FOLLOWER", -.5, "FREE")
                self.step(p, close, "FOLLOWER", -.1, "PUSH")
                for driver in ("CAM", "FOLLOWER"):
                    self.assertEqual(self.step(p, high, driver, 0., "FREE"), high)

    def test_stop_and_lower_bounds_are_repeatable_for_either_driver(self):
        for p, start in EXAMPLES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for driver, step in (("CAM", self.call("c3d-r17-upper")), ("CAM", 1.e15),
                                     ("FOLLOWER", p[5]-start), ("FOLLOWER", 1.e15)):
                    at = self.step(p, (0., start), driver, step, "STOP")
                    for _ in range(3):
                        at = self.step(p, at, driver, 1., "STOP")
                    low = self.step(p, at, driver, -1.e15, "LIMIT")
                    self.assertEqual(self.step(p, low, driver, -.1, "LIMIT"), low)
                down = self.step(p, (inverse(p, p[5]), p[5]), "FOLLOWER",
                                 lift(p, 0.)-p[5], "LIMIT")
                self.assertAlmostEqual(down[1], lift(p, 0.))
                self.assertEqual(down[0], 0.)

    def test_quarter_turn_peak_and_translated_dissimilar_profiles(self):
        for p in (["FLAT", 4., 10., 0., 0., 14.], ["ROLLER", 4., 10., 3., 0., 17.],
                  ["FLAT", 3.25, 9.75, 0., -20.4, -8.5],
                  ["ROLLER", 7.25, 9.5, .75, 32., 47.], ["ROLLER", 9.99, 10., .1, 0., 18.]):
            with self.subTest(p=p), patch.dict(self.g, {"*r17-profile*": p}):
                self.assertAlmostEqual(self.call("c3d-r17-upper"), inverse(p, p[5]), delta=1.e-13)
                floor = lift(p, 0.)
                high = self.step(p, (0., self.call("c3d-r17-lower")), "CAM", 2., "STOP")
                self.step(p, high, "FOLLOWER", (floor-p[5])*.45, "PUSH")
                self.step(p, high, "FOLLOWER", -100., "LIMIT")

    def test_alternating_driver_inputs_match_the_analytic_contact_curve(self):
        rng = Random(17)
        for p, y in EXAMPLES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                state = (0., y)
                for _ in range(40):
                    driver = rng.choice(("CAM", "FOLLOWER"))
                    delta = rng.uniform(-1., 1.)*(.4 if driver == "CAM" else 1.3)
                    goal = self.step(p, state, driver, delta)
                    part = self.step(p, state, driver, delta*.5)
                    state = self.step(p, part, driver, delta*.5)
                    self.assertAlmostEqual(goal[0], state[0], delta=1.e-12)
                    self.assertAlmostEqual(goal[1], state[1], delta=1.e-12)

    def blocked(self, a, y, driver, delta, reason):
        row = self.call("c3d-r17-solve", a, y, driver, delta)
        self.assertEqual(self.get(row, "status"), "BLOCKED")
        self.assertEqual(self.get(row, "block-reason"), reason)
        self.assertEqual(self.get(row, "angle"), a)
        self.assertEqual(self.get(row, "y"), y)
        self.assertEqual(self.get(row, "drive"), 0.)
        self.assertEqual(self.get(row, "follow"), 0.)
        self.assertIsNone(self.get(row, "bisection"))

    def test_bad_inputs_and_initial_interference_fail_closed(self):
        for p, y in EXAMPLES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for driver, step in (("LEVER", .1), ("CAM", None), ("FOLLOWER", float("nan")),
                                     ("CAM", float("inf")), (None, .3)):
                    self.blocked(0., y, driver, step, "INVALID_INPUT")
                for angle, pos in ((-.01, y), (pi, y), (0., p[5]+1.e-8), (0., lift(p, 0.)-.01),
                                   (.5, lift(p, .5)-1.e-8)):
                    self.assertFalse(self.call("c3d-r17-safe", angle, pos))
                    self.blocked(angle, pos, "CAM", .1, "UNSAFE_START")

    def test_invalid_dimensions_never_fall_back_to_the_example(self):
        bad = [FLAT[:-1], [*ROLLER, 0.], "bad"]
        for idx, value in ((0, "UNKNOWN"), (1, 0.), (1, 10.), (2, -10.), (3, 1.),
                           (4, float("nan")), (5, 10.), (5, 15.)):
            p = FLAT.copy()
            p[idx] = value
            bad.append(p)
        bad += [["ROLLER", 4., 10., r, 0., 13.] for r in (0., -1., None)]
        for p in bad:
            with self.subTest(p=p), patch.dict(self.g, {"*r17-profile*": p}):
                self.assertIsNone(self.call("c3d-r17g-profile"))
                self.assertIsNone(self.call("c3d-r17-height", 0.))
                self.assertIsNone(self.call("c3d-r17-gap", 0., 11.))
                self.assertFalse(self.call("c3d-r17-safe", 0., 11.))
                self.blocked(0., 11., "CAM", .2, "INVALID_PROFILE")
