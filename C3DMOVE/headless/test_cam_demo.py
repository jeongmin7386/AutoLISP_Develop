"""Check C3DCAMTEST without AutoCAD, including the actual R17 solver."""
from math import asin, cos, hypot, radians, sin, sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE, cons
from support import cam_core
from test_branch_hotfix import strict_nth


FLAT = ["FLAT", 4., 10., 0., 0., 13.]
ROLLER = ["ROLLER", 4., 10., 3., 0., 16.]


def height(profile, a):
    x, y = 4*cos(a), 4*sin(a)
    return y + (10. if profile == FLAT else sqrt(13**2-x*x))


def angle(profile, y):
    return asin((y-10.) / 4 if profile == FLAT else (y*y-153.) / (8*y))


def surface_gap(profile, a, y):
    rise = y-4*sin(a)
    return rise-10. if profile == FLAT else hypot(4*cos(a), rise)-13.


class CamDemoTests(TestCase):
    def setUp(self):
        vm = cam_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        forbidden = Mock(side_effect=AssertionError("Virtual cam test accessed AutoCAD"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*c3d-ci-setting*": ["doc", "Off", 0.],
            "*r17-profile*": ["outside profile"], "*c3d-r17-test-case*": "outer case",
            "*c3d-r17-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "getpoint", "entsel", "getreal", "c3d-jm-native", "c3d-g6-motion-transact",
                "c3d-ci-capture", "c3d-ci-probe", "c3d_ci22_cylinder_9", "c3d_ci22_box_9",
                "c3d_ci22_pair_9", "c3d_ci22_preview_9", "c3d_ci22_scan_9",
            )},
        }))

    def command(self):
        before = self.g.copy()
        self.call("c:c3dcamtest")
        self.assertEqual(self.g, before)
        return "".join(self.output).strip()

    def field(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def test_virtual_command_is_local_and_checks_both_fixtures(self):
        self.assertEqual(self.command(), "[C3DCAMTEST] 가상 캠 밀기 검사 32/32 통과")

    def test_empty_solver_receipts_cannot_pass(self):
        with patch.dict(self.g, {"c3d-r17-solve": lambda *_: None}):
            text = self.command()
        self.assertIn("0/32 통과", text)
        self.assertEqual(text.count("검사 실패 / 평면형 "), 16)
        self.assertEqual(text.count("검사 실패 / 롤러형 "), 16)

    def test_solver_error_shows_case_and_restores_outer_profile(self):
        with patch.dict(self.g, {"c3d-r17-solve": Mock(side_effect=ValueError("SOLVER_ERROR"))}):
            text = self.command()
        self.assertIn("검사 중단 / SOLVER_ERROR / 1/32 평면형 접촉 전 회전 / 캠 접촉 계산", text)
        self.assertNotIn("통과", text)

    def test_comparison_error_identifies_roller_stop(self):
        with patch.dict(self.g, {"c3d-cam-demo-stop": Mock(side_effect=[TRUE, TRUE, ValueError("STOP")])}):
            text = self.command()
        self.assertIn("검사 중단 / STOP / 22/32 롤러형 캠 구동 중 벽에서 정지 / 예상 결과 비교", text)

    def test_each_expected_pose_obeys_eccentric_circle_contact(self):
        cases = []
        with patch.dict(self.g, {"c3d-cam-demo-case": lambda *args: cases.append(args) or TRUE}):
            self.command()
        for p in (FLAT, ROLLER):
            strokes = [case[1:] for case in cases if case[0] == p]
            self.assertEqual(len(strokes), 16)
            self.assertEqual({case[4] for case in strokes}, {"FREE", "PUSH", "LIMIT", "STOP", "BLOCKED"})
            for a, y, driver, delta, status, end, pos in strokes:
                with self.subTest(kind=p[0], angle=a, y=y, driver=driver, delta=delta):
                    if status == "BLOCKED":
                        if end == "UNSAFE_START":
                            self.assertLess(surface_gap(p, a, y), 0.)
                        else:
                            self.assertEqual(end, "INVALID_INPUT")
                            self.assertTrue(driver == "UNKNOWN" or delta is None)
                        continue
                    if driver == "CAM":
                        expected_a = min(max(0., a+delta), angle(p, p[-1]))
                        expected_y = max(y, height(p, expected_a))
                    else:
                        expected_y = min(max(height(p, 0.), y+delta), p[-1])
                        expected_a = min(a, angle(p, expected_y))
                    self.assertAlmostEqual(end, expected_a, delta=1.e-10)
                    self.assertAlmostEqual(pos, expected_y, delta=1.e-10)
                    gap = surface_gap(p, end, pos)
                    self.assertGreaterEqual(gap, -1.e-10)
                    if status == "PUSH":
                        self.assertAlmostEqual(gap, 0., delta=1.e-10)
                    if status == "STOP":
                        self.assertEqual(pos, p[-1])
                    with patch.dict(self.g, {"*r17-profile*": p}):
                        self.assertAlmostEqual(self.call("c3d-r17-gap", end, pos), gap, delta=1.e-10)

    def test_vertical_clearance_is_rejected_as_roller_gap(self):
        case = (ROLLER, 0., 14., "CAM", radians(10), "FREE", radians(10), 14.)
        with patch.dict(self.g, {"c3d-r17-gap": lambda a, y: y - height(ROLLER, a)}):
            self.assertFalse(self.call("c3d-cam-demo-case", *case))

    def test_bad_stop_units_or_brackets_cannot_pass_with_correct_endpoint(self):
        for driver, step, wrong_unit in (("CAM", radians(90), "MM"), ("FOLLOWER", 4., "RAD")):
            with patch.dict(self.g, {"*r17-profile*": ROLLER}):
                row = self.call("c3d-r17-solve", 0., 14., driver, step)
            end = angle(ROLLER, 16.) if driver == "CAM" else 0.
            case = (ROLLER, 0., 14., driver, step, "STOP", end, 16.)
            bracket = self.field(row, "bisection")
            for field, value in (("method", "ROTARY_SUPPORT"), ("unit", wrong_unit),
                                 ("width", .01), ("width-mm", .01), ("safe", 0.),
                                 ("safe-y", 14.), ("blocked-y", 15.)):
                bad = [cons(Sym(field), value), *bracket]
                damaged = [cons(Sym("bisection"), bad), *row]
                with self.subTest(driver=driver, field=field), patch.dict(
                        self.g, {"c3d-r17-solve": lambda *_: damaged}):
                    self.assertFalse(self.call("c3d-cam-demo-case", *case))

    def test_reverse_contact_checks_both_travel_units(self):
        start, end = radians(45), radians(30)
        y = height(ROLLER, start)
        delta = height(ROLLER, end)-y
        case = (ROLLER, start, y, "FOLLOWER", delta, "PUSH", end, y+delta)
        self.assertTrue(self.call("c3d-cam-demo-case", *case))
        with patch.dict(self.g, {"*r17-profile*": ROLLER}):
            row = self.call("c3d-r17-solve", *case[1:5])
        for key, value in (("drive", delta), ("follow", abs(delta)), ("follow", None)):
            bad = [cons(Sym(key), value), *row]
            with patch.dict(self.g, {"c3d-r17-solve": lambda *_: bad}):
                self.assertFalse(self.call("c3d-cam-demo-case", *case))
