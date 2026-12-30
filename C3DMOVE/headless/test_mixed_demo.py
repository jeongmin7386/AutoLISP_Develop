"""Exercise example 14 and C3DMIXEDTEST against the assembled R15 core."""
from math import asin, atan2, cos, hypot, radians, sin, tan
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE, cons
from support import mixed_core
from test_branch_hotfix import strict_nth


PROFILE = [22., 2., 0., 14., 6., 2., 26., 5., 29.]
HOME = [0., 5., 0., 21.]


def contact_at_d(d):
    """Solve all three contacts analytically, starting from the last slider."""
    c = asin((d-14.) / hypot(26., 2.)) - atan2(2., 26.)
    b = 9. + 6.*tan(c) - 2./cos(c)
    a = asin(b / hypot(22., 2.)) - atan2(2., 22.)
    return [a, b, c, d]


class MixedDemoTests(TestCase):
    def setUp(self):
        vm = mixed_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        forbidden = Mock(side_effect=AssertionError("Unexpected drawing or modeler access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*c3d-ci-setting*": ["doc", "Off", 0.],
            "*c3d-r15-test-case*": "outer case", "*c3d-r15-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_lever_8", "c3d_ci22_box_8",
            )},
        }))

    def run_command(self):
        before = self.g.copy()
        self.call("c:c3dmixedtest")
        self.assertEqual(self.g, before)
        return "".join(self.output)

    def field(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def test_virtual_command_strict_lists_no_host_and_no_persistent_state(self):
        self.assertEqual(self.run_command().strip(), "[C3DMIXEDTEST] 가상 혼합 밀기 검사 24/24 통과")

    def test_nil_result_fails_each_case_without_crashing(self):
        with patch.dict(self.g, {"c3d-r15-solve": lambda *_: None}):
            text = self.run_command()
        self.assertIn("0/24 통과", text)
        self.assertEqual(text.count("검사 실패 / "), 24)

    def test_solver_error_reports_case_and_stage_then_restores_outer_trace(self):
        with patch.dict(self.g, {"c3d-r15-solve": Mock(side_effect=ValueError("SOLVER_ERROR"))}):
            text = self.run_command()
        self.assertIn("검사 중단 / SOLVER_ERROR / 1/24 접촉 전 A 회전 / 혼합 접촉 계산", text)
        self.assertNotIn("통과", text)

    def test_comparison_error_reports_actual_stop_case(self):
        with patch.dict(self.g, {"c3d-mixed-demo-stop": Mock(side_effect=ValueError("STOP_ERROR"))}):
            text = self.run_command()
        self.assertIn("검사 중단 / STOP_ERROR / 5/24 A 구동 중 상단 벽에서 정지 / 예상 결과 비교", text)

    def test_stop_check_rejects_wrong_driver_unit_and_bad_bracket(self):
        row = self.call("c3d-r15-solve", PROFILE, HOME, 0, radians(30))
        stop = self.field(row, "bisection")
        for bracket in (None, [cons(Sym("unit"), "MM"), *stop],
                        [cons(Sym("width"), .01), *stop], [cons(Sym("safe"), 0.), *stop]):
            damaged = [cons(Sym("bisection"), bracket), *row]
            with patch.dict(self.g, {"c3d-r15-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-mixed-demo-case", PROFILE, HOME, 0, radians(30),
                                           "STOP", contact_at_d(29.)))

    def test_correct_positions_alone_cannot_hide_malformed_reverse_motion(self):
        start = contact_at_d(29.)
        row = self.call("c3d-r15-solve", PROFILE, start, 3, -8.)
        unsigned = list(map(abs, self.field(row, "distances")))
        for key, value in (("drive", -8.), ("follow", None), ("values", None),
                           ("distances", unsigned), ("distances", unsigned[:3])):
            damaged = [cons(Sym(key), value), *row]
            with patch.dict(self.g, {"c3d-r15-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-mixed-demo-case", PROFILE, start, 3, -8.,
                                           "PUSH", contact_at_d(21.)))

    def assertVector(self, got, expected):
        for u, v in zip(got, expected, strict=True):
            self.assertAlmostEqual(u, v, delta=1.e-8)

    def stroke(self, start, idx, step, status, expected):
        row = self.call("c3d-r15-solve", PROFILE, start, idx, step)
        self.assertEqual(self.field(row, "status"), status)
        pose = self.field(row, "values")
        self.assertVector(pose, expected)
        delta = [q - p for p, q in zip(start, pose, strict=True)]
        self.assertVector(self.field(row, "distances"), delta)
        self.assertAlmostEqual(self.field(row, "drive"), abs(delta[idx]))
        self.assertAlmostEqual(self.field(row, "follow"), sum(map(abs, delta)) - abs(delta[idx]))
        a, b, c, d = pose
        self.assertLessEqual(22.*sin(a) + 2.*cos(a), b + 1.e-9)
        self.assertLessEqual((b-9.)*cos(c) + 2., 6.*sin(c) + 1.e-9)
        self.assertLessEqual(14. + 26.*sin(c) + 2.*cos(c), d + 1.e-9)
        self.assertLessEqual(d, 29.)
        return pose

    def test_each_driver_reaches_wall_without_pulling_earlier_parts(self):
        cap = contact_at_d(29.)
        self.assertVector(self.call("c3d-r15-upper", PROFILE), cap)
        for idx, step in enumerate((radians(30), 6., radians(40), 10.)):
            with self.subTest(idx=idx):
                want = HOME[:idx] + cap[idx:]
                hit = self.stroke(HOME, idx, step, "STOP", want)
                self.stroke(hit, idx, step, "STOP", want)
                released = want.copy()
                released[idx] -= .05
                self.stroke(hit, idx, -.05, "FREE", released)

    def test_drive_a_then_reverse_d_and_b_then_drive_a_again(self):
        cap = contact_at_d(29.)
        hit = self.stroke(HOME, 0, radians(30), "STOP", cap)
        half = self.stroke(hit, 3, -8., "PUSH", contact_at_d(21.))
        low = self.stroke(half, 3, -6., "LIMIT", contact_at_d(16.))
        reset = self.stroke(low, 1, -6., "LIMIT", [0., 2., 0., 16.])
        self.stroke(reset, 0, radians(30), "STOP", cap)
