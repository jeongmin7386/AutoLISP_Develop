"""Exercise example 15 and C3DLEVERTEST against the assembled R16 core."""
from math import cos, radians, sin
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE, cons
from support import lever_core
from test_branch_hotfix import strict_nth


PROFILE = [24., 2., 24., 2., 24., 2., 8., 10., 8., 10., 10.]
HOME = [0., 0., 0.]
FIRST = [0.255474681921878, 0., 0.]
SECOND = [0.409306277625419, FIRST[0], 0.]
WALL = [0.518126352149005, 0.458523247820413, 0.345051523693500]


def corners(index, angle):
    return [(8.*index + x*cos(angle) - y*sin(angle), 10.*index + x*sin(angle) + y*cos(angle))
            for x in (-2., 24.) for y in (-2., 2.)]


def projection(points, angle):
    coords = [x*cos(angle) + y*sin(angle) for x, y in points]
    return min(coords), max(coords)


class LeverDemoTests(TestCase):
    def setUp(self):
        vm = lever_core()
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
            "*c3d-r16-test-case*": "outer case", "*c3d-r16-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_lever_8", "c3d_ci22_box_8",
            )},
        }))

    def run_command(self):
        before = self.g.copy()
        self.call("c:c3dlevertest")
        self.assertEqual(self.g, before)
        return "".join(self.output)

    def field(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def test_virtual_command_strict_lists_no_host_and_no_persistent_state(self):
        self.assertEqual(self.run_command().strip(), "[C3DLEVERTEST] 가상 레버 밀기 검사 24/24 통과")

    def test_nil_result_fails_each_case_without_crashing(self):
        with patch.dict(self.g, {"c3d-r16-solve": lambda *_: None}):
            text = self.run_command()
        self.assertIn("0/24 통과", text)
        self.assertEqual(text.count("검사 실패 / "), 24)

    def test_solver_error_reports_case_and_stage_then_restores_outer_trace(self):
        with patch.dict(self.g, {"c3d-r16-solve": Mock(side_effect=ValueError("SOLVER_ERROR"))}):
            text = self.run_command()
        self.assertIn("검사 중단 / SOLVER_ERROR / 1/24 접촉 전 A 회전 / 레버 접촉 계산", text)
        self.assertNotIn("통과", text)

    def test_comparison_error_reports_actual_stop_case(self):
        with patch.dict(self.g, {"c3d-lever-demo-stop": Mock(side_effect=ValueError("STOP_ERROR"))}):
            text = self.run_command()
        self.assertIn("검사 중단 / STOP_ERROR / 6/24 A 구동 중 벽에서 정지 / 예상 결과 비교", text)

    def test_stop_check_rejects_wrong_units_and_bad_brackets(self):
        row = self.call("c3d-r16-solve", PROFILE, HOME, 0, radians(30))
        stop = self.field(row, "bisection")
        for bracket in (None, [cons(Sym("unit"), "MM"), *stop],
                        [cons(Sym("width"), .01), *stop], [cons(Sym("safe"), 0.), *stop]):
            damaged = [cons(Sym("bisection"), bracket), *row]
            with patch.dict(self.g, {"c3d-r16-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-lever-demo-case", PROFILE, HOME, 0, radians(30),
                                           "STOP", WALL, [TRUE]*3))

    def test_reverse_motion_needs_signed_distances_and_the_expected_contacts(self):
        row = self.call("c3d-r16-solve", PROFILE, WALL, 2, -radians(30))
        signed = self.field(row, "distances")
        args = [PROFILE, WALL, 2, -radians(30), "LIMIT", SECOND]
        self.assertFalse(self.call("c3d-lever-demo-case", *args, [TRUE]*3))
        for key, value in (("drive", -WALL[2]), ("follow", None), ("values", None),
                           ("distances", list(map(abs, signed))), ("distances", signed[:2])):
            damaged = [cons(Sym(key), value), *row]
            with patch.dict(self.g, {"c3d-r16-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-lever-demo-case", *args, [TRUE, TRUE, None]))

    def assertVector(self, got, expected):
        for u, v in zip(got, expected, strict=True):
            self.assertAlmostEqual(u, v, delta=1.e-8)

    def assertContacts(self, pose, touch):
        """Check actual rectangle corners along both local axes of each lever."""
        points = [corners(i, a) for i, a in enumerate(pose)]
        self.assertLess(max(y for _, y in points[0]), min(y for _, y in points[2]))
        gaps = []
        for i in (0, 1):
            separations = []
            for a in pose[i:i+2]:
                for axis in (a, a+radians(90)):
                    lo, hi = projection(points[i], axis)
                    other_lo, other_hi = projection(points[i+1], axis)
                    separations.append(max(other_lo-hi, lo-other_hi))
            gaps.append(other_lo-hi)  # last axis is the upper lever's face normal
            self.assertGreaterEqual(max(separations), -1.e-8)
            if touch[i]:
                self.assertAlmostEqual(max(separations), 0., delta=1.e-7)
        gaps.append(30. - max(y for _, y in points[2]))
        self.assertGreaterEqual(min(gaps), -1.e-8)
        self.assertEqual([g < 1.e-7 for g in gaps], list(map(bool, touch)))
        self.assertVector(self.call("c3d-r16-gaps", PROFILE, pose), gaps)

    def test_every_demo_pose_matches_rotated_rectangle_contacts(self):
        cases = []
        with patch.dict(self.g, {"c3d-lever-demo-case": lambda *args: cases.append(args) or TRUE}):
            self.run_command()
        self.assertEqual(len(cases), 24)
        for profile, start, idx, delta, status, want, touch in cases:
            if status == "BLOCKED":
                continue
            with self.subTest(start=start, driver=idx, delta=delta):
                self.assertEqual(profile, PROFILE)
                pose = self.stroke(start, idx, delta, status, want)
                self.assertContacts(pose, touch)

    def stroke(self, start, idx, step, status, expected):
        row = self.call("c3d-r16-solve", PROFILE, start, idx, step)
        self.assertEqual(self.field(row, "status"), status)
        pose = self.field(row, "values")
        self.assertVector(pose, expected)
        delta = [q - p for p, q in zip(start, pose, strict=True)]
        self.assertVector(self.field(row, "distances"), delta)
        self.assertAlmostEqual(self.field(row, "drive"), abs(delta[idx]))
        self.assertAlmostEqual(self.field(row, "follow"), sum(map(abs, delta)) - abs(delta[idx]))
        return pose

    def test_each_driver_reaches_wall_without_pulling_earlier_parts(self):
        self.assertVector(self.call("c3d-r16-upper", PROFILE), WALL)
        for idx in range(3):
            with self.subTest(idx=idx):
                want = HOME[:idx] + WALL[idx:]
                hit = self.stroke(HOME, idx, radians(30), "STOP", want)
                self.stroke(hit, idx, radians(30), "STOP", want)
                released = want.copy()
                released[idx] -= .05
                self.stroke(hit, idx, -.05, "FREE", released)

    def test_sweep_to_wall_and_return_in_three_separate_strokes(self):
        a = self.stroke(HOME, 0, FIRST[0], "FREE", FIRST)
        b = self.stroke(a, 0, SECOND[0]-a[0], "PUSH", SECOND)
        hit = self.stroke(b, 0, radians(10), "STOP", WALL)
        c0 = self.stroke(hit, 2, -radians(30), "LIMIT", SECOND)
        b0 = self.stroke(c0, 1, -radians(30), "LIMIT", FIRST)
        self.stroke(b0, 0, -radians(30), "LIMIT", HOME)
