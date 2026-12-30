"""Exercise the R13 virtual command and actual assembled contact solver."""
from math import sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE
from support import merge_core
from test_branch_demo import scene as branch_scene
from test_branch_hotfix import strict_nth
from test_relay_demo import DOWN, LEFT, X, Y, slide, wall


def scene(mirror=False):
    """Example 12, optionally reflected across the YZ plane."""
    def body(tag, left, bottom, right, top, normal=None, point=None):
        if mirror:
            left, right = -right, -left
            if normal:
                normal = [-normal[0], *normal[1:]]
                point = [-point[0], *point[1:]]
        return slide(tag, [left, bottom, 0.], [right, top, 10.], normal, point)

    return [body("A/1", 0., 0., 10., 30.),
            body("B/2", 14., 20., 24., 30.),
            body("C/3", 14., 0., 24., 10.),
            body("D/4", 30., 0., 40., 30.),
            body("E/5", 42., 26., 52., 39., [-1./sqrt(5.), -2./sqrt(5.), 0.], [42., 31., 0.])]


class MergeDemoTests(TestCase):
    def setUp(self):
        vm = merge_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        # Keep the command runnable under the strict list access that
        # exposed the R12 nil-node crash in a real AutoCAD session.
        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        forbidden = Mock(side_effect=AssertionError("Unexpected drawing or modeler access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*ci-margin*": 0., "*ci-hold*": "existing",
            "*c3d-ci-setting*": ["doc", "Off", 0.], "*r12-branch*": "existing",
            "*c3d-r13-test-case*": "outer case", "*c3d-r13-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_ramp_7", "c3d_ci22_box_7",
            )},
        }))

    def field(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def solve(self, bodies, axes, length, direction=X, *, walls=None, limits=None, gap=0., live=None):
        if limits is None:
            limits = [[None, None] for _ in bodies]
        return self.call("c3d-r13-solve", bodies, walls, axes, direction, length, gap, limits, live)

    def assertMotion(self, result, status, expected):
        self.assertEqual(self.field(result, "status"), status)
        self.assertAlmostEqual(self.field(result, "drive"), expected[0], places=8)
        for distance, want in zip(self.field(result, "distances"), expected, strict=True):
            self.assertGreaterEqual(distance, 0.)
            self.assertAlmostEqual(distance, want, places=8)

    def test_virtual_command_strict_lists_no_host_and_no_persistent_state(self):
        before = self.g.copy()
        self.call("c:c3dmergetest")
        self.assertIn("[C3DMERGETEST] 가상 합류 밀기 검사 24/24 통과", "".join(self.output))
        self.assertNotIn("실패", "".join(self.output))
        self.assertEqual(self.g, before)

    def test_nil_result_fails_each_case_without_crashing(self):
        with patch.dict(self.g, {"c3d-r13-solve": lambda *_: None}):
            before = self.g.copy()
            self.call("c:c3dmergetest")
            text = "".join(self.output)
            self.assertIn("0/24 통과", text)
            self.assertEqual(text.count("검사 실패 / "), 24)
            self.assertEqual(self.g, before)

    def test_error_reports_current_case_and_stage_then_restores_outer_trace(self):
        with patch.dict(self.g, {"c3d-r13g-plan": Mock(side_effect=ValueError("CONTACT_ERROR"))}):
            before = self.g.copy()
            self.call("c:c3dmergetest")
            self.assertIn("검사 중단 / CONTACT_ERROR / 1/24 접촉 전 이동 / 분기와 합류 접촉 계산",
                          "".join(self.output))
            self.assertEqual(self.g, before)

    def test_equal_inputs_do_not_double_receiver_speed_in_either_direction(self):
        for mirrored, direction in ((False, X), (True, LEFT)):
            with self.subTest(mirrored=mirrored):
                parts = scene(mirrored)
                result = self.solve(parts, [X, X, X, X, Y], 18., direction)
                self.assertMotion(result, "PUSH", [18., 14., 14., 8., 2.])
                self.assertEqual(self.field(result, "directions"), [direction] * 4 + [Y])
                self.assertEqual(self.field(result, "sources"), [None, [0], [0], [1, 2], [3]])
                self.assertEqual(self.field(result, "parents"), [None, 0, 0, 1, 3])
                self.assertEqual(self.field(result, "ratios"), [1., 1., 1., 1., .5])
                for actual, expected in zip(self.field(result, "entries"), [0., 4., 4., 10., 14.], strict=True):
                    self.assertAlmostEqual(actual, expected)

    def test_three_branches_reach_an_earlier_registered_receiver(self):
        a, b, c, d, e = scene()
        middle = slide("F/6", [14., 12., 0.], [24., 18., 10.])
        parts = [a, d, c, e, b, middle]
        axes = [X, X, X, Y, X, X]
        result = self.solve(parts, axes, 18.)
        self.assertMotion(result, "PUSH", [18., 8., 14., 2., 14., 14.])
        self.assertEqual(self.field(result, "sources"), [None, [2, 4, 5], [0], [1], [0], [0]])
        self.assertEqual(self.field(result, "parents"), [None, 2, 0, 1, 0, 0])
        self.assertEqual(self.field(result, "fanin"), 3)
        self.assertEqual(self.field(result, "fanout"), 3)
        self.assertTrue(self.call("c3d-r13-valid-graph", result, parts, axes, X, 18.,
                                  [[None, None] for _ in parts]))

    def test_r12_nested_shared_target_is_now_supported(self):
        parts = branch_scene() + [
            slide("D/4", [16., 20., 0.], [23., 21., 10.]),
            slide("E/5", [23., 20., 0.], [30., 21., 10.]),
            slide("F/6", [16., 22., 0.], [30., 25., 10.])]
        axes = [X] + [Y] * 5
        old = self.call("c3d-r12-solve", parts, None, axes, X, 15., 0., [[None, None]] * 6, None)
        self.assertMotion(old, "BLOCKED", [0.] * 6)
        new = self.solve(parts, axes, 15.)
        self.assertMotion(new, "PUSH", [15., 2.5, 2.5, 1.5, 1.5, .5])
        self.assertEqual(self.field(new, "directions"), [X, Y, DOWN, Y, Y, Y])
        self.assertEqual(self.field(new, "sources"), [None, [0], [0], [1], [1], [3, 4]])
        self.assertEqual(self.field(new, "ratios")[-1], .5)

    def test_wall_before_merge_omits_unreached_edges(self):
        barrier = wall("F", [27., 22., 0.], [27.001, 24., 10.])
        result = self.solve(scene(), [X, X, X, X, Y], 18., walls=[barrier])
        safe = self.field(result, "drive")
        self.assertTrue(6.999 <= safe < 7.)
        self.assertMotion(result, "STOP", [safe, safe-4., safe-4., 0., 0.])
        self.assertEqual(self.field(result, "sources"), [None, [0], [0], None, None])
        self.assertEqual(self.field(result, "fanin"), 1)
        self.assertEqual(self.field(self.field(result, "bisection"), "pair"), [["B/2"], ["F"]])

    def test_equal_time_opposite_directions_or_unequal_rates_conflict_in_any_order(self):
        d = scene()[3]
        first = [3, 10., 1., X, d, None, 1, None]
        for direction, rate in ((LEFT, 1.), (X, .5)):
            second = [3, 10., rate, direction, d, None, 2, None]
            for pair in ([first, second], [second, first]):
                at, node, rest, reason = self.call("c3d-r13g-next", pair, 15.)
                self.assertEqual(at, 10.)
                self.assertIsNone(node)
                self.assertFalse(rest)
                self.assertEqual(reason, "CONFLICTING_CONTACT")

    def test_bad_input_and_live_interruption_cannot_publish_a_merge(self):
        parts, axes = scene(), [X, X, X, X, Y]
        for settings in ({"gap": -1.}, {"limits": [[None, None]]}, {"direction": Y}):
            result = self.solve(parts, axes, 18., **settings)
            self.assertMotion(result, "BLOCKED", [0.] * 5)
            self.assertEqual(self.field(result, "sources"), [None] * 5)
        barrier = wall("F", [42., 42., 0.], [56., 46., 10.])
        with patch.dict(self.g, {"getvar": lambda _: 0, "c3d-jm-permit": lambda: None}):
            result = self.solve(parts, axes, 22., walls=[barrier], live=TRUE)
            self.assertMotion(result, "INPUT_CHANGED", [0.] * 5)
            self.assertEqual(self.field(result, "sources"), [None] * 5)
