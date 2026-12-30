"""Exercise the assembled L27 R7 example commands, with host operations stubbed."""
from math import dist
from operator import and_
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import orbit_core


class MovePrepTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.g = vm.globals
        self.call = vm.call
        self.output = []
        self.doc = "doc"
        self.vars = {"ACADVER": "24.1", "TILEMODE": 1, "PERSPECTIVE": 0, "UNDOCTL": 53,
                     "CMDACTIVE": 0, "CVPORT": 2, "CMDECHO": 1, "INSUNITS": 4, "DBMOD": 0,
                     "BLOCKEDITOR": 0, "REFEDITNAME": "", "CTAB": "Model"}
        origin = cons(10, [0., 0., 0.])
        entities = {
            "A": [cons(0, "INSERT"), cons(5, "A"), cons(8, "C3D_MOVE"), cons(330, "doc"), origin],
            "B": [cons(0, "3DSOLID"), cons(8, "C3D_STOP")],
            "C": [cons(0, "LINE"), cons(8, "C3D_GUIDE")],
            "D": [cons(0, "3DSOLID")],
            "E": [cons(0, "3DSOLID"), cons(8, "C3D_STOP")],
        }
        self.scan = Mock()
        self.fixture()
        self.info = Mock(return_value=["C3D_JOG_17", "ACAD2022", "L27-R7"])
        self.move = Mock()
        self.ask = Mock(return_value=None)
        self.options = Mock()

        def undo(command, option):
            self.assertEqual((command, option), ("_.UNDO", "_END"))
            self.assertTrue(self.g["*c3d-owned-undo*"])
            self.assertEqual(self.vars["CMDECHO"], 0)
            self.vars["UNDOCTL"] &= ~8

        self.undo = Mock(side_effect=undo)

        def catch(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        def initialize():
            self.call("c3d-init")
            self.g["*c3d-sync*"] = [cons(Sym("entries"), None)]

        def publish(db, saved, sync):
            self.g["*c3d-session*"] = [cons(Sym("db"), db)]
            return [TRUE]

        def dispatch(command, fn):
            self.g["*c3d-ux-last*"] = self.call(fn) + [
                cons(Sym("command"), command), cons(Sym("doc"), "doc")]

        self.publish = Mock(side_effect=publish)
        self.enterContext(patch.dict(self.g, {
            "*c3d-jb-loaded-product*": "1.86.2-COLLISION-R7", "*c3d-ux-last*": None,
            "*c3d-ci-setting*": ["doc", "Frame", 0.0], "c:cmove": self.move,
            "initget": self.options, "getkword": self.ask, "command-s": self.undo,
            "setvar": self.vars.__setitem__, "c3d-sync-reactor-live-p": lambda: TRUE,
            "getvar": self.vars.get, "logand": and_, "princ": lambda s="": self.output.append(s),
            "namedobjdict": lambda: "nod", "dictsearch": lambda *_: None,
            "tblobjname": lambda *_: self.doc, "tblsearch": lambda *_: [origin, cons(-2, "D")],
            "ssget": lambda *_: self.selection, "sslength": len, "ssname": lambda s,i: s[i],
            "entget": lambda e: entities[e] + [cons(2, self.block)], "entnext": lambda _: None,
            "handent": lambda h: h, "trans": lambda p,*_: p, "distance": dist,
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str, "exit": abort,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-princ-to-string": repr, "substr": lambda s,i,n: s[i-1:i-1+n],
            "vl-string-search": lambda token,s: s.index(token) if token in s else None,
            "c3d-jb-symbol-type": lambda _: Sym("exrxsubr"), "c3d_jog_info_17": self.info,
            "c3d_ci22_scan_5": self.scan, "c3d-g6be-edit-ready": lambda: TRUE,
            "c3d-block-reason": lambda _: None, "c3d-motion-block-reason": lambda _: None,
            "c3d-b1-mate-ready": initialize, "c3d-mate-publish": self.publish,
            "c3d-ux-dispatch": dispatch,
        }))

    def fixture(self, cover=False):
        self.block = "C3DEX06_COVER" if cover else "C3DEX01_SLIDER"
        self.selection = ["A", "B"] if cover else ["A", "B", "C"]
        obstacle = (["B", [14., -2., 15.], [30., 12., 18.]] if cover
                    else ["B", [20., 0., 0.], [30., 10., 10.]])
        cube = ["A/D", [0., 0., 0.], [10., 10., 10.]]
        self.scene = ["OK", 0 if cover else 1, obstacle, cube]
        self.scan.return_value = self.scene

    def prepare(self):
        self.output.clear()
        self.call("c:c3dmoveprep")
        self.move.assert_not_called()
        return "".join(self.output)

    def test_single_slider_and_no_second_publish(self):
        text = self.prepare()
        self.assertIn("READY / WORLD SLIDER", text)
        self.assertIn("Realistic", text)
        self.assertNotIn("덮개", text)
        self.ask.assert_not_called()
        self.undo.assert_not_called()
        self.info.assert_called_once_with()
        self.assertEqual(self.scan.call_count, 2)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 2.0])
        self.assertIn("기존 세션", self.prepare())
        self.publish.assert_called_once()

    def test_cover_without_guide_and_reversed_scan_order(self):
        self.fixture(cover=True)
        self.scene[2:] = reversed(self.scene[2:])
        text = self.prepare()
        for prompt in ("READY / WORLD SLIDER", "CMOVE 전에 VS", "실제(R)", "Realistic",
                       "덮개", "Shift", "가운데 버튼", "모두 놓으세요"):
            self.assertIn(prompt, text)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 2.0])
        self.assertEqual(self.scan.call_count, 2)
        self.assertIn("기존 세션", self.prepare())
        self.publish.assert_called_once()

    def test_bad_host_input_undo_or_protocol(self):
        for key, value in (("ACADVER", "26.0"), ("UNDOCTL", 8), ("UNDOCTL", 11),
                           ("PERSPECTIVE", 1), ("CMDACTIVE", 1), ("CVPORT", 1)):
            with patch.dict(self.vars, {key: value}):
                self.assertIn("HOLD", self.prepare())
        with patch.dict(self.g, {"*c3d-jm-pending-close*": "pending"}):
            self.assertIn("입력", self.prepare())
        self.vars["UNDOCTL"] = 61
        self.info.return_value = ["C3D_JOG_9", "ACAD2022"]
        self.assertIn("JOG_PROTOCOL_MISMATCH", self.prepare())
        self.ask.assert_not_called()
        self.undo.assert_not_called()
        self.scan.assert_not_called()
        self.publish.assert_not_called()
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])

    def test_wrong_block_or_contaminated_drawing(self):
        self.vars["UNDOCTL"] = 61
        self.fixture(cover=True)
        self.block = "C3DEX03_THIN"
        self.assertIn("HOLD", self.prepare())
        for cover in (False, True):
            self.fixture(cover)
            self.selection = ["A", "B", "C"] if cover else ["A", "B"]
            self.assertIn("HOLD", self.prepare())
            self.fixture(cover)
            self.selection.append("E")
            self.assertIn("HOLD", self.prepare())
        self.scan.assert_not_called()
        self.publish.assert_not_called()
        self.ask.assert_not_called()
        self.undo.assert_not_called()

    def test_modified_solids_or_unexpected_reference_count(self):
        self.vars["UNDOCTL"] = 61
        for cover in (False, True):
            with self.subTest(cover=cover):
                self.fixture(cover)
                self.scene[2][1][0] -= 1.
                self.assertIn("HOLD", self.prepare())
                self.fixture(cover)
                self.scene[2][1][2] += 1.
                self.assertIn("HOLD", self.prepare())
                self.fixture(cover)
                self.scene[3][2][0] -= 1.
                self.assertIn("HOLD", self.prepare())
                self.fixture(cover)
                self.scene[1] = 1 if cover else 0
                self.assertIn("HOLD", self.prepare())
                self.fixture(cover)
                self.scene.append(["E", [0., 0., 0.], [1., 1., 1.]])
                self.assertIn("HOLD", self.prepare())
        self.publish.assert_not_called()
        self.ask.assert_not_called()
        self.undo.assert_not_called()
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])

    def test_missing_native_symbols_prevent_registration(self):
        self.vars["UNDOCTL"] = 61
        for missing, message in (("c3d_ci22_scan_5", "검사 DLL"),
                                 ("c3d_jog_start_17", "JOG_FUNCTIONS_UNAVAILABLE"),
                                 ("c3d_jog_orbit_17", "JOG_FUNCTIONS_UNAVAILABLE")):
            def kind(name):
                return None if name == Sym(missing) else Sym("exrxsubr")

            with patch.dict(self.g, {"c3d-jb-symbol-type": kind}):
                self.assertIn(message, self.prepare())
        self.scan.assert_not_called()
        self.info.assert_not_called()
        self.publish.assert_not_called()
        self.ask.assert_not_called()
        self.undo.assert_not_called()

    def test_end_one_idle_group_on_fresh_cover_and_slider(self):
        for cover in (True, False):
            with self.subTest(cover=cover), patch.dict(self.g), patch.dict(self.vars, {"UNDOCTL": 61}):
                self.fixture(cover)
                for mock in (self.ask, self.options, self.undo, self.publish, self.scan):
                    mock.reset_mock()
                self.ask.return_value = "End"
                self.assertIn("READY / WORLD SLIDER", self.prepare())
                self.options.assert_called_once_with("End Cancel")
                self.ask.assert_called_once()
                self.undo.assert_called_once_with("_.UNDO", "_END")
                self.assertEqual(self.vars["UNDOCTL"], 53)
                self.assertEqual(self.vars["CMDECHO"], 1)
                self.assertFalse(self.g["*c3d-owned-undo*"])
                self.publish.assert_called_once()
                self.assertEqual(self.call("c3d-ci-setting"), ["On", 2.0])
                self.assertEqual(self.scan.call_count, 4)

    def test_default_and_explicit_cancel_leave_group_and_example_untouched(self):
        self.vars["UNDOCTL"] = 61
        for answer in (None, "Cancel"):
            self.ask.return_value = answer
            self.assertIn("취소", self.prepare())
            self.assertIn("<Cancel>", self.ask.call_args.args[0])
            self.assertEqual(self.vars["UNDOCTL"], 61)
            self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.undo.assert_not_called()
        self.publish.assert_not_called()

    def test_no_prompt_on_active_group_history_or_missing_reactor(self):
        self.vars["UNDOCTL"] = 61
        for overrides in ({"*c3d-owned-undo*": TRUE}, {"*c3d-jm-token*": "active"},
                          {"*c3d-jm-pending-close*": TRUE}, {"*c3d-session*": TRUE},
                          {"*c3d-g6b-context*": TRUE}, {"dictsearch": lambda *_: TRUE},
                          {"c3d-sync-reactor-live-p": lambda: None}):
            with patch.dict(self.g, overrides):
                self.assertIn("HOLD", self.prepare())
        self.ask.assert_not_called()
        self.undo.assert_not_called()
        self.publish.assert_not_called()

    def test_prompt_does_not_authorize_changed_document_scene_or_input(self):
        self.vars["UNDOCTL"] = 61
        def switch(_):
            self.doc = "other"
            return "End"

        self.ask.side_effect = switch
        self.assertIn("HOLD", self.prepare())
        self.doc = "doc"
        self.ask.side_effect = None
        self.ask.return_value = "End"
        self.scan.side_effect = [self.scene, ["OK", 0, *self.scene[2:]]]
        self.assertIn("HOLD", self.prepare())
        self.scan.side_effect = None
        self.info.side_effect = [self.info.return_value, ["C3D_JOG_9", "ACAD2022"]]
        self.assertIn("HOLD", self.prepare())
        self.assertEqual(self.vars["UNDOCTL"], 61)
        self.undo.assert_not_called()
        self.publish.assert_not_called()

    def test_failed_end_or_wrong_undo_bits_stop_before_mate(self):
        self.ask.return_value = "End"
        for result in (61, 49):
            with patch.dict(self.vars, {"UNDOCTL": 61}):
                self.undo.side_effect = lambda *_: self.vars.update(UNDOCTL=result)
                self.assertIn("ENTRY_UNDO_END_UNCONFIRMED", self.prepare())
                self.assertEqual(self.vars["CMDECHO"], 1)
        self.assertEqual(self.undo.call_count, 2)
        self.publish.assert_not_called()

    def test_changed_cover_after_end_prevents_publish(self):
        self.fixture(cover=True)
        self.vars["UNDOCTL"] = 61
        self.ask.return_value = "End"
        self.scan.side_effect = [self.scene, self.scene, ["OK", 1, *self.scene[2:]]]
        self.assertIn("HOLD", self.prepare())
        self.undo.assert_called_once_with("_.UNDO", "_END")
        self.publish.assert_not_called()
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])

    def test_unconfirmed_result_or_changed_scene_preserves_setting(self):
        with patch.dict(self.g, {"c:c3dexample": lambda: None}):
            self.assertIn("HOLD", self.prepare())
        self.scan.side_effect = [self.scene, ["OK", 0, *self.scene[2:]]]
        self.assertIn("HOLD", self.prepare())
        self.publish.assert_called_once()
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])

    def test_cover_changed_after_publication_preserves_setting(self):
        self.fixture(cover=True)
        self.scan.side_effect = [self.scene, ["OK", 0, ["B", [14., -2., 10.], [30., 12., 13.]],
                                              self.scene[3]]]
        self.assertIn("HOLD", self.prepare())
        self.publish.assert_called_once()
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
