"""R18 unwrapped motion, contact, branch selection and rolling speed."""
from math import asin, cos, hypot, pi, radians, sin, sqrt, tau
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym
from support import spring_core
from test_branch_hotfix import strict_nth


FLAT = ["FLAT", 5., 10., 0., 0., 19.]
ROLLER = ["ROLLER", 5., 10., 3., 0., 20.]
PROFILES = (FLAT, ROLLER, ["FLAT", 2.5, 7., 0., -21., -9.],
            ["ROLLER", 4.5, 8., 2., 27., 46.])


def height(p, a):
    _, e, radius, roller, pivot, _ = p
    reach = sqrt((radius+roller)**2-(e*cos(a))**2) if roller else radius
    return pivot+e*sin(a)+reach


def expected_spin(p, a):
    _, e, radius, roller, *_ = p
    distance = radius+roller
    return (distance*(asin(e*cos(a)/distance)-asin(e/distance))-radius*a)/roller


class SpringGeometryTests(TestCase):
    def setUp(self):
        vm = spring_core()
        self.call, self.g = vm.call, vm.globals
        forbidden = Mock(side_effect=AssertionError("Unexpected host access"))
        self.enterContext(patch.dict(self.g, {
            "nth": strict_nth,
            **{name: forbidden for name in (
                "getvar", "setvar", "command-s", "entget", "entmod", "ssget",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-jm-native", "c3d-jm-permit",
            )},
        }))

    def get(self, row, name):
        return self.call("c3d-get", Sym(name), row)

    def move(self, p, a, driver, step, goal, status):
        y = height(p, a)
        row = self.call("c3d-r18-solve", a, y, driver, step)
        self.assertEqual(self.get(row, "status"), status, row)
        self.assertIsNone(self.get(row, "bisection"))
        self.assertIsNone(self.get(row, "block-reason"))
        end, pos = self.get(row, "angle"), self.get(row, "y")
        self.assertAlmostEqual(end, goal, delta=3.e-10)
        self.assertAlmostEqual(pos, height(p, goal), delta=1.e-9)
        self.assertTrue(self.call("c3d-r18-safe", end, pos))
        self.assertLess(pos, p[5])
        da, dy = end-a, pos-y
        drive, follow = (da, dy) if driver == "CAM" else (dy, da)
        self.assertEqual(self.get(row, "drive"), abs(drive))
        self.assertEqual(self.get(row, "follow"), abs(follow))
        self.assertGreaterEqual(drive*step, 0.)
        self.assertLessEqual(abs(drive), abs(step)+1.e-9)
        if driver == "FOLLOWER":
            self.assertLessEqual(abs(da), pi+1.e-10)
        else:
            self.assertAlmostEqual(da, step, delta=1.e-10)
        spin = self.get(row, "spin")
        if p[0] == "ROLLER":
            self.assertAlmostEqual(hypot(p[1]*cos(end), pos-p[4]-p[1]*sin(end)), p[2]+p[3],
                                   delta=1.e-9)
            self.assertAlmostEqual(spin, expected_spin(p, end), delta=2.e-9)
        else:
            self.assertIsNone(spin)
        return end, pos

    def test_profile_scope_nonzero_origin_and_turn_normalization(self):
        self.assertEqual(self.call("c3d-r18-profile"), FLAT)
        with patch.dict(self.g, {"*r17-profile*": None}):
            self.assertEqual(self.call("c3d-r18-profile"), FLAT)
        for p in PROFILES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                self.assertEqual(self.call("c3d-r18-profile"), p)
                for turns in (-101, -5, -1, 0, 1, 5, 101):
                    for deg in (0, 15, 90, 140, 270, 359.99):
                        a = turns*tau+radians(deg)
                        phase = self.call("c3d-r18-phase", a)
                        self.assertTrue(0. <= phase < tau)
                        self.assertAlmostEqual(phase, radians(deg), delta=1.e-12)
                        self.assertTrue(self.call("c3d-r18-safe", a, height(p, a)))
        self.assertEqual(self.call("c3d-r18-profile"), FLAT)

    def test_cam_survives_whole_turns_reversals_and_both_dead_centres(self):
        for p in PROFILES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for turns in (-11, -2, -1, 0, 1, 3, 21):
                    a = -.3
                    self.move(p, a, "CAM", turns*tau, a+turns*tau, "TRACK")
                for sign in (1., -1.):
                    a = 0.
                    for i in range(1, 49):
                        goal = sign*i*pi/12.
                        state = "PUSH" if height(p, goal) > height(p, a) else "RETURN"
                        a, _ = self.move(p, a, "CAM", sign*pi/12., goal, state)
                    self.move(p, a, "CAM", -sign*2.*tau, 0., "TRACK")
                self.move(p, .4, "CAM", pi-.8, pi-.4, "TRACK")

    def test_driven_follower_keeps_the_current_half_turn_in_both_directions(self):
        for p in PROFILES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for k in (-7, -1, 0, 2, 17):
                    for left, right in ((-.4, .8), (2.2, 4.5), (-3.7, -1.7), (5., 7.)):
                        for a, goal in ((left+k*tau, right+k*tau), (right+k*tau, left+k*tau)):
                            delta = height(p, goal)-height(p, a)
                            self.move(p, a, "FOLLOWER", delta, goal, "PUSH" if delta > 0 else "RETURN")

    def test_extrema_choose_ccw_departure_and_never_cross_a_limit(self):
        for p in PROFILES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for k in (-53, -2, 0, 3, 40):
                    peak = k*tau+pi/2.
                    trough = k*tau+1.5*pi
                    middle = height(p, 0.)
                    self.move(p, peak, "FOLLOWER", middle-height(p, peak), k*tau+pi, "RETURN")
                    self.move(p, trough, "FOLLOWER", middle-height(p, trough), (k+1)*tau, "PUSH")
                    self.move(p, peak, "FOLLOWER", 1., peak, "LIMIT")
                    self.move(p, trough, "FOLLOWER", -1., trough, "LIMIT")
                    self.move(p, peak, "FOLLOWER", 0., peak, "TRACK")
                    self.move(p, peak, "FOLLOWER", -100., trough, "LIMIT")
                    self.move(p, trough, "FOLLOWER", 100., peak+tau, "LIMIT")
                    self.move(p, k*tau, "FOLLOWER", -100., peak-pi, "LIMIT")
                    self.move(p, k*tau+pi, "FOLLOWER", 100., peak, "LIMIT")
                    self.move(p, k*tau, "FOLLOWER", height(p, peak)-height(p, k*tau),
                              peak, "LIMIT")

    def test_roller_tangential_velocities_match_even_while_cam_returns(self):
        for p in (ROLLER, PROFILES[-1]):
            with patch.dict(self.g, {"*r17-profile*": p}):
                _, e, radius, roller, pivot, _ = p
                self.assertEqual(self.call("c3d-r18-spin", 0.), 0.)
                for a in (-3.*tau+.1, -pi/2., -.3, 0., pi/2., 2., pi, 1.5*pi, 2.*tau+.3):
                    spin = self.call("c3d-r18-spin", a)
                    self.assertAlmostEqual(self.call("c3d-r18-spin", a+tau)-spin,
                                           -tau*radius/roller, delta=1.e-11)
                    # The contact tangent is the CCW perpendicular of the
                    # unit vector from cam centre to roller centre.
                    tx = -(height(p, a)-pivot-e*sin(a))/(radius+roller)
                    ty = -e*cos(a)/(radius+roller)
                    h = 1.e-5
                    vy = (height(p, a+h)-height(p, a-h))/(2*h)
                    omega = (self.call("c3d-r18-spin", a+h)-self.call("c3d-r18-spin", a-h))/(2*h)
                    cam_speed = -e*sin(a)*tx+e*cos(a)*ty+radius
                    roller_speed = vy*ty-roller*omega
                    self.assertAlmostEqual(cam_speed, roller_speed, delta=1.e-8)
        self.assertIsNone(self.call("c3d-r18-spin", pi))

    def blocked(self, a, y, kind, delta, reason):
        row = self.call("c3d-r18-solve", a, y, kind, delta)
        self.assertEqual(self.get(row, "status"), "BLOCKED")
        self.assertEqual(self.get(row, "block-reason"), reason)
        self.assertEqual(self.get(row, "angle"), a)
        self.assertEqual(self.get(row, "y"), y)
        self.assertEqual(self.get(row, "drive"), 0.)
        self.assertEqual(self.get(row, "follow"), 0.)
        self.assertIsNone(self.get(row, "bisection"))

    def test_contact_required_and_unwrapped_angle_budget_enforced(self):
        for p in PROFILES:
            with patch.dict(self.g, {"*r17-profile*": p}):
                for a in (0., .4, 3., -1.e6, 1.e6):
                    y = height(p, a)
                    self.assertTrue(self.call("c3d-r18-safe", a, y))
                    for gap in (-1.e-8, 1.e-8):
                        self.assertFalse(self.call("c3d-r18-safe", a, y+gap))
                        self.blocked(a, y+gap, "CAM", .1, "UNSAFE_START")
                for sign in (-1., 1.):
                    a = sign*1.e6
                    self.blocked(a, height(p, a), "CAM", sign, "UNSAFE_ENDPOINT")
                    self.blocked(a*2., height(p, a*2.), "CAM", -sign, "UNSAFE_START")
                for kind, step in (("CAM", None), ("ROLLER", 1.), ("CAM", float("nan"))):
                    self.blocked(0., height(p, 0.), kind, step, "INVALID_INPUT")

    def test_profile_requires_clearance_above_the_entire_sweep(self):
        bad = ["bad", FLAT[:-1], [*ROLLER, 0.]]
        for p in (FLAT, ROLLER):
            for ceiling in (height(p, 0.)+.1, height(p, pi/2.), height(p, pi/2.)+1.e-7):
                bad.append([*p[:5], ceiling])
        bad += [["FLAT", 5., 10., 1., 0., 19.], ["ROLLER", 5., 10., 0., 0., 20.],
                ["ROLLER", 0., 10., 3., 0., 20.], ["ROLLER", 10., 10., 3., 0., 30.],
                ["FLAT", 5., 10., 0., None, 20.]]
        for p in bad:
            with self.subTest(p=p), patch.dict(self.g, {"*r17-profile*": p}):
                self.assertIsNone(self.call("c3d-r18-profile"))
                self.assertIsNone(self.call("c3d-r18-spin", 0.))
                self.assertFalse(self.call("c3d-r18-safe", 0., 10.))
                self.blocked(0., 10., "CAM", .1, "INVALID_PROFILE")
