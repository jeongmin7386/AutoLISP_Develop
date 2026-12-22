"""Exercise C3DPUSHTEST in the assembled R8 core without AutoCAD or a drawing."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import Runtime
from build_push import CORE, render_push


class PushDemoTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vm = Runtime(render_push()[CORE])

    def setUp(self):
        self.call, self.g = self.vm.call, self.vm.globals
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(self.vm._get(Sym("*dc-error*")))

        forbidden = Mock(side_effect=AssertionError("Unexpected host or motion access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*ci-hold*": "existing", "*ci-check*": "existing",
            "*c3d-ci-setting*": ["doc", "Off", 0.],
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact", "c3d_ci22_box_6",
            )},
        }))

    def demo(self):
        self.output.clear()
        before = self.g.copy()
        self.call("c:c3dpushtest")
        self.assertEqual(self.g, before)
        return "".join(self.output)

    def test_all_eleven_cases_in_assembled_command(self):
        text = self.demo()
        self.assertIn("[C3DPUSHTEST] 가상 슬라이더 밀기 검사 11/11 통과", text)
        self.assertNotIn("실패", text)

    def test_push_in_either_direction_along_y_and_z_and_oblique_travel(self):
        a = self.call("c3d-push-demo-cube", "A/D", [0., 0., 0.])
        for vector in ([0., 1., 0.], [0., -1., 0.], [0., 0., 1.], [0., 0., -1.]):
            with self.subTest(vector=vector):
                b = self.call("c3d-push-demo-cube", "B/E", [20 * v for v in vector])
                report = self.call("c3d-r8-solve", a, b, None, vector, 15., 0., None, None)
                self.assertEqual(self.call("c3d-get", Sym("status"), report), "PUSH")
                self.assertAlmostEqual(self.call("c3d-get", Sym("drive"), report), 15.)
                self.assertAlmostEqual(self.call("c3d-get", Sym("follow"), report), 5.)
        # X displacement reaches 10 after 12.5 units. The faces still overlap
        # by 2.5 units in Y, and the follower receives the remaining travel.
        b = self.call("c3d-push-demo-cube", "B/E", [20., 0., 0.])
        report = self.call("c3d-r8-solve", a, b, None, [.8, .6, 0.], 15., 0., None, None)
        self.assertEqual(self.call("c3d-get", Sym("status"), report), "PUSH")
        self.assertAlmostEqual(self.call("c3d-get", Sym("drive"), report), 15.)
        self.assertAlmostEqual(self.call("c3d-get", Sym("follow"), report), 2.5)

    def test_stop_bracket_identifies_the_first_blocked_pair(self):
        a = self.call("c3d-push-demo-cube", "A/D", [0., 0., 0.])
        b = self.call("c3d-push-demo-cube", "B/E", [20., 0., 0.])
        end = self.call("c3d-push-demo-wall", "C", [[40., 0., 0.], [50., 10., 10.]])
        first = self.call("c3d-push-demo-wall", "F", [[14., 0., 0.], [15., 10., 10.]])
        for walls, gap, stop, pair in ((end, 0., 20., [["B/E"], ["C"]]),
                                       (end, 2., 8., [["A/D"], ["B/E"]]),
                                       (end + first, 0., 4., [["A/D"], ["F"]])):
            with self.subTest(pair=pair):
                report = self.call("c3d-r8-solve", a, b, walls, [1., 0., 0.], 35., gap, None, None)
                bracket = self.call("c3d-get", Sym("bisection"), report)
                self.assertEqual(self.call("c3d-get", Sym("pair"), bracket), pair)
                self.assertEqual(self.call("c3d-get", Sym("safe"), bracket),
                                 self.call("c3d-get", Sym("drive"), report))
                self.assertLess(self.call("c3d-get", Sym("safe"), bracket), stop)
                self.assertGreaterEqual(self.call("c3d-get", Sym("blocked"), bracket), stop - 1e-7)
                self.assertLessEqual(self.call("c3d-get", Sym("width"), bracket), .001)

    def test_stop_requires_safe_distances_and_preserved_face_contact(self):
        for drive, follow in ((20., 10.), (19.998, 9.998), (19.9995, 9.9999), (19.999, -1.)):
            with self.subTest(drive=drive, follow=follow):
                report = [cons(Sym("status"), "STOP"), cons(Sym("drive"), drive),
                          cons(Sym("follow"), follow)]
                with patch.dict(self.g, {"c3d-r8-solve": lambda *_: report}):
                    self.assertIn("검사 실패 / 두 부품이 벽 앞에서 정지", self.demo())

    def test_missing_or_failed_solver_never_reports_success(self):
        with patch.dict(self.g, {"c3d-r8-solve": lambda *_: None}):
            text = self.demo()
            self.assertIn("0/11 통과", text)
            self.assertIn("검사 실패 / 첫 접촉", text)
        with patch.dict(self.g, {"c3d-r8-solve": lambda *_: self.call("c3d-d6c-fail", "TEST_ERROR")}):
            text = self.demo()
            self.assertIn("검사 중단 / TEST_ERROR", text)
            self.assertNotIn("통과", text)

    def test_embedded_start_and_exhausted_time_budget_fail_closed(self):
        a = self.call("c3d-push-demo-cube", "A/D", [0., 0., 0.])
        b = self.call("c3d-push-demo-cube", "B/E", [9., 0., 0.])
        for other, live in [(b, None), (self.call("c3d-push-demo-cube", "B/E", [20., 0., 0.]), TRUE)]:
            with self.subTest(live=live), patch.dict(self.g, {"getvar": Mock(side_effect=[0, 155])}):
                report = self.call("c3d-r8-solve", a, other, None, [1., 0., 0.], 15., 0., None, live)
                self.assertEqual([self.call("c3d-get", Sym(k), report) for k in ("status", "drive", "follow")],
                                 ["BLOCKED", 0., 0.])
