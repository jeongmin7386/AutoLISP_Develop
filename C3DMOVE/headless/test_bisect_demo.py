"""Run the in-editor bisection self-test with no drawing or native functions."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE
from support import orbit_core


class BisectDemoTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.call, self.g = vm.call, vm.globals
        self.output = []

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        forbidden = Mock(side_effect=AssertionError("Unexpected host or motion access"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "vl-string-search": lambda token, s: s.find(token) if token in s else None,
            "substr": lambda s, i, n: s[i - 1:i - 1 + n],
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "*dc-error*": "existing", "*ci-hold*": "existing", "*ci-check*": "existing",
            "*c3d-ci-setting*": ["doc", "Off", 0.],
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "c3d-ci-capture", "c3d-ci-probe", "c3d-ci22-preview-probe", "c3d-jm-native",
                "c3d-jm-permit", "c3d-g6-motion-transact",
            )},
        }))

    def demo(self):
        before = self.g.copy()
        self.call("c:c3dbisecttest")
        self.assertEqual(self.g, before)
        return "".join(self.output)

    def test_all_nine_cases_in_assembled_command(self):
        text = self.demo()
        self.assertIn("가상 슬라이더 검사 9/9 통과", text)
        self.assertIn("0.001 도면 단위", text)
        self.assertNotIn("실패", text)

    def test_wrong_wall_and_contact_at_threshold_are_rejected(self):
        walls = [["C", [27., 0., 0.], [30., 10., 10.]],
                 ["B", [20., 0., 0.], [23., 10., 10.]]]
        bodies = self.call("c3d-bisect-fixture", walls)
        start = self.call("c3d-bisect-poses", 3.)
        target = self.call("c3d-bisect-poses", 34.)
        report = self.call("c3d-r7-bisect", bodies, "A", start, target, 2., None)
        self.assertEqual(self.call("c3d-get", Sym("pair"), report), [["A/D"], ["B"]])
        for key, value in (("pair", [["A/D"], ["C"]]), ("safe", 5.), ("width", .01)):
            with self.subTest(key=key):
                bad = self.call("c3d-put", Sym(key), value, report)
                with patch.dict(self.g, {"c3d-r7-bisect": lambda *_: bad}):
                    self.assertIsNone(self.call("c3d-bisect-case", bodies, 3., 34., 2., "CLIPPED", 5.))

    def test_unsuccessful_search_and_geometry_error_never_report_success(self):
        with patch.dict(self.g, {"c3d-r7-bisect": lambda *_: None}):
            text = self.demo()
            self.assertIn("0/9 통과", text)
            self.assertIn("검사 실패 / 여러 장애물 중 첫 경계", text)
        self.output.clear()
        with patch.dict(self.g, {"c3d-ci22-decode": lambda *_: None}):
            text = self.demo()
            self.assertIn("검사 중단", text)
            self.assertIn("COLLISION_MISSING_SOLID", text)
            self.assertNotIn("통과", text)
