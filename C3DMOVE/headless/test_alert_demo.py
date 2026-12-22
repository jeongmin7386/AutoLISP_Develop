"""Run the R7 inspection command through its actual fixture, policy and packet code."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import orbit_core


class AlertDemoTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.g, self.call = vm.globals, vm.call
        self.output = []
        self.doc = "doc"
        self.name = "C3DEX01_SLIDER"
        self.vars = {"ACADVER": "24.1", "CMDACTIVE": 0, "TILEMODE": 1, "CVPORT": 2,
                     "PERSPECTIVE": 0, "BLOCKEDITOR": 0, "REFEDITNAME": "", "CTAB": "Model"}
        origin = cons(10, [0., 0., 0.])
        rows = {
            "A": [cons(0, "INSERT"), cons(5, "A"), cons(8, "C3D_MOVE"), origin],
            "B": [cons(0, "3DSOLID"), cons(5, "B"), cons(8, "C3D_STOP")],
            "C": [cons(0, "LINE"), cons(8, "C3D_GUIDE")],
            "D": [cons(0, "3DSOLID")],
        }
        self.scene = ["OK", 1, ["B", [20., 0., 0.], [30., 10., 10.]],
                      ["A/D", [0., 0., 0.], [10., 10., 10.]]]
        self.scan = Mock(return_value=self.scene)
        self.probe = Mock(return_value="YES_VOLUME")
        self.inspect = Mock(side_effect=lambda initial, safe, kind, *_: ["INSPECTED", kind])
        self.info = Mock(return_value=["C3D_JOG_17", "ACAD2022", "L27-R7"])

        def catch(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        forbidden = Mock(side_effect=AssertionError("Unexpected motion, edit or Undo"))
        self.enterContext(patch.dict(self.g, {
            "*c3d-jb-loaded-product*": "1.86.2-COLLISION-R7", "*c3d-ci-setting*": ["doc", "Off", 0.],
            "*ci-check*": "existing", "*ci-hold*": "existing", "*c3d-ux-last*": "existing",
            "*ci-model-pair*": [["A/D"], ["B"]],
            "getvar": self.vars.__getitem__, "princ": lambda s="": self.output.append(s),
            "namedobjdict": lambda: "nod", "dictsearch": lambda *_: None,
            "tblobjname": lambda *_: self.doc, "tblsearch": lambda *_: [origin, cons(-2, "D")],
            "ssget": lambda *_: ["A", "B", "C"], "sslength": len, "ssname": lambda s,i: s[i],
            "entget": lambda e: rows[e] + [cons(2, self.name)], "entnext": lambda _: None,
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-princ-to-string": repr, "substr": lambda s,i,n: s[i-1:i-1+n],
            "vl-string-search": lambda token,s: s.index(token) if token in s else None,
            "c3d-jb-symbol-type": lambda _: Sym("exrxsubr"), "c3d_jog_info_17": self.info,
            "c3d_ci22_scan_5": self.scan, "c3d_ci22_preview_5": self.probe,
            "c3d_pv_inspect_17": self.inspect, "c3d_ci22_pair_5": forbidden,
            "c3d-jm-native": forbidden, "c3d-mate-publish": forbidden, "command-s": forbidden,
            "setvar": forbidden, "c3d-g6-motion-transact": forbidden, "c:c3dexample": forbidden,
        }))

    def demo(self):
        self.output.clear()
        self.call("c:c3dalertdemo")
        self.assertEqual(self.g["*c3d-ci-setting*"], ["doc", "Off", 0.])
        self.assertEqual(self.g["*ci-model-pair*"], [["A/D"], ["B"]])
        for key in ("*ci-check*", "*ci-hold*", "*c3d-ux-last*"):
            self.assertEqual(self.g[key], "existing")
        return "".join(self.output)

    def test_actual_evaluation_and_safe_poses_without_undo_or_jog(self):
        text = self.demo()
        self.assertIn("PASS 2/2", text)
        self.assertIn("추정", text)
        self.assertIsNone(self.g["*c3d-session*"])
        self.assertEqual(self.inspect.call_count, 2)
        self.assertEqual(self.scan.call_count, 5)
        self.probe.assert_called_once()
        a, delta, b, identity = self.probe.call_args.args
        self.assertEqual((a, delta[3], b, identity[3]), ("A/D", 11., "B", 0.))
        rotation = [1., 0., 0., 0., 1., 0., 0., 0., 1.]
        expected = [(7., "BOUND_HOLD", 18.1, 20.), (9., "INTERFERENCE", 20., 21.)]
        for request, (x, status, lo, hi) in zip(self.inspect.call_args_list, expected):
            source, safe, kind, left, right, *bounds = request.args
            self.assertEqual(source, [["A", 0., 0., 0., *rotation]])
            self.assertEqual(safe, [["A", x, 0., 0., *rotation]])
            self.assertEqual((kind, left, right), (status, "A/D", "B"))
            self.assertEqual(len(bounds), 6)
            for value, want in zip(bounds, [lo, 0., 0., hi, 10., 10.]):
                self.assertAlmostEqual(value, want, places=5)

    def test_cancel_at_either_view_and_failed_prompt(self):
        for end in (1, 2):
            self.inspect.reset_mock()
            self.inspect.side_effect = [["INSPECTED", "BOUND_HOLD"]] * (end-1) + [["CANCEL", "USER_CANCELLED"]]
            self.assertIn("취소", self.demo())
            self.assertEqual(self.inspect.call_count, end)
        for reply in (None, ValueError("DISPLAY_FAILED"), ["CANCEL", "PV_CLEANUP_PENDING"],
                      ["INSPECTED", "INTERFERENCE"]):
            self.inspect.reset_mock()
            self.inspect.side_effect = [reply]
            self.assertIn("HOLD", self.demo())
            self.inspect.assert_called_once()

    def test_wrong_document_source_or_active_motion(self):
        for key in ("*c3d-session*", "*c3d-jm-token*", "*c3d-jm-pending-close*", "*c3d-br-active*"):
            with patch.dict(self.g, {key: TRUE}):
                self.assertIn("HOLD", self.demo())
        with patch.dict(self.vars, {"CMDACTIVE": 1}):
            self.assertIn("HOLD", self.demo())
        self.name = "C3DEX06_COVER"
        self.assertIn("HOLD", self.demo())
        self.scan.assert_not_called()
        self.name = "C3DEX01_SLIDER"
        self.scene[2][1][0] = 19.
        self.assertIn("HOLD", self.demo())
        self.inspect.assert_not_called()

    def test_missing_dll_or_incompatible_version(self):
        for symbol in ("c3d_ci22_scan_5", "c3d_pv_inspect_17"):
            with patch.dict(self.g, {"c3d-jb-symbol-type": lambda n: None if n == symbol else Sym("exrxsubr")}):
                self.assertIn("HOLD", self.demo())
        self.info.return_value = ["C3D_JOG_11", "ACAD2022", "L27-R4"]
        self.assertIn("HOLD", self.demo())
        self.scan.assert_not_called()
        self.inspect.assert_not_called()

    def test_scene_change_before_or_after_each_prompt_stops_demo(self):
        for index in range(1, 5):
            self.inspect.reset_mock()
            self.scan.side_effect = [self.scene] * index + [["OK", 0, *self.scene[2:]]]
            self.assertIn("HOLD", self.demo())
            self.assertEqual(self.inspect.call_count, index // 2)
        self.scan.side_effect = None
        self.inspect.reset_mock()

        def switch(*args):
            self.doc = "other"
            return ["INSPECTED", args[2]]

        self.inspect.side_effect = switch
        self.assertIn("HOLD", self.demo())
        self.inspect.assert_called_once()

    def test_no_synthetic_receipt_on_missing_region_or_unexpected_solid_result(self):
        with patch.dict(self.g, {"c3d-alert-region": lambda *_: None}):
            self.assertIn("HOLD", self.demo())
        self.inspect.assert_not_called()
        for verdict in ("NO", "YES", "CI22_ERROR"):
            self.inspect.reset_mock()
            self.probe.return_value = verdict
            self.assertIn("HOLD", self.demo())
            self.inspect.assert_called_once()
