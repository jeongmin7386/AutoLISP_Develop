"""Exercise C3DPROFILETEST with an independent per-edge contact oracle."""
from math import hypot, radians
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import BUILTINS, Sym, TRUE
from profile_mock import custom, ellipse, track, trilobe
from support import profile_core
from test_branch_hotfix import strict_nth


class ProfileDemoTests(TestCase):
    def setUp(self):
        vm = profile_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []
        self.native = Mock(side_effect=track)

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        def symbol_type(name):
            self.assertEqual(name, Sym("c3d_ci22_track_11"))
            return Sym("exrxsubr")

        self.enterContext(patch.dict(BUILTINS, {"nth": strict_nth}))
        forbidden = Mock(side_effect=AssertionError("Synthetic profile test accessed the drawing"))
        self.enterContext(patch.dict(self.g, {
            "princ": lambda s="": self.output.append(s),
            "substr": lambda text, start, count: text[start-1:start-1+count],
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "c3d-jb-symbol-type": symbol_type, "c3d_ci22_track_11": self.native,
            "*r17-profile*": ["unchanged"], "*dc-error*": "outer error",
            "*c3d-r19-test-case*": "outer case", "*c3d-r19-test-stage*": "outer stage",
            **{name: forbidden for name in (
                "getvar", "setvar", "entget", "entmod", "ssget", "tblobjname", "command-s",
                "getpoint", "entsel", "getreal", "c3d-jm-native", "c3d-g6-motion-transact",
                "c3d-ci-capture", "c3d-ci-probe", "c3d_ci22_prism_11", "c3d_ci22_builder_11",
                "c3d_ci22_pair_11", "c3d_ci22_preview_11", "c3d_ci22_scan_11",
            )},
        }))

    def command(self):
        before = self.g.copy()
        self.call("c:c3dprofiletest")
        self.assertEqual(self.g, before)
        return "".join(self.output).strip()

    def test_virtual_command_uses_full_reference_geometry_and_real_angles(self):
        self.assertEqual(self.command(), "[C3DPROFILETEST] 가상 윤곽 캠 검사 24/24 통과")
        self.assertEqual(self.native.call_count, 24)
        for offset, curve, radius, degrees in (
            (0, ellipse, 0., (0, 30, 45, 90, 180, 360, -60, -90)),
            (8, trilobe, 3., (0, 30, 60, 120, -60, 360, -720, 450)),
            (16, custom, 0., (0, 70, 140, 160, 180, 250, 320, 340)),
        ):
            calls = self.native.call_args_list[offset:offset+8]
            ring = calls[0].args[0]
            self.assertEqual(len(ring), 360)
            for actual, expected in zip(ring, curve(360)):
                for x, y in zip(actual, expected):
                    self.assertAlmostEqual(x, y, places=10)
            for call, degree in zip(calls, degrees):
                self.assertEqual(call.args[0], ring)
                self.assertEqual(call.args[1], radius)
                self.assertAlmostEqual(call.args[2], radians(degree))

    def test_absent_native_module_reports_required_filename(self):
        with patch.dict(self.g, {"c3d-jb-symbol-type": lambda _: None}):
            text = self.command()
        self.assertIn("검사 보류", text)
        self.assertIn("C3D_Collision_11.dll", text)
        self.native.assert_not_called()

    def test_missing_track_rows_never_pass(self):
        self.native.side_effect = lambda *_: None
        text = self.command()
        self.assertIn("0/24 통과", text)
        self.assertEqual(text.count("검사 실패 / "), 24)

    def test_engine_error_identifies_fixture_and_preserves_native_diagnostic(self):
        self.native.side_effect = lambda *_: "CI22_ERROR TRACK_XY"
        text = self.command()
        self.assertIn("검사 중단 / CI22_ERROR TRACK_XY / 1/24 타원 평면형 0도 / 접촉 계산", text)
        self.assertNotIn("통과", text)

    def test_trilobe_spin_includes_whole_turns_and_partial_normal_rotation(self):
        group = self.call("c3d-r19-demo-fixtures")[1]
        ring = self.call("c3d-r19-demo-points", "TRILOBE")
        perimeter = sum(hypot(x-ring[i-1][0], y-ring[i-1][1]) for i, (x, y, _) in enumerate(ring))
        for test in group[5]:
            degrees, _, _, spin = test
            constant = -degrees*perimeter/(360*3)
            if degrees % 60 == 0:
                self.assertAlmostEqual(spin, constant)
            else:
                self.assertGreater(abs(spin-constant), .01)
            if degrees in (-720, 360, 30, 450):
                row = track(ring, 3., radians(degrees))
                row[6] = constant if degrees % 60 else 0.
                self.native.side_effect = lambda *_: [row]
                self.assertFalse(self.call("c3d-r19-demo-case", ring, group, test))

    def test_correct_heights_alone_do_not_mask_bad_tangent_or_stroke_range(self):
        group = self.call("c3d-r19-demo-fixtures")[2]
        ring = self.call("c3d-r19-demo-points", "CUSTOM")
        cases = group[5]
        self.assertEqual([t[1] for t in cases], [10, 12, 14, 14, 14, 12, 10, 10])
        self.assertGreater(cases[1][2], 0)
        self.assertEqual(cases[1][2], -cases[5][2])
        for field in (2, 4, 7):
            row = track(ring, 0., radians(70))
            row[field] += .001
            self.native.side_effect = lambda *_: row
            self.assertFalse(self.call("c3d-r19-demo-case", ring, group, cases[1]))
