"""Check R12 branching and the R11 serial case on the actual assembled solver."""
from math import sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE
from support import branch_core
from test_relay_demo import DOWN, LEFT, X, Y, scene as relay_scene, slide, wall


UPPER = [-1. / sqrt(5.), -2. / sqrt(5.), 0.]
LOWER = [-1. / sqrt(5.), 2. / sqrt(5.), 0.]


def scene(x=0., upper=0., lower=0.):
    """Initial geometry plus the travelled distances of the three sliders."""
    return [slide("A/1", [x, 0., 0.], [x + 12., 10., 10.]),
            slide("B/2", [16., 6. + upper, 0.], [30., 19. + upper, 10.],
                  UPPER, [16., 13. + upper, 0.]),
            slide("C/3", [16., -9. - lower, 0.], [30., 4. - lower, 10.],
                  LOWER, [16., -3. - lower, 0.])]


class BranchDemoTests(TestCase):
    def setUp(self):
        vm = branch_core()
        self.g, self.call = vm.globals, vm.call
        self.wall = wall("D", [16., 22., 0.], [30., 26., 10.])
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

    def solve(self, length, parts=None, *, axes=None, direction=X, walls=None,
              gap=0., limits=None, live=None):
        parts = scene() if parts is None else parts
        axes = [X] + [Y] * (len(parts) - 1) if axes is None else axes
        limits = [[None, None] for _ in parts] if limits is None else limits
        return self.call("c3d-r12-solve", parts, walls, axes, direction, length, gap, limits, live)

    def motion(self, result, status, expected, *, parents=None, fanout=None):
        self.assertEqual(self.get(result, "status"), status)
        self.assertAlmostEqual(self.get(result, "drive"), expected[0], places=8)
        for actual, want in zip(self.get(result, "distances"), expected, strict=True):
            self.assertGreaterEqual(actual, 0.)
            self.assertAlmostEqual(actual, want, places=8)
        if parents is not None:
            self.assertEqual(self.get(result, "parents"), parents)
        if fanout is not None:
            self.assertEqual(self.get(result, "fanout"), fanout)
        if status != "STOP":
            self.assertIsNone(self.get(result, "bisection"))

    def test_virtual_command_and_solver_failure_leave_no_state(self):
        before = self.g.copy()
        self.call("c:c3dbranchtest")
        self.assertIn("[C3DBRANCHTEST] 가상 분기 밀기 검사 16/16 통과", "".join(self.output))
        for solver, expected in ((lambda *_: None, "0/16 통과"),
                                 (Mock(side_effect=ValueError("BAD_INPUT")), "검사 중단 / BAD_INPUT")):
            self.output.clear()
            with patch.dict(self.g, {"c3d-r12-solve": solver}):
                self.call("c:c3dbranchtest")
            self.assertIn(expected, "".join(self.output))
            self.assertEqual(self.g, before)

    def test_simultaneous_upper_and_lower_slopes(self):
        self.motion(self.solve(7.), "FREE", [7., 0., 0.], parents=[None] * 3, fanout=0)
        self.motion(self.solve(10.), "CONTACT", [10., 0., 0.])
        answer = self.solve(14.)
        self.motion(answer, "PUSH", [14., 2., 2.], parents=[None, 0, 0], fanout=2)
        self.assertEqual(self.get(answer, "entries"), [0., 10., 10.])
        self.assertEqual(self.get(answer, "ratios"), [1., .5, .5])
        self.assertEqual(self.get(answer, "directions"), [X, Y, DOWN])
        order = self.get(answer, "order")
        self.assertEqual(order[0], 0)
        self.assertCountEqual(order[1:], [1, 2])

    def test_later_contact_keeps_both_children_of_the_driver(self):
        parts = scene(upper=1.)
        self.motion(self.solve(11., parts), "PUSH", [11., 0., .5], parents=[None, None, 0], fanout=1)
        answer = self.solve(14., parts)
        self.motion(answer, "PUSH", [14., 1., 2.], parents=[None, 0, 0], fanout=2)
        self.assertEqual(self.get(answer, "entries"), [0., 12., 10.])
        self.assertEqual(self.get(answer, "order"), [0, 2, 1])
        swapped = self.solve(14., [parts[0], parts[2], parts[1]], axes=[LEFT, DOWN, DOWN])
        self.motion(swapped, "PUSH", [14., 2., 1.], parents=[None, 0, 0], fanout=2)
        self.assertEqual(self.get(swapped, "directions"), [X, DOWN, Y])

    def test_retreat_and_partial_recontact_do_not_pull_either_slider(self):
        x, upper, lower = 0., 0., 0.
        for target, expected in ((8., 0.), (10., 0.), (14., 2.), (7., 2.), (11., 2.), (15., 2.5)):
            result = self.solve(abs(target - x), scene(x, upper, lower),
                                direction=X if target > x else LEFT)
            distance, up, down = self.get(result, "distances")
            dirs = self.get(result, "directions")
            x += dirs[0][0] * distance
            upper += dirs[1][1] * up
            lower -= dirs[2][1] * down
            self.assertAlmostEqual(x, target)
            self.assertAlmostEqual(upper, expected)
            self.assertAlmostEqual(lower, expected)

    def test_signed_limits_apply_to_all_branches(self):
        for limits, want in (([[7., None], [None, None], [None, None]], [7., 0., 0.]),
                             ([[None, None], [1., None], [None, None]], [12., 1., 1.]),
                             ([[None, None], [None, None], [None, 1.5]], [13., 1.5, 1.5]),
                             ([[None, None], [2., None], [None, 0.]], [10., 0., 0.])):
            with self.subTest(limits=limits):
                self.motion(self.solve(20., walls=[self.wall], limits=limits), "LIMIT", want)
        flipped = self.solve(20., axes=[LEFT, DOWN, DOWN],
                             limits=[[0., None], [0., 1.5], [1., 0.]])
        self.motion(flipped, "LIMIT", [12., 1., 1.], parents=[None, 0, 0], fanout=2)

    def test_finite_slope_ends_the_whole_stroke_without_a_wall(self):
        answer = self.solve(24.)
        travel = self.get(answer, "drive")
        self.assertTrue(17.999 <= travel < 18.)
        self.assertTrue(self.get(answer, "face-limit"))
        self.motion(answer, "LIMIT", [travel, (travel - 10.) / 2., (travel - 10.) / 2.],
                    parents=[None, 0, 0], fanout=2)

    def test_sibling_contact_loses_separation_even_with_both_parent_faces_valid(self):
        # Each unit after engagement moves both targets +3 in X, but their
        # Y motion now closes the two-unit gap instead of widening it.
        u = 1. / sqrt(10.)
        axes = [X, [3. * u, -u, 0.], [3. * u, u, 0.]]
        self.motion(self.solve(10.5, axes=axes), "PUSH", [10.5, .5 / u, .5 / u],
                    parents=[None, 0, 0], fanout=2)
        crossed = self.solve(12., axes=axes)
        self.motion(crossed, "BLOCKED", [0., 0., 0.])
        self.assertEqual(self.get(crossed, "block-reason"), "CROSS_CONTACT_UNPROVEN")

    def test_upper_or_lower_wall_identifies_the_first_stopped_branch(self):
        lower = wall("E", [16., -11.001, 0.], [30., -11., 10.])
        for walls, at, pair in (([self.wall], 16., [["B/2"], ["D"]]),
                                ([self.wall, lower], 14., [["C/3"], ["E"]])):
            with self.subTest(pair=pair):
                answer = self.solve(20., walls=walls)
                safe = self.get(answer, "drive")
                bracket = self.get(answer, "bisection")
                self.assertTrue(at - .001 <= safe < at)
                self.assertEqual(self.get(bracket, "pair"), pair)
                self.assertLessEqual(self.get(bracket, "width"), .001)
                self.assertEqual(self.get(bracket, "method"), "SWEPT_AABB")
                self.motion(answer, "STOP", [safe, (safe - 10.) / 2., (safe - 10.) / 2.],
                            parents=[None, 0, 0], fanout=2)
        # The lower slider is still clear at the upper stop. Do not attach it.
        stopped = self.solve(20., scene(lower=3.5), walls=[self.wall])
        safe = self.get(stopped, "drive")
        self.motion(stopped, "STOP", [safe, (safe - 10.) / 2., 0.], parents=[None, 0, None], fanout=1)

    def test_clearance_freezes_both_followers_before_inclined_contact(self):
        answer = self.solve(14., gap=2., walls=[self.wall])
        safe = self.get(answer, "drive")
        bracket = self.get(answer, "bisection")
        self.assertTrue(10. - 2. * sqrt(5.) - .001 <= safe < 10. - 2. * sqrt(5.))
        self.motion(answer, "STOP", [safe, 0., 0.], parents=[None] * 3, fanout=0)
        self.assertEqual(self.get(bracket, "method"), "SUPPORT_PLANE")
        self.assertIn(self.get(bracket, "pair"), ([["A/1"], ["B/2"]], [["A/1"], ["C/3"]]))

    def test_two_children_each_pass_travel_to_a_distinct_target(self):
        parts = scene() + [slide("D/4", [16., 20., 0.], [30., 24., 10.]),
                           slide("E/5", [16., -14., 0.], [30., -10., 10.])]
        answer = self.solve(14., parts)
        self.motion(answer, "PUSH", [14., 2., 2., 1., 1.], parents=[None, 0, 0, 1, 2], fanout=2)
        self.assertEqual(self.get(answer, "directions"), [X, Y, DOWN, Y, DOWN])
        self.assertEqual(self.get(answer, "entries"), [0., 10., 10., 12., 12.])
        self.assertEqual(self.get(answer, "ratios"), [1., .5, .5, .5, .5])
        limits = [[None, None] for _ in parts]
        limits[4][1] = .5
        self.motion(self.solve(15., parts, limits=limits), "LIMIT", [13., 1.5, 1.5, .5, .5])

    def test_nested_fanout_is_counted_and_a_shared_target_is_ambiguous(self):
        a, b, _ = scene()
        parts = [a, b, slide("D", [16., 20., 0.], [23., 21., 10.]),
                 slide("E", [23., 20., 0.], [30., 21., 10.])]
        self.motion(self.solve(13., parts), "PUSH", [13., 1.5, .5, .5], parents=[None, 0, 1, 1], fanout=2)
        parts.append(slide("F", [16., 22., 0.], [30., 25., 10.]))
        self.motion(self.solve(15., parts), "BLOCKED", [0.] * 5)
        prior = wall("A1", [20., 21.5, 0.], [22., 21.6, 10.])
        stopped = self.solve(15., parts, walls=[prior])
        safe = self.get(stopped, "drive")
        self.assertTrue(12.999 <= safe < 13.)
        self.assertEqual(self.get(self.get(stopped, "bisection"), "pair"), [["D"], ["A1"]])
        self.motion(stopped, "STOP", [safe, (safe-10.) / 2., (safe-12.) / 2., (safe-12.) / 2., 0.],
                    parents=[None, 0, 1, 1, None], fanout=2)

    def test_fifteen_distinct_slopes_can_engage_together(self):
        parts = [slide("A", [0., 0., 0.], [12., 10., 15.])]
        parts.extend(slide(f"{i + 1:X}/B", [16., 6., float(i)], [30., 19., i + 1.],
                           UPPER, [16., 13., float(i)]) for i in range(15))
        result = self.solve(14., parts)
        self.motion(result, "PUSH", [14.] + [2.] * 15, parents=[None] + [0] * 15, fanout=15)
        self.assertCountEqual(self.get(result, "order"), range(16))

    def test_r11_forward_reverse_and_wall_results_remain_compatible(self):
        a, b, c = relay_scene()
        stop = wall("D", [48., 26., 0.], [53., 48., 10.])
        for parts, axes, direction, length, parents in (
                ([a, b, c], [X, Y, X], X, 20., [None, 0, 1]),
                ([c, a, b], [X, X, Y], LEFT, 9., [None, 2, 0]),
                ([a, b, c], [X, Y, X], X, 30., [None, 0, 1])):
            with self.subTest(direction=direction, length=length):
                args = (parts, [stop], axes, direction, length, 0., [[None, None]] * 3, None)
                old = self.call("c3d-r11-solve", *args)
                new = self.call("c3d-r12-solve", *args)
                for key in ("status", "drive", "distances", "directions", "ratios", "entries", "order", "bisection"):
                    self.assertEqual(self.get(old, key), self.get(new, key), key)
                self.assertEqual(self.get(new, "parents"), parents)
                self.assertEqual(self.get(new, "fanout"), 1)

    def test_live_guards_and_malformed_requests_never_advance(self):
        for args in ({"gap": -1.}, {"limits": [[None, None]]}, {"direction": Y}):
            result = self.solve(14., **args)
            self.assertEqual(self.get(result, "status"), "BLOCKED")
            self.assertEqual(self.get(result, "drive"), 0.)
        with patch.dict(self.g, {"getvar": Mock(side_effect=[0, 155])}):
            self.motion(self.solve(14., live=TRUE), "BLOCKED", [0.] * 3)
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            self.motion(self.solve(20., walls=[self.wall], live=TRUE), "INPUT_CHANGED", [0.] * 3)
