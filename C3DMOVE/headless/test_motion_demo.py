"""Exercise the read-only L27 companion command on the actual core under headless."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Runtime, Sym, TRUE, read_forms
from support import core, ROOT
from samples.package import drag_addon

ADDON = ROOT / "samples/C3D_MotionTest_L27.lsp"


class MotionDemoTests(TestCase):
    def setUp(self):
        vm = core()
        self.enterContext(patch.dict(vm.functions, Runtime(ADDON).functions))
        self.vm = vm
        self.call = vm.call
        self.output = []
        self.scene = ["OK", 0, ["A", [0., 0., 0.], [10., 10., 10.]],
                      ["B", [8., 0., 0.], [18., 10., 10.]]]
        self.scan = Mock(side_effect=lambda: self.scene)
        self.pair = Mock(return_value="YES_VOLUME")

        def catch(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as error:
                return error

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        self.g = vm.globals
        self.enterContext(patch.dict(self.g, {
            "*c3d-jb-loaded-product*": "1.86.2-COLLISION", "c3d-ci22-ready": lambda: TRUE,
            "getvar": {"ACADVER": "24.1", "TILEMODE": 1, "BLOCKEDITOR": 0, "REFEDITNAME": ""}.get,
            "exit": abort, "vl-catch-all-apply": catch,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-catch-all-error-message": str, "princ": lambda s="": self.output.append(s),
            "vl-princ-to-string": repr, "substr": lambda s,i,n: s[i-1:i-1+n],
            "vl-string-search": lambda token, s: s.index(token) if token in s else None,
            "c3d_ci22_scan_3": self.scan, "c3d_ci22_pair_3": self.pair,
        }))

    def run_demo(self):
        self.output.clear()
        self.call("c:c3dmotiontest")
        return "".join(self.output)

    def test_both_drawing_orders_and_virtual_poses(self):
        for sequence in (self.scene[2:], self.scene[2:][::-1]):
            self.scene[2:] = sequence
            self.pair.reset_mock()
            self.scan.reset_mock()
            text = self.run_demo()
            self.assertIn("PASS 8/8", text)
            self.assertEqual(text.count("BOUND_HOLD"), 2)
            self.assertEqual(text.count("INTERFERENCE"), 2)
            self.assertEqual(self.scan.call_count, 2)
            self.assertEqual(self.pair.call_count, 2)
            identity = [float(i % 5 == 0) for i in range(16)]
            moved = identity.copy()
            moved[3] = -1.
            for request in self.pair.call_args_list:
                self.assertEqual(request.args, ("A", moved, "B", identity))

    def test_wrong_drawing_or_changed_source(self):
        self.scan.side_effect = [self.scene[:3], self.scene, ["OK", 1, *self.scene[2:]]]
        self.assertIn("HOLD", self.run_demo())
        self.pair.assert_not_called()
        text = self.run_demo()
        self.assertIn("COLLISION_SOURCE_CHANGED", text)
        self.assertNotIn("PASS 8", text)

    def test_bad_result_or_failure_never_passes(self):
        self.pair.return_value = "NO"
        self.assertIn("FAIL 6/8", self.run_demo())
        self.pair.return_value = "CI22_ERROR GeneralModelingFailure"
        self.assertIn("HOLD / COLLISION_SOLID", self.run_demo())

    def test_wrong_release_or_active_input_runs_no_scan(self):
        with patch.dict(self.g, {"*c3d-jb-loaded-product*": "1.86.1-COLLISION"}):
            self.assertIn("C3D_Load_1_86_2_L27", self.run_demo())
        with patch.dict(self.g, {"*c3d-jm-pending-close*": "pending"}):
            self.assertIn("입력", self.run_demo())
        self.scan.assert_not_called()

    def drag(self, events, **overrides):
        """Run even the action_tile expressions from the standalone download.

        The host dialog, file I/O and native scan/pair functions are doubles.
        """
        data = drag_addon()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(data.count(b"\r\n"), len(data.splitlines()))
        functions = Runtime(data).functions
        self.assertIn("c3d-mtest-fixture", functions)
        self.assertIn("c:c3dmotiontest", functions)
        self.enterContext(patch.dict(self.vm.functions, functions))
        tiles, actions, lines = {}, {}, []
        self.frames = []
        self.done = Mock()
        self.delete = Mock()
        self.unload = Mock()
        self.vectors = Mock()

        def dialog():
            dcl = "\n".join(lines)
            self.assertEqual(dcl.count("{"), dcl.count("}"))
            for key in set(actions) | set(tiles) | {"onimg", "frameimg"}:
                self.assertIn('key = "' + key + '"', dcl)
            for event in events:
                if isinstance(event, int):
                    self.g["$value"] = tiles["travel"] = str(event)
                    event = "travel"
                (expr,) = read_forms(actions[event].encode())
                self.vm._eval(expr)
                if self.done.called:
                    break
                self.frames.append(tiles.copy())
            return 0

        def fill(x, y, w, h, color):
            self.assertTrue(0 <= x < x+w <= 453)
            self.assertTrue(0 <= y < y+h <= 47)

        self.output.clear()
        with patch.dict(self.g, {
            "vl-filename-mktemp": lambda *_: "fixture.dcl", "findfile": lambda *_: None,
            "open": lambda p, m: "stream", "close": Mock(),
            "write-line": lambda s, f: lines.append(s), "vl-file-delete": self.delete,
            "load_dialog": lambda _: 12, "new_dialog": lambda *_: TRUE,
            "set_tile": tiles.__setitem__, "action_tile": actions.__setitem__,
            "start_dialog": dialog, "unload_dialog": self.unload, "done_dialog": self.done,
            "dimx_tile": lambda _: 453, "dimy_tile": lambda _: 47,
            "fill_image": fill, "vector_image": self.vectors, "start_image": Mock(),
            "end_image": Mock(), "mode_tile": Mock(), "atoi": int, **overrides,
        }):
            self.call("c:c3ddragtest")
        return "".join(self.output)

    def test_drag_compares_rejected_and_accepted_travel(self):
        text = self.drag(["near", "edge", 80, "back", "hit", "zero", "jump", "cancel"])
        expected = [
            ("79", "7.9", "PASS", "7.9", "PASS"),
            ("80", "7.9", "BOUND_HOLD", "8.0", "PASS"),
            ("80", "7.9", "BOUND_HOLD", "8.0", "PASS"),
            ("60", "6.0", "PASS", "6.0", "PASS"),
            ("110", "6.0", "INTERFERENCE", "6.0", "INTERFERENCE"),
            ("0", "0.0", "PASS", "0.0", "PASS"),
            ("320", "0.0", "BOUND_HOLD", "32.0", "PASS"),
        ]
        self.assertEqual(len(self.frames), len(expected))
        for frame, (target, on, status, endpoint, result) in zip(self.frames, expected):
            self.assertEqual(frame["travel"], target)
            self.assertEqual(frame["ontxt"].split()[-3:], [on, "/", status])
            self.assertEqual(frame["frametxt"].split()[-3:], [endpoint, "/", result])
        self.assertIn("가상 이동량 32.0", text)
        self.assertIn("BOUND_HOLD", text)
        self.assertEqual(self.scan.call_count, 2)
        self.assertEqual(self.pair.call_count, 2)
        self.assertEqual(self.vectors.call_count, 16)
        self.unload.assert_called_once_with(12)
        self.delete.assert_called_once_with("fixture.dcl")

    def test_drag_jump_after_rejected_overlap_keeps_last_accepted_position(self):
        text = self.drag(["near", "edge", "back", "hit", "jump", "cancel"])
        self.assertEqual(len(self.frames), 5)
        overlap, jump = self.frames[-2:]
        self.assertEqual(overlap["travel"], "110")
        for key in ("ontxt", "frametxt"):
            self.assertEqual(overlap[key].split()[-3:], ["6.0", "/", "INTERFERENCE"])
        self.assertEqual(jump["travel"], "320")
        self.assertEqual(jump["request"].split()[:3], ["요청", "이동량", "32.0"])
        self.assertEqual(jump["ontxt"].split()[-3:], ["6.0", "/", "BOUND_HOLD"])
        self.assertEqual(jump["frametxt"].split()[-3:], ["32.0", "/", "PASS"])
        summary = " ".join(text.split())
        self.assertIn("가상 이동량 32.0", summary)
        self.assertIn("On 허용 위치 6.0 / BOUND_HOLD", summary)
        self.assertIn("Frame 허용 위치 32.0 / PASS", summary)

    def test_drag_slider_repeats_and_reverses(self):
        self.drag([74, 75, 79, 80, 110, 110, 78, "cancel"])
        self.assertEqual(len(self.frames), 7)
        for key in ("ontxt", "frametxt"):
            self.assertIn("7.8", self.frames[-1][key])
            self.assertIn("PASS", self.frames[-1][key])
        self.assertEqual(self.pair.call_count, 2)

    def test_drag_holds_on_native_error_or_changed_source(self):
        self.pair.return_value = "CI22_ERROR GeneralModelingFailure"
        text = self.drag(["near", "hit", "jump"])
        self.assertIn("HOLD / COLLISION_SOLID", text)
        self.assertNotIn("가상 이동량", text)
        self.done.assert_called_once_with(0)
        self.delete.assert_called_once_with("fixture.dcl")
        self.unload.assert_called_once_with(12)
        self.scan.side_effect = [self.scene, ["OK", 1, *self.scene[2:]]]
        self.assertIn("HOLD / COLLISION_SOURCE_CHANGED", self.drag(["edge", "cancel"]))

    def test_drag_cleanup_owns_only_its_temporary_file(self):
        self.assertIn("HOLD / DCL_WRITE", self.drag([], findfile=lambda p: p))
        self.delete.assert_not_called()
        self.assertIn("HOLD / DCL_LOAD", self.drag([], load_dialog=lambda _: -1))
        self.delete.assert_called_once_with("fixture.dcl")
        self.unload.assert_not_called()
        self.scan.side_effect = [self.scene[:3]]
        self.assertIn("HOLD", self.drag([]))
        self.delete.assert_not_called()
