"""Independent normal, contact and travel checks for the assembled wedge solver."""
from math import hypot, sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import wedge_core


X, Y = [1., 0., 0.], [0., 1., 0.]
LEFT, DOWN = [-1., 0., 0.], [0., -1., 0.]
N = [1. / sqrt(5.), 2. / sqrt(5.), 0.]


def slide(tag, low, high, normal=None, point=None):
    pad = [[v - 1e-8 for v in low], [v + 1e-8 for v in high]]
    return [[low, high], pad, [tag], ["RAMP", normal, point] if normal else None]


def a(x=0.):
    return slide("A/1", [x, 0., 0.], [32. + x, 20., 10.], N, [x, 20., 0.])


def b(lift=0., z=0.):
    return slide("B/2", [22., 10. + lift, z], [30., 20. + lift, z + 10.],
                 [-v for v in N], [22., 14. + lift, z])


def wall(tag, lo, hi):
    return [cons(Sym("box"), [lo, hi]), cons(Sym("path"), [tag])]


class WedgeDemoTests(TestCase):
    def setUp(self):
        vm = wedge_core()
        self.call, self.g = vm.call, vm.globals
        self.ceiling = wall("C", [22., 25., 0.], [30., 30., 10.])
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        forbidden = Mock(side_effect=AssertionError("Unexpected host or modeler access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*ci-hold*": "existing", "*ci-check*": "existing",
            "*c3d-ci-setting*": ["doc", "Off", 0.], "*r10-wedge*": "existing",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_ramp_7",
            )},
        }))

    def get(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def solve(self, travel, first=None, second=None, direction=X, axis=Y, *,
              walls=None, gap=0., maxa=None, maxb=None, live=None):
        return self.call("c3d-r10-solve", first or a(), second or b(), walls, direction, axis,
                         gap, travel, maxa, maxb, live)

    def motion(self, answer, status, drive, follow):
        self.assertEqual(self.get(answer, "status"), status)
        self.assertAlmostEqual(self.get(answer, "drive"), drive, places=8)
        self.assertAlmostEqual(self.get(answer, "follow"), follow, places=8)
        if status != "STOP":
            self.assertIsNone(self.get(answer, "bisection"))

    def test_virtual_command_runs_without_host_and_reports_failure(self):
        before = self.g.copy()
        self.call("c:c3dwedgetest")
        self.assertIn("[C3DWEDGETEST] 가상 경사면 밀기 검사 14/14 통과", "".join(self.output))
        for solver, expected in ((lambda *_: None, "0/14 통과"),
                                 (Mock(side_effect=ValueError("BAD_INPUT")), "검사 중단 / BAD_INPUT")):
            self.output.clear()
            with patch.dict(self.g, {"c3d-r10-solve": solver}):
                self.call("c:c3dwedgetest")
            self.assertIn(expected, "".join(self.output))
            self.assertEqual(before, self.g)

    def test_exact_support_distance_and_no_penetration_allowance(self):
        self.assertEqual(self.call("c3d-r10-normal", a(), b()), N)
        self.assertEqual(self.call("c3d-r10-normal", b(), a()), [-v for v in N])
        distance = self.call("c3d-r10-offset", a(), b())
        self.assertAlmostEqual(distance, 10. / sqrt(5.))
        self.assertIsNone(self.call("c3d-r10-safe", a(), b(), distance))
        self.assertTrue(self.call("c3d-r10-safe", a(16.), b(3.), 0.))
        self.assertIsNone(self.call("c3d-r10-safe", a(16. + 1e-10), b(3.), 0.))
        self.motion(self.solve(2., a(11.), b()), "BLOCKED", 0., 0.)

    def test_approach_lift_withdrawal_and_reverse_drive(self):
        self.motion(self.solve(9.), "FREE", 9., 0.)
        first = self.solve(10.)
        self.motion(first, "CONTACT", 10., 0.)
        self.assertEqual(self.get(first, "follow"), 0.)
        lift = self.solve(16.)
        self.motion(lift, "PUSH", 16., 3.)
        self.assertAlmostEqual(self.get(lift, "entry"), 10.)
        self.assertAlmostEqual(self.get(lift, "ratio"), .5)
        self.motion(self.solve(6., a(16.), b(3.), LEFT), "FREE", 6., 0.)
        self.motion(self.solve(8., a(10.), b(3.)), "PUSH", 8., 1.)
        reverse = self.solve(6., b(), a(), DOWN, LEFT)
        self.motion(reverse, "PUSH", 6., 2.)
        self.assertAlmostEqual(self.get(reverse, "entry"), 5.)
        self.assertAlmostEqual(self.get(reverse, "ratio"), 2.)

    def test_either_limit_caps_motion_in_its_own_units(self):
        self.motion(self.solve(18., maxa=7.), "LIMIT", 7., 0.)
        self.motion(self.solve(18., maxa=15., maxb=1.), "LIMIT", 12., 1.)
        self.motion(self.solve(18., maxb=0.), "LIMIT", 10., 0.)
        self.motion(self.solve(8., b(), a(), DOWN, LEFT, maxb=1.), "LIMIT", 5.5, 1.)
        self.assertLessEqual(self.get(self.solve(18., maxb=.1), "follow"), .1)

    def test_face_length_and_extrusion_limit_following(self):
        stop = self.solve(45.)
        self.assertTrue(self.get(stop, "face-limit"))
        drive = self.get(stop, "drive")
        self.assertTrue(29.999 <= drive < 30.)
        self.motion(stop, "LIMIT", drive, (drive - 10.) / 2.)
        along = self.solve(20., a(10.), b(), [.6, 0., .8])
        drive = self.get(along, "drive")
        self.assertTrue(12.499 <= drive < 12.5)
        self.motion(along, "LIMIT", drive, drive * .3)
        self.motion(self.solve(12., a(), b(z=10.)), "BLOCKED", 0., 0.)
        self.motion(self.solve(4., a(10.), b(z=10.), LEFT), "FREE", 4., 0.)

    def test_plain_box_support_edge_must_be_in_the_face_interior(self):
        edge = slide("B/2", [22., 14., 0.], [30., 20., 10.])
        self.motion(self.solve(14., a(), edge), "PUSH", 14., 2.)
        self.motion(self.solve(6., edge, a(), DOWN, LEFT), "PUSH", 6., 2.)
        corner = slide("B/2", [10., 20., 0.], [18., 30., 10.])
        self.motion(self.solve(12., a(), corner), "BLOCKED", 0., 0.)
        self.assertIsNone(self.call("c3d-r10-normal", edge, corner))

    def test_wall_bisection_tracks_the_actual_direction_and_first_obstacle(self):
        thin = wall("D", [38., 0., 0.], [38.001, 2., 10.])
        for walls, expected, path in (([self.ceiling], 20., [["B/2"], ["C"]]),
                                      ([self.ceiling, thin], 6., [["A/1"], ["D"]])):
            answer = self.solve(40., walls=walls)
            bracket = self.get(answer, "bisection")
            safe = self.get(bracket, "safe")
            self.motion(answer, "STOP", safe, max(0., (safe - 10.) / 2.))
            self.assertTrue(expected - .001 <= safe < expected)
            self.assertEqual(self.get(bracket, "pair"), path)
            self.assertEqual(self.get(bracket, "method"), "SWEPT_AABB")
            self.assertLessEqual(self.get(bracket, "width"), .001)
            lo, _ = self.get(self.get(bracket, "region"), "box")
            if expected == 20.:
                self.assertAlmostEqual(lo[1], 25., places=6)
            else:
                self.assertAlmostEqual(lo[0], 38., places=6)

    def test_clearance_bisects_normal_gap_and_marks_only_the_slope(self):
        answer = self.solve(20., gap=2., walls=[self.ceiling])
        bracket = self.get(answer, "bisection")
        safe, blocked = self.get(bracket, "safe"), self.get(bracket, "blocked")
        self.motion(answer, "STOP", safe, 0.)
        self.assertTrue(safe < 10. - 2. * sqrt(5.) <= blocked)
        self.assertLessEqual(blocked - safe, .001)
        self.assertEqual(self.get(bracket, "pair"), [["A/1"], ["B/2"]])
        self.assertEqual(self.get(bracket, "method"), "SUPPORT_PLANE")
        lo, hi = self.get(self.get(bracket, "region"), "box")
        self.assertAlmostEqual(lo[0] + 2. * lo[1], 40. + blocked)
        self.assertAlmostEqual(hi[0] + 2. * hi[1], 50.)
        self.assertAlmostEqual(hypot(hi[0] - lo[0], hi[1] - lo[1]), 2., delta=.001)
        self.assertEqual((lo[2], hi[2]), (0., 10.))
        # When clearance is already insufficient, the first point of a
        # retreat fails the same margin proof as the caller's preview gate.
        self.motion(self.solve(6., a(9.), b(), LEFT, gap=2.), "STOP", 0., 0.)
        self.motion(self.solve(6., a(safe), b(), LEFT, gap=2.), "FREE", 6., 0.)

    def test_alternate_plane_vertices_and_large_common_world_translation(self):
        first, second = a(), b()
        first[3][2], second[3][2] = [32., 4., 10.], [30., 10., 10.]
        for item in (first, second):
            for point in item[0] + item[1] + [item[3][2]]:
                point[0] += 1e8
                point[1] -= 1e8
        self.motion(self.solve(14., first, second), "PUSH", 14., 2.)
        self.assertAlmostEqual(self.call("c3d-r10-offset", first, second), 10. / sqrt(5.))

    def test_all_extrusion_axes_and_negative_directions(self):
        for order in ((0, 2, 1), (2, 1, 0), (1, 0, 2)):
            def rotate(pt):
                return [-pt[i] for i in order]

            def mirror(s):
                return slide(s[2][0], rotate(s[0][1]), rotate(s[0][0]),
                             rotate(s[3][1]), rotate(s[3][2]))

            answer = self.solve(14., mirror(a()), mirror(b()), rotate(X), rotate(Y))
            self.motion(answer, "PUSH", 14., 2.)

    def test_oblique_guide_and_alternative_inclination(self):
        # The second slider travels along (3,4,0)/5, gaining 11/5 units
        # of x+2y for each unit of travel instead of the example's 2.
        step = self.solve(14., axis=[.6, .8, 0.])
        self.motion(step, "PUSH", 14., 20./11.)
        self.assertAlmostEqual(self.get(step, "ratio"), 5./11.)
        # A 45 degree triangular ramp x+y=32 and follower x+y=35.
        n = [1./sqrt(2.), 1./sqrt(2.), 0.]
        driver = slide("A/1", [0., 0., 0.], [32., 32., 10.], n, [0., 32., 0.])
        rider = slide("B/2", [22., 5., 0.], [30., 15., 10.],
                      [-v for v in n], [22., 13., 0.])
        step = self.solve(5., driver, rider)
        self.motion(step, "PUSH", 5., 2.)
        self.assertAlmostEqual(self.get(step, "entry"), 3.)
        self.assertAlmostEqual(self.get(step, "ratio"), 1.)

    def test_invalid_geometry_and_live_guards(self):
        for bad in ([.6, .8, 0.], N, [0., 1., 0.], [0., 0., 0.]):
            second = b()
            second[3][1] = bad
            self.motion(self.solve(14., a(), second), "BLOCKED", 0., 0.)
        for bad in ({"axis": DOWN}, {"axis": X}, {"gap": -1.}, {"maxb": -1.}):
            self.motion(self.solve(14., **bad), "BLOCKED", 0., 0.)
        with patch.dict(self.g, {"getvar": Mock(side_effect=[0, 155])}):
            self.motion(self.solve(14., live=TRUE), "BLOCKED", 0., 0.)
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            self.motion(self.solve(25., walls=[self.ceiling], live=TRUE), "INPUT_CHANGED", 0., 0.)
