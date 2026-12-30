"""Check R16 against rotating all four corners and bisecting physical gaps."""
from functools import lru_cache
from math import cos, degrees, pi, radians, sin
from random import Random
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym
from support import lever_core
from test_branch_hotfix import strict_nth


PROFILE = [24., 2., 24., 2., 24., 2., 8., 10., 8., 10., 10.]
CUSTOM = [28., 1.5, 25., 2., 22., 1.25, 7., 11., 6., 9., 7.]
HOME = [0., 0., 0.]


def corners(p, index, angle):
    length, half = p[2*index:2*index+2]
    return [(x*cos(angle)-y*sin(angle), x*sin(angle)+y*cos(angle))
            for x in (-half, length) for y in (-half, half)]


def gap(p, index, a, b):
    """Project every preceding vertex onto the following arm's normal."""
    dx, dy = p[6+2*index:8+2*index]
    return min((dx-x)*(-sin(b))+(dy-y)*cos(b)-p[2*index+3]
               for x, y in corners(p, index, a))


def gaps(p, v):
    return [gap(p, 0, v[0], v[1]), gap(p, 1, v[1], v[2]),
            p[10]-max(y for x, y in corners(p, 2, v[2]))]


def boundary(start, end, separation):
    # Start is separated and end is blocked. The angle may increase or decrease.
    for _ in range(55):
        m = (start+end)/2
        if separation(m) >= 0:
            start = m
        else:
            end = m
    return start


@lru_cache(maxsize=None)
def caps(p):
    c = boundary(0., pi/3., lambda u: p[10]-max(y for x, y in corners(p, 2, u)))
    b = boundary(0., pi/3., lambda u: gap(p, 1, u, c))
    a = boundary(0., pi/3., lambda u: gap(p, 0, u, b))
    return [a, b, c]


def reference(p, old, idx, delta):
    high = caps(tuple(p))
    v = old.copy()
    v[idx] = max(0., min(high[idx], old[idx]+delta))
    if delta > 0.:
        for i in range(idx, 2):
            if gap(p, i, v[i], v[i+1]) < 0.:
                v[i+1] = boundary(high[i+1], v[i+1], lambda u: gap(p, i, v[i], u))
    if delta < 0.:
        for i in reversed(range(idx)):
            if gap(p, i, v[i], v[i+1]) < 0.:
                v[i] = boundary(0., v[i], lambda u: gap(p, i, u, v[i+1]))
    return v


class LeverGeometryTests(TestCase):
    def setUp(self):
        vm = lever_core()
        self.call = vm.call
        forbidden = Mock(side_effect=AssertionError("Unexpected host access"))
        self.enterContext(patch.dict(vm.globals, {
            "nth": strict_nth,
            **{name: forbidden for name in (
                "getvar", "setvar", "command-s", "ssget", "entget", "entmod",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-jm-native", "c3d-jm-permit",
            )},
        }))

    def get(self, result, key):
        return self.call("c3d-get", Sym(key), result)

    def vector(self, got, want, tol=1.e-11):
        for actual, expected in zip(got, want, strict=True):
            self.assertAlmostEqual(actual, expected, delta=tol)

    def move(self, prev, idx, delta, status=None, p=PROFILE):
        result = self.call("c3d-r16-solve", p, prev, idx, delta)
        code = self.get(result, "status")
        self.assertIn(code, ("FREE", "PUSH", "STOP", "LIMIT"), result)
        self.assertIsNone(self.get(result, "block-reason"))
        if status:
            self.assertEqual(code, status)
        after = self.get(result, "values")
        self.vector(after, reference(p, prev, idx, delta))
        self.assertTrue(self.call("c3d-r16-safe", p, after))
        actual_gaps = gaps(p, after)
        self.vector(self.call("c3d-r16-gaps", p, after), actual_gaps)
        self.assertGreaterEqual(min(actual_gaps), -2.e-12)
        moved = [u-v for u, v in zip(after, prev)]
        self.assertEqual(self.get(result, "distances"), moved)
        for k, step in enumerate(moved):
            self.assertGreaterEqual(step*delta, 0.)
            if (k-idx)*delta < 0.:
                self.assertEqual(step, 0., "Follower was pulled")
            if k != idx and step:
                self.assertAlmostEqual(actual_gaps[k-1 if delta > 0. else k], 0., delta=2.e-12)
        drive = abs(moved[idx])
        follow = sum(abs(step) for k, step in enumerate(moved) if k != idx)
        self.assertEqual(self.get(result, "drive"), drive)
        self.assertAlmostEqual(self.get(result, "follow"), follow, delta=1.e-14)
        self.assertLessEqual(drive, abs(delta)+1.e-14)
        if code in ("FREE", "PUSH"):
            self.assertEqual(code, "PUSH" if follow else "FREE")
        stop = self.get(result, "bisection")
        if code == "STOP":
            self.assertEqual(self.get(stop, "status"), "CLIPPED" if drive > 1.e-9 else "AT_LIMIT")
            self.assertEqual(self.get(stop, "unit"), "RAD")
            self.assertEqual(self.get(stop, "method"), "LEVER_SUPPORT")
            self.assertEqual(self.get(stop, "safe"), drive)
            blocked = self.get(stop, "blocked")
            self.assertTrue(drive <= blocked <= delta+1.e-14)
            self.assertAlmostEqual(blocked-drive, self.get(stop, "width"), delta=1.e-14)
            self.assertLessEqual(self.get(stop, "width"), self.get(stop, "tolerance"))
            self.assertLess(self.get(stop, "tolerance"), 1.e-8)
            self.assertLessEqual(self.get(stop, "iterations"), 60)
            self.assertAlmostEqual(actual_gaps[2], 0., delta=2.e-11)
        else:
            self.assertIsNone(stop)
        return after

    def test_three_caps_and_both_corner_choices_match_actual_geometry(self):
        for p in (PROFILE, CUSTOM, [22., 1., 24., 1.5, 26., 2., 9., 10., 10., 11., 12.]):
            high = self.call("c3d-r16-upper", p)
            self.vector(high, caps(tuple(p)))
            self.vector(self.call("c3d-r16-gaps", p, high), [0.]*3)
            for v in (HOME, [0., *high[1:]], [0., 0., high[2]], [.2]*3, [.6, .3, .1]):
                self.vector(self.call("c3d-r16-gaps", p, v), gaps(p, v))
            self.vector(self.move(HOME, 0, pi, "STOP", p), high)
            self.move(high, 2, -pi, "LIMIT", p)

    def test_support_point_remains_on_each_finite_lower_face(self):
        for p in (PROFILE, CUSTOM):
            high = caps(tuple(p))
            for i in (0, 1):
                last = p[2*i+2]
                dx, dy = p[6+2*i:8+2*i]
                for j in range(21):
                    b = j*high[i+1]/20
                    a = boundary(0., pi/3., lambda u: gap(p, i, u, b))
                    x, y = corners(p, i, a)[-1]
                    u = (x-dx)*cos(b)+(y-dy)*sin(b)
                    self.assertTrue(0. < u < last)
                    last = u
                    v = [a, b, high[2]] if i == 0 else [0., a, b]
                    self.assertTrue(self.call("c3d-r16-safe", p, v))
                    self.assertAlmostEqual(self.call("c3d-r16-gaps", p, v)[i], 0., delta=1.e-12)

    def test_first_contact_split_stroke_and_withdrawal(self):
        first = boundary(0., pi/3., lambda a: gap(PROFILE, 0, a, 0.))
        second = boundary(0., pi/3., lambda a: gap(PROFILE, 0, a, first))
        self.assertAlmostEqual(degrees(first), 14.63762105)
        self.assertAlmostEqual(degrees(second), 23.45152224)
        touch = self.move(HOME, 0, first, "FREE")
        self.assertEqual(touch[1:], [0., 0.])
        joined = self.move(touch, 0, second-first, "PUSH")
        self.vector(joined, [second, first, 0.])
        full = self.move(joined, 0, radians(25.)-second, "PUSH")
        self.assertGreater(full[2], 0.)
        back = self.move(full, 0, -.15, "FREE")
        self.assertEqual(back[1:], full[1:])
        self.vector(self.move(back, 0, .15, "FREE"), full)

    def test_wall_and_lower_stops_for_each_driver(self):
        top = self.call("c3d-r16-upper", PROFILE)
        self.vector(list(map(degrees, top)), [29.68645323, 26.27144691, 19.76999602], 1.e-8)
        for i in range(3):
            for delta in (top[i], 1.e20):
                at = self.move(HOME, i, delta, "STOP")
                self.vector(at, HOME[:i]+top[i:])
                self.vector(self.move(at, i, .1, "STOP"), at)
            self.vector(self.move(top, i, 1., "STOP"), top)
            for delta in (-top[i], -1.e20):
                returned = self.move(top, i, delta, "LIMIT")
                self.assertEqual(returned[i], 0.)
                self.assertEqual(returned[i+1:], top[i+1:])
                self.vector(self.move(returned, i, -.1, "LIMIT"), returned)
            self.vector(self.move(top, i, 0., "FREE"), top)

    def test_reverse_releases_only_when_the_selected_arm_separates(self):
        top = self.move(HOME, 0, 1., "STOP")
        back = self.move(top, 2, -.1, "PUSH")
        self.assertTrue(all(b < a for a, b in zip(top, back)))
        free = self.move(back, 2, .07, "FREE")
        self.assertEqual(free[:2], back[:2])
        self.vector(self.move(free, 2, -.07, "FREE"), back)
        rest = self.move(back, 2, -1., "LIMIT")
        self.assertTrue(rest[0] > rest[1] > rest[2] == 0.)
        only_a = self.move(rest, 1, -1., "LIMIT")
        self.assertTrue(only_a[0] > 0.)
        self.vector(self.move(only_a, 0, -1., "LIMIT"), HOME)

    def test_alternating_requests_and_partitioned_strokes(self):
        rng = Random(16)
        for p in (PROFILE, CUSTOM):
            active = HOME
            for _ in range(24):
                index, delta = rng.randrange(3), rng.uniform(-.45, .45)
                once = self.move(active, index, delta, p=p)
                partial = self.move(active, index, delta/3., p=p)
                active = self.move(partial, index, 2.*delta/3., p=p)
                self.vector(active, once)

    def test_unsafe_profiles_never_acquire_a_transfer_law(self):
        # Exceed either face end, lose the monotonic derivative bound,
        # violate the heel exclusion or put the wall outside the rising arc.
        bad = [None, PROFILE[:-1], [*PROFILE, 0.]]
        for replacements in ({0: 35.}, {2: 34.}, {6: 16., 7: 16.}, {10: 13.},
                             {10: 2.}, {10: 24.}, {0: 0.}, {1: -1.}, {6: None}, {7: float("nan")}):
            bad.append([replacements.get(i, x) for i, x in enumerate(PROFILE)])
        for p in bad:
            with self.subTest(p=p):
                self.assertIsNone(self.call("c3d-r16-upper", p))
                self.assertFalse(self.call("c3d-r16-safe", p, HOME))
                self.blocked(p, HOME, 0, 1., "INVALID_PROFILE")

    def blocked(self, p, v, i, delta, reason):
        result = self.call("c3d-r16-solve", p, v, i, delta)
        self.assertEqual(self.get(result, "status"), "BLOCKED")
        self.assertEqual(self.get(result, "block-reason"), reason)
        self.assertEqual(self.get(result, "values"), v)
        self.assertEqual(self.get(result, "distances"), [0.]*3)
        self.assertEqual(self.get(result, "drive"), 0.)
        self.assertEqual(self.get(result, "follow"), 0.)
        self.assertIsNone(self.get(result, "bisection"))

    def test_invalid_driver_and_unsafe_start_leave_all_angles_untouched(self):
        for idx, delta in ((3, .1), (-1, .1), (1., .1), (None, .1),
                           (1, None), (0, float("inf")), (2, float("nan"))):
            self.blocked(PROFILE, HOME, idx, delta, "INVALID_INPUT")
        for v in (None, [0., 0.], [None, 0., 0.], [-1.e-8, 0., 0.],
                  [.3, 0., 0.], [0., .3, 0.], [0., 0., .35], [0., 0., pi/2.]):
            self.assertFalse(self.call("c3d-r16-safe", PROFILE, v))
            self.blocked(PROFILE, v, 0, .2, "UNSAFE_START")
