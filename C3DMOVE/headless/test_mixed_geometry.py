"""Check the R15 four-part motion law against independent analytic inverses."""
from math import asin, atan2, cos, hypot, pi, radians, sin, tan
from random import Random
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym
from support import mixed_core
from test_branch_hotfix import strict_nth


PROFILE = [22., 2., 0., 14., 6., 2., 26., 5., 29.]
HOME = [0., 5., 0., 21.]


def tip_inverse(length, top, pivot, y):
    return max(0., asin((y-pivot)/hypot(length, top))-atan2(top, length))


def lower_face(p, c):
    return p[3]+p[4]*tan(c)-p[5]/cos(c)-p[7]


def lower_inverse(p, b):
    # x sin(c) - (b + thickness - yC) cos(c) = tC
    r = b+p[7]-p[3]
    return max(0., atan2(r, p[4])+asin(p[5]/hypot(p[4], r)))


def bounds(p):
    l1, t1, ya, yc, _, tc, l2, _, d = p
    c = tip_inverse(l2, tc, yc, d)
    b = lower_face(p, c)
    return [0., ya+t1, 0., yc+tc], [tip_inverse(l1, t1, ya, b), b, c, d]


def expected(p, values, index, delta):
    low, high = bounds(p)
    target = values.copy()
    target[index] = max(low[index], min(high[index], values[index]+delta))
    a, b, c, d = target
    if delta > 0.:
        if index == 0:
            b = max(b, p[2]+p[0]*sin(a)+p[1]*cos(a))
        if index <= 1 and b > lower_face(p, c):
            c = lower_inverse(p, b)
        if index <= 2:
            d = max(d, p[3]+p[6]*sin(c)+p[5]*cos(c))
    if delta < 0.:
        if index == 3 and d < p[3]+p[6]*sin(c)+p[5]*cos(c):
            c = tip_inverse(p[6], p[5], p[3], d)
        if index >= 2:
            b = min(b, lower_face(p, c))
        if index >= 1 and b < p[2]+p[0]*sin(a)+p[1]*cos(a):
            a = tip_inverse(p[0], p[1], p[2], b)
    return [a, b, c, d]


class MixedGeometryTests(TestCase):
    def setUp(self):
        vm = mixed_core()
        self.call = vm.call
        forbidden = Mock(side_effect=AssertionError("Unexpected host access"))
        self.enterContext(patch.dict(vm.globals, {
            "nth": strict_nth,
            **{name: forbidden for name in (
                "getvar", "setvar", "command-s", "ssget", "entget", "entmod",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-jm-native", "c3d-jm-permit",
            )},
        }))

    def get(self, row, field):
        return self.call("c3d-get", Sym(field), row)

    def vector(self, actual, target, tol=1.e-10):
        for x, y in zip(actual, target, strict=True):
            self.assertAlmostEqual(x, y, delta=tol)

    def motion(self, values, index, delta, status=None, *, p=PROFILE):
        row = self.call("c3d-r15-solve", p, values, index, delta)
        actual = self.get(row, "values")
        code = self.get(row, "status")
        self.assertIn(code, ("FREE", "PUSH", "STOP", "LIMIT"), row)
        self.assertIsNone(self.get(row, "block-reason"))
        if status is not None:
            self.assertEqual(code, status, row)
        self.vector(actual, expected(p, values, index, delta))
        self.assertTrue(self.call("c3d-r15-safe", p, actual))
        a, b, c, d = actual
        self.assertTrue(0. <= a <= pi/3. and 0. <= c <= pi/3.)
        self.assertLessEqual(p[2]+p[0]*sin(a)+p[1]*cos(a), b+2.e-12)
        self.assertLessEqual(b, lower_face(p, c)+2.e-12)
        self.assertLessEqual(p[3]+p[6]*sin(c)+p[5]*cos(c), d+2.e-12)
        self.assertLessEqual(d, p[8])
        moved = [v-u for u, v in zip(values, actual)]
        self.assertEqual(self.get(row, "distances"), moved)
        for k, step in enumerate(moved):
            self.assertGreaterEqual(delta*step, 0.)
            if (k-index)*delta < 0.:
                self.assertEqual(step, 0., "A follower was pulled")
        drive = abs(moved[index])
        follow = sum(abs(step) for k, step in enumerate(moved) if k != index)
        self.assertEqual(self.get(row, "drive"), drive)
        self.assertAlmostEqual(self.get(row, "follow"), follow, delta=1.e-12)
        self.assertLessEqual(drive, abs(delta)+1.e-12)
        if code in ("FREE", "PUSH"):
            self.assertEqual(code, "PUSH" if follow else "FREE")
        stop = self.get(row, "bisection")
        if code == "STOP":
            self.assertEqual(self.get(stop, "method"), "MIXED_SUPPORT")
            self.assertEqual(self.get(stop, "status"), "CLIPPED" if drive > 1.e-9 else "AT_LIMIT")
            self.assertEqual(self.get(stop, "unit"), "RAD" if index in (0, 2) else "MM")
            self.assertEqual(self.get(stop, "safe"), drive)
            blocked = self.get(stop, "blocked")
            self.assertLessEqual(drive, blocked)
            self.assertLessEqual(blocked, delta+1.e-12)
            self.assertAlmostEqual(blocked-drive, self.get(stop, "width"), delta=1.e-12)
            self.assertLessEqual(self.get(stop, "width"), self.get(stop, "tolerance"))
            self.assertLess(self.get(stop, "tolerance"), 1.e-8)
            self.assertLessEqual(self.get(stop, "iterations"), 60)
            self.assertAlmostEqual(d, p[8], delta=1.e-10)
        else:
            self.assertIsNone(stop)
        return actual

    def test_independent_support_laws_limits_and_profile_scaling(self):
        for p in (PROFILE, [27., 2.5, -3., 12., 7., 1.5, 22., 4., 26.],
                  [44., 4., -80., -52., 12., 4., 52., 10., -22.]):
            with self.subTest(p=p):
                low, high = bounds(p)
                self.vector(self.call("c3d-r15-lower", p), low)
                self.vector(self.call("c3d-r15-upper", p), high)
                for deg in range(0, 61, 3):
                    a = radians(deg)
                    self.assertAlmostEqual(self.call("c3d-r15-ha", p, a),
                                           p[2]+p[0]*sin(a)+p[1]*cos(a))
                    self.assertAlmostEqual(self.call("c3d-r15-hc", p, a),
                                           p[3]+p[6]*sin(a)+p[5]*cos(a))
                    self.assertAlmostEqual(self.call("c3d-r15-bc", p, a), lower_face(p, a))
                self.vector(self.motion(low, 0, 2., "STOP", p=p), high)
                back = self.motion(high, 3, -100., "LIMIT", p=p)
                self.vector(self.motion(back, 1, -100., "LIMIT", p=p), low)

    def test_exact_engagement_and_strictly_one_directional_motion(self):
        first = tip_inverse(22., 2., 0., 5.)
        touch = self.motion(HOME, 0, first, "FREE")
        self.assertEqual(touch[1:], HOME[1:])
        second = self.motion(touch, 0, radians(10.)-first, "PUSH")
        self.assertEqual(second[2:], HOME[2:])
        third = self.motion(second, 0, radians(5.), "PUSH")
        self.assertGreater(third[2], 0.)
        self.assertEqual(third[3], 21.)
        fourth = self.motion(third, 0, radians(5.), "PUSH")
        self.assertGreater(fourth[3], 21.)
        withdrawn = self.motion(fourth, 0, -.2, "FREE")
        self.assertEqual(withdrawn[1:], fourth[1:])
        self.vector(self.motion(withdrawn, 0, .2, "FREE"), fourth)

    def test_every_driver_bisects_the_projected_wall_and_never_pulls(self):
        high = self.call("c3d-r15-upper", PROFILE)
        for i in range(4):
            for delta in (high[i]-HOME[i], 1.e15):
                with self.subTest(i=i, delta=delta):
                    stopped = self.motion(HOME, i, delta, "STOP")
                    self.vector(stopped, HOME[:i]+high[i:])
                    again = self.motion(stopped, i, 1., "STOP")
                    self.vector(again, stopped)
                    self.vector(self.motion(high, i, 1., "STOP"), high)
                    self.motion(high, i, 0., "FREE")

    def test_each_reverse_drive_has_a_distinct_lower_stop(self):
        low, high = bounds(PROFILE)
        for i in range(4):
            for delta in (low[i]-high[i], -1.e15):
                with self.subTest(i=i, delta=delta):
                    clipped = self.motion(high, i, delta, "LIMIT")
                    self.assertEqual(clipped[i], low[i])
                    self.assertEqual(clipped[i+1:], high[i+1:])
                    self.vector(self.motion(clipped, i, -1., "LIMIT"), clipped)
        down = self.motion(high, 3, -13., "LIMIT")
        self.vector(down, [tip_inverse(22., 2., 0., 7.), 7., 0., 16.])
        self.vector(self.motion(down, 1, -5., "LIMIT"), low)

    def test_reverse_driver_gaps_and_recontact_after_partial_withdrawal(self):
        active = self.motion(HOME, 0, radians(20.), "PUSH")
        raised = self.motion(active, 3, 1., "FREE")
        touched = self.motion(raised, 3, -1., "FREE")
        self.assertEqual(touched[:3], active[:3])
        retracted = self.motion(touched, 3, -4., "PUSH")
        self.assertTrue(all(x < y for x, y in zip(retracted, touched)))
        self.motion(retracted, 2, -.05, "PUSH")
        self.motion(retracted, 1, -.5, "PUSH")
        self.motion(retracted, 1, .25, "PUSH")
        self.motion(retracted, 2, .05, "PUSH")

    def test_incremental_and_single_stroke_results_agree_on_a_fixed_driver(self):
        _, high = bounds(PROFILE)
        for i, stride in enumerate((.012, .18, .018, .43)):
            for start, step in ((HOME, stride), (high, -stride)):
                with self.subTest(i=i, step=step):
                    shot = self.motion(start, i, 25*step)
                    values = start
                    for _ in range(25):
                        values = self.motion(values, i, step)
                    self.vector(values, shot)

    def test_mixed_driver_sequence_with_unrelated_profile_dimensions(self):
        p = [27., 2.5, -3., 12., 7., 1.5, 22., 4., 26.]
        values = [0., 1., 0., 19.]
        rng = Random(15)
        for _ in range(48):
            i = rng.randrange(4)
            delta = rng.uniform(-1., 1.)*(.6 if i % 2 == 0 else 9.)
            values = self.motion(values, i, delta, p=p)

    def test_profile_overlap_and_invalid_driver_fail_closed(self):
        def blocked(p, values, i, delta, reason):
            result = self.call("c3d-r15-solve", p, values, i, delta)
            self.assertEqual(self.get(result, "status"), "BLOCKED")
            self.assertEqual(self.get(result, "block-reason"), reason)
            self.assertEqual(self.get(result, "values"), values)
            self.assertEqual(self.get(result, "distances"), [0.]*4)
            self.assertEqual(self.get(result, "drive"), 0.)
            self.assertEqual(self.get(result, "follow"), 0.)
            self.assertIsNone(self.get(result, "bisection"))

        for i, delta in ((4, 1.), (-1, 1.), (1.5, 1.), (None, 1.), (1, None),
                         (0, float("inf")), (3, float("nan")), (2, "1")):
            blocked(PROFILE, HOME, i, delta, "INVALID_INPUT")
        for v in (None, HOME[:3], [0., None, 0., 21.], [-.1, 5., 0., 21.],
                  [.2, 5., 0., 21.], [0., 7.00000001, 0., 21.], [0., 5., .4, 21.],
                  [0., 5., 0., 29.00000001], [0., 5., pi/2., 21.]):
            self.assertFalse(self.call("c3d-r15-safe", PROFILE, v))
            blocked(PROFILE, v, 0, .05, "UNSAFE_START")
        profiles = [None, PROFILE[:-1], [*PROFILE, 0.]]
        for k, invalid in ((0, -1.), (1, 13.), (2, None), (3, 2.), (4, 1.),
                           (5, 0.), (6, 1.), (7, 0.), (8, 16.), (8, 42.), (0, 8.)):
            bad = PROFILE.copy()
            bad[k] = invalid
            profiles.append(bad)
        for p in profiles:
            self.assertIsNone(self.call("c3d-r15-upper", p))
            self.assertFalse(self.call("c3d-r15-safe", p, HOME))
            blocked(p, HOME, 0, .05, "INVALID_PROFILE")
