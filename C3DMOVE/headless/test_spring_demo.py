"""Run the R18 virtual spring command without AutoCAD or a modeler."""
from math import cos, hypot, pi, sin, tau
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE, cons
from support import spring_core
from test_branch_hotfix import strict_nth


FLAT = ["FLAT", 5., 10., 0., 0., 19.]
ROLLER = ["ROLLER", 5., 10., 3., 0., 20.]


class SpringDemoTests(TestCase):
    def setUp(self):
        vm = spring_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        forbidden = Mock(side_effect=AssertionError("Virtual spring test accessed AutoCAD"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*c3d-ci-setting*": ["doc", "Off", 0.],
            "*r17-profile*": ["outside profile"], "*c3d-r18-test-case*": "outer case",
            "*c3d-r18-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "getpoint", "entsel", "getreal", "c3d-jm-native", "c3d-g6-motion-transact",
                "c3d-ci-capture", "c3d-ci-probe", "c3d_ci22_cylinder_10", "c3d_ci22_box_10",
                "c3d_ci22_pair_10", "c3d_ci22_preview_10", "c3d_ci22_scan_10",
            )},
        }))

    def command(self):
        before = self.g.copy()
        self.call("c:c3dspringtest")
        self.assertEqual(self.g, before)
        return "".join(self.output).strip()

    def test_command_restores_profile_and_trace(self):
        self.assertEqual(self.command(), "[C3DSPRINGTEST] 가상 스프링 복귀 검사 32/32 통과")

    def test_missing_receipts_fail_both_fixtures(self):
        with patch.dict(self.g, {"c3d-r18-solve": lambda *_: None}):
            text = self.command()
        self.assertIn("0/32 통과", text)
        self.assertEqual(text.count("검사 실패 / 평면형 "), 16)
        self.assertEqual(text.count("검사 실패 / 롤러형 "), 16)

    def test_exception_identifies_case_and_stage(self):
        with patch.dict(self.g, {"c3d-r18-solve": Mock(side_effect=ValueError("SOLVER_ERROR"))}):
            text = self.command()
        self.assertIn("검사 중단 / SOLVER_ERROR / 1/32 평면형 최고점까지 상승 / 스프링 복귀 계산", text)
        self.assertNotIn("통과", text)

    def test_reference_strokes_follow_the_surface_on_the_expected_half_turn(self):
        cases = []
        with patch.dict(self.g, {"c3d-r18-demo-case": lambda *args: cases.append(args) or TRUE}):
            self.command()
        for profile in (FLAT, ROLLER):
            strokes = [case[1:] for case in cases if case[0] == profile]
            self.assertEqual(len(strokes), 16)
            self.assertEqual({case[4] for case in strokes}, {"PUSH", "RETURN", "LIMIT", "TRACK", "BLOCKED"})
            for a, y, driver, step, status, end, pos, phase in strokes:
                with self.subTest(kind=profile[0], driver=driver, angle=a, step=step):
                    if status == "BLOCKED":
                        if end == "UNSAFE_START":
                            self.assertGreater(y, 10. if profile == FLAT else 12.)
                        else:
                            self.assertEqual(end, "INVALID_INPUT")
                            self.assertTrue(driver == "UNKNOWN" or step is None)
                        continue
                    self.assertAlmostEqual(phase, end % tau)
                    for angle, height in ((a, y), (end, pos)):
                        dy = height-5*sin(angle)
                        self.assertGreater(dy, 0.)
                        if profile == FLAT:
                            self.assertAlmostEqual(dy, 10.)
                        else:
                            self.assertAlmostEqual(hypot(5*cos(angle), dy), 13.)
                    if driver == "CAM":
                        self.assertAlmostEqual(end-a, step)
                    else:
                        low = 5. if profile == FLAT else 8.
                        self.assertAlmostEqual(pos, min(low+10., max(low, y+step)))
                        if abs(cos(a)) < 1.e-12:
                            self.assertGreater(end, a)  # counterclockwise departure
                        else:
                            self.assertGreater((end-a)*cos(a)*step, 0.)
                        self.assertLessEqual(abs(end-a), pi)

    def test_same_height_does_not_hide_lost_full_turns(self):
        case = (ROLLER, 0., 12., "CAM", tau, "TRACK", tau, 12., 0.)
        with patch.dict(self.g, {"*r17-profile*": ROLLER}):
            row = self.call("c3d-r18-solve", *case[1:5])
        self.assertAlmostEqual(self.call("c3d-get", Sym("spin"), row), -10*tau/3)
        for key, value in (("angle", 0.), ("drive", 0.), ("follow", tau), ("spin", 0.)):
            bad = [cons(Sym(key), value), *row]
            with self.subTest(field=key), patch.dict(self.g, {"c3d-r18-solve": lambda *_: bad}):
                self.assertFalse(self.call("c3d-r18-demo-case", *case))

    def test_independent_rolling_check_rejects_constant_ratio_away_from_home(self):
        # The changing line of centres contributes to roller travel even
        # when the simple radius ratio happens to be right over a full turn.
        with patch.dict(self.g, {"c3d-r18-spin": lambda a: -10.*a/3.}):
            self.assertFalse(self.call("c3d-r18-demo-contact", None, pi/2, 18., -5*pi/3))

    def test_wrong_branch_with_identical_height_is_rejected(self):
        case = (FLAT, pi/2, 15., "FOLLOWER", -5., "RETURN", pi, 10., pi)
        self.assertTrue(self.call("c3d-r18-demo-case", *case))
        with patch.dict(self.g, {"*r17-profile*": FLAT}):
            row = self.call("c3d-r18-solve", *case[1:5])
        wrong = [cons(Sym("angle"), 0.), *row]
        with patch.dict(self.g, {"c3d-r18-solve": lambda *_: wrong}):
            self.assertFalse(self.call("c3d-r18-demo-case", *case))
