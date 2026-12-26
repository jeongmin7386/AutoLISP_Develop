"""Run the R14 virtual command and reproduce the example 13 strokes in memory."""
from math import asin, atan, cos, hypot, radians, sin
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE, cons
from support import rotary_core
from test_branch_hotfix import strict_nth


def angle_at(y):
    return asin(y / hypot(20., 2.)) - atan(.1)


def corners(a):
    return [(x*cos(a)-y*sin(a), x*sin(a)+y*cos(a))
            for x in (-2., 20.) for y in (-2., 2.)]


class RotaryDemoTests(TestCase):
    def setUp(self):
        vm = rotary_core()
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
            "*c3d-r14-test-case*": "outer case", "*c3d-r14-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_lever_8", "c3d_ci22_box_8",
            )},
        }))

    def field(self, row, key):
        return self.call("c3d-get", Sym(key), row)

    def run_command(self):
        before = self.g.copy()
        self.call("c:c3drotarytest")
        self.assertEqual(self.g, before)
        return "".join(self.output)

    def test_virtual_command_strict_lists_no_host_and_no_persistent_state(self):
        self.assertEqual(self.run_command().strip(), "[C3DROTARYTEST] 가상 회전 밀기 검사 24/24 통과")

    def test_nil_result_fails_each_case_without_crashing(self):
        with patch.dict(self.g, {"c3d-r14-solve": lambda *_: None}):
            text = self.run_command()
        self.assertIn("0/24 통과", text)
        self.assertEqual(text.count("검사 실패 / "), 24)

    def test_solver_error_reports_case_and_stage_then_restores_outer_trace(self):
        with patch.dict(self.g, {"c3d-r14-solve": Mock(side_effect=ValueError("SOLVER_ERROR"))}):
            text = self.run_command()
        self.assertIn("검사 중단 / SOLVER_ERROR / 1/24 접촉 전 회전 / 회전 접촉 계산", text)
        self.assertNotIn("통과", text)

    def test_stop_checks_reject_missing_or_wrong_millimetre_bracket(self):
        angle = angle_at(16.)
        row = self.call("c3d-r14-solve", 0., 8., "LEVER", radians(60))
        stop = self.field(row, "bisection")
        for bracket in (None, [cons(Sym("unit"), "MM"), *stop], [cons(Sym("width-mm"), .002), *stop],
                        [cons(Sym("safe-y"), 15.), *stop]):
            damaged = [cons(Sym("bisection"), bracket), *row]
            with patch.dict(self.g, {"c3d-r14-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-rotary-demo-case", 0., 8., "LEVER",
                                           radians(60), "STOP", angle, 16.))

    def test_command_checks_both_driver_and_follower_even_when_positions_are_right(self):
        row = self.call("c3d-r14-solve", radians(30), 14., "SLIDER", -6.)
        for key, value in (("drive", -6.), ("follow", None), ("follow", 6.)):
            damaged = [cons(Sym(key), value), *row]
            with patch.dict(self.g, {"c3d-r14-solve": lambda *_: damaged}):
                self.assertFalse(self.call("c3d-rotary-demo-case", radians(30), 14., "SLIDER",
                                           -6., "PUSH", angle_at(8.), 8.))

    def stroke(self, pose, driver, delta, status):
        a, y = pose
        row = self.call("c3d-r14-solve", a, y, driver, delta)
        self.assertEqual(self.field(row, "status"), status)
        end, bottom = self.field(row, "angle"), self.field(row, "y")
        da, dy = abs(end - a), abs(bottom - y)
        drive, follow = (da, dy) if driver == "LEVER" else (dy, da)
        self.assertAlmostEqual(self.field(row, "drive"), drive)
        self.assertAlmostEqual(self.field(row, "follow"), follow)
        self.assertLessEqual(drive, abs(delta) + 1.e-10)
        self.assertLessEqual(max(py for _, py in corners(end)), bottom + 1.e-10)
        self.assertLessEqual(bottom + 6., 22.)
        if status == "STOP":
            bracket = self.field(row, "bisection")
            self.assertEqual(self.field(bracket, "unit"), "RAD" if driver == "LEVER" else "MM")
            self.assertLessEqual(self.field(bracket, "width-mm"), .001)
            self.assertTrue(bottom <= 16. <= self.field(bracket, "blocked-y"))
        return end, bottom

    def test_incremental_rotation_withdrawal_and_recontact(self):
        pose = (0., 8.)
        for deg in range(1, 46):
            pose = self.stroke(pose, "LEVER", radians(1), "FREE" if deg <= 17 else "PUSH")
            self.assertAlmostEqual(pose[0], radians(deg))
            x, top = max(corners(radians(deg)), key=lambda pt: pt[1])
            self.assertTrue(6. < x < 24.)
            self.assertAlmostEqual(pose[1], max(8., top))
        separated = self.stroke(pose, "LEVER", -radians(30), "FREE")
        self.assertEqual(separated[1], pose[1])
        touch = self.stroke(separated, "LEVER", radians(30), "FREE")
        self.assertAlmostEqual(touch[0], pose[0])
        self.assertEqual(touch[1], pose[1])
        wall = self.stroke(touch, "LEVER", radians(15), "STOP")
        self.assertAlmostEqual(wall[0], angle_at(16.), delta=.0001)
        self.assertAlmostEqual(wall[1], 16., delta=.001)

    def test_reverse_drive_after_free_travel_to_lower_limit(self):
        pose = self.stroke((radians(30), 12.), "SLIDER", 8., "STOP")
        for bottom in range(15, 2, -1):
            pose = self.stroke(pose, "SLIDER", bottom - pose[1], "FREE" if bottom >= 12 else "PUSH")
            self.assertAlmostEqual(pose[0], min(radians(30), angle_at(bottom)))
            self.assertAlmostEqual(pose[1], bottom)
        self.assertEqual(self.stroke(pose, "SLIDER", -10., "LIMIT"), (0., 2.))

    def test_repeated_wall_requests_do_not_drift_or_overshoot(self):
        for driver, delta in (("LEVER", radians(60)), ("SLIDER", 10.)):
            with self.subTest(driver=driver):
                pose = first = self.stroke((0., 8.), driver, delta, "STOP")
                for _ in range(5):
                    pose = self.stroke(pose, driver, delta, "STOP")
                    self.assertAlmostEqual(pose[0], first[0], delta=1.e-10)
                    self.assertAlmostEqual(pose[1], first[1], delta=1.e-9)
