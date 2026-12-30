"""Check the R11 serial contact solver independently of the DWG and DLLs."""
from math import sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import relay_core


X, Y = [1., 0., 0.], [0., 1., 0.]
LEFT, DOWN = [-1., 0., 0.], [0., -1., 0.]
FIRST = [1. / sqrt(5.), 2. / sqrt(5.), 0.]
SECOND = [-1. / sqrt(2.), -1. / sqrt(2.), 0.]


def slide(tag, low, high, normal=None, point=None):
    pad = [[v - 1e-8 for v in low], [v + 1e-8 for v in high]]
    return [[low, high], pad, [tag], ["RAMP", normal, point] if normal else None]


def scene(a=0., b=12., c=24.):
    return [slide("A/1", [a, 0., 0.], [32. + a, 20., 10.], FIRST, [a, 20., 0.]),
            slide("B/2", [26., b, 0.], [34., b + 20., 10.]),
            slide("C/3", [c, 24., 0.], [c + 21., 48., 10.], SECOND, [c, 45., 0.])]


def wall(tag, lo, hi):
    return [cons(Sym("box"), [lo, hi]), cons(Sym("path"), [tag])]


class RelayDemoTests(TestCase):
    def setUp(self):
        vm = relay_core()
        self.g, self.call = vm.globals, vm.call
        self.wall = wall("D", [48., 26., 0.], [53., 48., 10.])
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
            "*c3d-ci-setting*": ["doc", "Off", 0.], "*r11-relay*": "existing",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_ramp_7",
            )},
        }))

    def get(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def solve(self, length, parts=None, axes=None, direction=X, *,
              walls=None, gap=0., limits=None, live=None):
        parts = scene() if parts is None else parts
        axes = [X, Y, X] if axes is None else axes
        limits = [[None, None] for _ in parts] if limits is None else limits
        return self.call("c3d-r11-solve", parts, walls, axes, direction, length, gap, limits, live)

    def motion(self, result, status, distances, order=None):
        self.assertEqual(self.get(result, "status"), status)
        self.assertAlmostEqual(self.get(result, "drive"), distances[0], places=8)
        for actual, expected in zip(self.get(result, "distances"), distances, strict=True):
            self.assertGreaterEqual(actual, 0.)
            self.assertAlmostEqual(actual, expected, places=8)
        if order is not None:
            self.assertEqual(self.get(result, "order"), order)
        if status != "STOP":
            self.assertIsNone(self.get(result, "bisection"))

    def test_virtual_command_and_injected_failures_do_not_change_state(self):
        before = self.g.copy()
        self.call("c:c3drelaytest")
        self.assertIn("[C3DRELAYTEST] 가상 연쇄 전달 검사 16/16 통과", "".join(self.output))
        for solver, expected in ((lambda *_: None, "0/16 통과"),
                                 (Mock(side_effect=ValueError("BAD_INPUT")), "검사 중단 / BAD_INPUT")):
            self.output.clear()
            with patch.dict(self.g, {"c3d-r11-solve": solver}):
                self.call("c:c3drelaytest")
            self.assertIn(expected, "".join(self.output))
            self.assertEqual(self.g, before)

    def test_approach_first_and_second_contact(self):
        self.motion(self.solve(8.), "FREE", [8., 0., 0.], [0])
        self.motion(self.solve(10.), "CONTACT", [10., 0., 0.], [0, 1])
        self.motion(self.solve(15.), "PUSH", [15., 2.5, 0.], [0, 1])
        self.motion(self.solve(16.), "PUSH", [16., 3., 0.], [0, 1, 2])
        result = self.solve(20.)
        self.motion(result, "PUSH", [20., 5., 2.], [0, 1, 2])
        self.assertEqual(self.get(result, "entries"), [0., 10., 16.])
        self.assertEqual(self.get(result, "ratios"), [1., .5, .5])

    def test_two_distinct_contact_planes_transfer_x_to_y_to_z(self):
        a, b, _ = scene()
        # Keep the XY driver but put the second wedge in the YZ plane.
        # Its face is y+z=45, so B engages it at B.Y=15.
        z = [0., 0., 1.]
        c = slide("C/3", [24., 24., 0.], [45., 48., 21.],
                  [0., -1./sqrt(2.), -1./sqrt(2.)], [24., 45., 0.])
        ceiling = wall("F", [24., 26., 24.], [45., 48., 29.])
        result = self.solve(20., [a, b, c], [X, Y, z], walls=[ceiling])
        self.motion(result, "PUSH", [20., 5., 2.], [0, 1, 2])
        self.assertEqual(self.get(result, "directions"), [X, Y, z])
        self.assertEqual(self.get(result, "entries"), [0., 10., 16.])
        stopped = self.solve(25., [a, b, c], [X, Y, z], walls=[ceiling])
        self.assertEqual(self.get(stopped, "status"), "STOP")
        self.assertEqual(self.get(self.get(stopped, "bisection"), "pair"), [["C/3"], ["F"]])
        for value, expected in zip(self.get(stopped, "distances"), [22., 6., 3.], strict=True):
            self.assertTrue(expected - .001 <= value < expected)

    def test_reverse_propagation_and_signed_limits_in_scrambled_order(self):
        a, b, c = scene()
        args = ([c, a, b], [X, LEFT, DOWN], LEFT)
        result = self.solve(9., *args)
        self.motion(result, "PUSH", [9., 2., 6.], [0, 2, 1])
        self.assertEqual(self.get(result, "directions"), [LEFT, LEFT, DOWN])
        self.assertEqual(self.get(result, "entries"), [0., 8., 3.])
        self.assertEqual(self.get(result, "ratios"), [1., 2., 1.])
        result = self.solve(9., *args, limits=[[0., 10.], [1., 0.], [10., 0.]])
        self.motion(result, "LIMIT", [8.5, 1., 5.5])

    def test_middle_driver_in_both_directions_and_no_pull_on_retreat(self):
        a, b, c = scene()
        self.motion(self.solve(5., [b, a, c], [Y, X, X], Y), "PUSH", [5., 0., 2.], [0, 2])
        self.motion(self.solve(6., [b, a, c], [Y, X, X], DOWN), "PUSH", [6., 2., 0.], [0, 1])
        result = self.solve(5., scene(20., 17., 26.), direction=LEFT)
        self.motion(result, "FREE", [5., 0., 0.], [0])
        self.assertEqual(self.get(result, "entries"), [0., None, None])
        self.assertEqual(self.get(result, "ratios"), [1., 0., 0.])
        self.motion(self.solve(8., scene(15., 17., 26.)), "PUSH", [8., 1.5, 1.5])

    def test_face_and_joint_bounds_in_driver_coordinates(self):
        face = self.solve(35.)
        distance = self.get(face, "drive")
        self.assertTrue(self.get(face, "face-limit"))
        self.assertTrue(25.999 <= distance < 26.)
        self.motion(face, "LIMIT", [distance, (distance - 10.) / 2., (distance - 16.) / 2.])
        for limits, wanted in (([[7., None], [None, None], [None, None]], [7., 0., 0.]),
                               ([[None, None], [2., None], [None, None]], [14., 2., 0.]),
                               ([[None, None], [None, None], [0., None]], [16., 3., 0.]),
                               ([[None, None], [None, None], [.1, None]], [16.2, 3.1, .1])):
            with self.subTest(limits=limits):
                self.motion(self.solve(35., limits=limits, walls=[self.wall]), "LIMIT", wanted)

    def test_earliest_wall_for_each_mover_and_actual_location(self):
        before = wall("E", [38., 0., 0.], [38.001, 1., 10.])
        middle = wall("F", [28., 34., 0.], [29., 34.001, 10.])
        for walls, at, pair, axis, coordinate in (
                ([self.wall], 22., [["C/3"], ["D"]], 0, 48.),
                ([self.wall, middle], 14., [["B/2"], ["F"]], 1, 34.),
                ([self.wall, middle, before], 6., [["A/1"], ["E"]], 0, 38.)):
            with self.subTest(pair=pair):
                result = self.solve(30., walls=walls)
                safe = self.get(result, "drive")
                bracket = self.get(result, "bisection")
                self.motion(result, "STOP", [safe, max(0., (safe - 10.) / 2.), max(0., (safe - 16.) / 2.)])
                self.assertTrue(at - .001 <= safe < at)
                self.assertEqual(self.get(bracket, "method"), "SWEPT_AABB")
                self.assertEqual(self.get(bracket, "pair"), pair)
                self.assertLessEqual(self.get(bracket, "width"), .001)
                lo, _ = self.get(self.get(bracket, "region"), "box")
                self.assertAlmostEqual(lo[axis], coordinate, places=6)

    def test_clearance_uses_support_normal_without_moving_followers(self):
        answer = self.solve(30., gap=2., walls=[self.wall])
        bracket = self.get(answer, "bisection")
        stop = 10. - 2. * sqrt(5.)
        safe = self.get(bracket, "safe")
        self.motion(answer, "STOP", [safe, 0., 0.], [0])
        self.assertTrue(stop - .001 <= safe < stop)
        self.assertEqual(self.get(bracket, "method"), "SUPPORT_PLANE")
        self.assertEqual(self.get(bracket, "pair"), [["A/1"], ["B/2"]])
        lo, hi = self.get(self.get(bracket, "region"), "box")
        self.assertAlmostEqual(lo[0] + 2 * lo[1], 40. + self.get(bracket, "blocked"))
        self.assertAlmostEqual(hi[0] + 2 * hi[1], 50.)
        self.motion(self.solve(10., gap=5.), "STOP", [0., 0., 0.], [0])

    def test_two_inclines_then_thirteen_parallel_followers(self):
        # C has an uncut right face. The first additional slider is 1 unit away.
        boxes = [slide(f"{i+10:X}/A", [46. + 3*i, 26., 0.], [49. + 3*i, 48., 10.]) for i in range(13)]
        parts = scene() + boxes[::-1]
        result = self.solve(24., parts, [X, Y, X] + [LEFT] * 13)
        self.motion(result, "PUSH", [24., 7., 4.] + [3.] * 13, [0, 1, 2] + list(range(15, 2, -1)))
        self.assertEqual(self.get(result, "entries"), [0., 10., 16.] + [18.] * 13)
        self.assertEqual(self.get(result, "directions"), [X, Y, X] + [X] * 13)
        self.assertTrue(self.call("c3d-r11g-flat-p", parts[2], 0, TRUE))
        self.assertIsNone(self.call("c3d-r11g-flat-p", parts[2], 0, None))

    def test_simultaneous_or_later_branch_from_same_parent_holds(self):
        b1 = slide("B/2", [26., 12., 0.], [34., 32., 5.])
        for shift in (0., 1.):
            b2 = slide("B/3", [26., 12. + shift, 5.], [34., 32. + shift, 10.])
            parts = [scene()[0], b1, b2]
            self.motion(self.solve(15., parts, [X, Y, Y]), "BLOCKED", [0., 0., 0.])
            before = wall("E", [38., 0., 0.], [38.001, 1., 10.])
            answer = self.solve(15., parts, [X, Y, Y], walls=[before])
            safe = self.get(answer, "drive")
            self.assertTrue(5.999 <= safe < 6.)
            self.motion(answer, "STOP", [safe, 0., 0.], [0])

    def test_partial_cut_face_cannot_be_used_as_a_flat_box_face(self):
        first = scene()[0]
        target = slide("B/2", [34., 1., 0.], [38., 10., 10.])
        idle = slide("C/3", [90., 90., 0.], [95., 95., 10.])
        self.motion(self.solve(6., [first, target, idle], [X, X, Y]), "BLOCKED", [0., 0., 0.])

    def test_unsafe_or_malformed_requests_never_advance(self):
        for args in ({"parts": scene(11.)}, {"axes": [X, Y]}, {"direction": Y},
                     {"axes": [X, [0., 2., 0.], X]}, {"gap": -1.},
                     {"limits": [[None, None], [-1., None], [None, None]]},
                     {"limits": [[None, None], [None], [None, None]]}):
            with self.subTest(args=args):
                result = self.solve(20., **args)
                self.assertEqual(self.get(result, "status"), "BLOCKED")
                self.assertEqual(self.get(result, "drive"), 0.)
        self.motion(self.solve(1.1e6), "BLOCKED", [0., 0., 0.])

    def test_live_time_and_input_guards(self):
        with patch.dict(self.g, {"getvar": Mock(side_effect=[0, 155])}):
            self.motion(self.solve(20., live=TRUE), "BLOCKED", [0., 0., 0.])
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            self.motion(self.solve(30., walls=[self.wall], live=TRUE), "INPUT_CHANGED", [0., 0., 0.])
