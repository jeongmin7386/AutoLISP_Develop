"""C3DROTARYSET uses picked roles, native dimensions and the live typed ledger."""
from copy import deepcopy
from math import asin, atan, hypot
from unittest import TestCase
from unittest.mock import Mock, patch

import test_rotary_prep
from lisp import TRUE, cons
from test_push_prep import record


class RotarySetTests(TestCase):
    def setUp(self):
        prep = self.prep = test_rotary_prep.RotaryPrepTests()
        self.addCleanup(prep.doCleanups)
        prep.setUp()
        self.g, self.call, self.field, self.host = prep.g, prep.call, prep.field, prep.host
        # Different names, a shared arbitrary layer, different handles and
        # selection order opposite to the model scan. Both block bases are zero.
        self.pivot = [10., 5., 0.]
        self.corner = [16., 17., 0.]
        self.entities = prep.env.entities = {
            "AF": [cons(0, "INSERT"), cons(2, "링크"), cons(8, "기구"), cons(10, self.pivot)],
            "1D": [cons(0, "INSERT"), cons(2, "TOOL"), cons(8, "기구"), cons(10, self.corner)],
            "25": [cons(0, "3DSOLID"), cons(8, "0")],
            "9C": [cons(0, "3DSOLID")], "1A": [cons(0, "3DSOLID")],
        }
        prep.children = {"링크": "9C", "TOOL": "1A"}
        self.host.selection = ["1D", "25", "AF"]
        self.host.scene = ["OK", 0, ["1D/1A", [16., 17., 0.], [46., 26., 10.]],
                           ["25", [16., 38., 0.], [46., 44., 10.]],
                           ["AF/9C", [7., 2., 0.], [40., 8., 10.]]]
        self.host.scan.return_value = self.host.scene
        prep.boxes = {"1D/1A": "BOX", "25": "BOX"}
        self.profile = ["PROFILE", [-3., -3., 0.], [30., 3., 10.]]
        prep.lever.side_effect = lambda path, angle, pivot: (
            self.profile if (path, angle, pivot) == ("AF/9C", 0., self.pivot) else "UNPROVEN")
        self.pick = self.g["entsel"] = Mock()
        self.host.vars["UNDOCTL"] = 61

    def setup_rotary(self, *picks):
        # The point returned by entsel may be in a non-world UCS. It must never
        # replace the INSERT origin as the joint anchor.
        self.pick.side_effect = [[key, [-7., 90., 4.]] if key else None for key in picks]
        self.host.output.clear()
        self.call("c:c3drotaryset")
        self.host.move.assert_not_called()
        self.assertFalse(self.g.get("*c3d-rtp-picks*"))
        return "".join(self.host.output)

    def reject(self, *picks):
        text = self.setup_rotary(*picks)
        self.assertIn("[C3DROTARYSET] HOLD", text)
        self.assertNotIn("READY /", text)
        self.assertEqual(self.g["*c3d-ci-setting*"], ["doc", "Frame", 0.])
        self.host.publish.assert_not_called()
        self.host.undo.assert_not_called()
        self.prep.env.install.assert_not_called()
        self.prep.env.enable.assert_not_called()
        return text

    def test_custom_picks_install_and_activate_both_drivers(self):
        actions = self.prep.use_typed_ledger("C3DROTARYSET")
        output = self.setup_rotary("AF", "1D")
        self.assertIn("[C3DROTARYSET] READY / WORLD PIN +Z, SLIDER +Y", output)
        self.assertNotIn("예제 13", output)
        self.assertEqual(self.pick.call_count, 2)
        self.assertIn("레버", self.pick.call_args_list[0].args[0])
        self.assertIn("슬라이더", self.pick.call_args_list[1].args[0])
        self.host.ask.assert_called_once()
        self.assertEqual(actions, ["_END", "_BEGIN", "_END"])
        self.assertEqual(self.field(self.g["*c3d-ue-last*"], "COMMAND"), "C3DROTARYSET")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.prep.lever.assert_called_with("AF/9C", 0., self.pivot)
        self.assertEqual({c.args[0] for c in self.prep.env.box.call_args_list}, {"1D/1A", "25"})
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        self.assertEqual(self.field(binding, "HANDLES"), [cons("PART_001", "AF"), cons("PART_002", "1D")])
        model = self.field(binding, "MODEL")
        self.assertFalse(self.field(model, "RELATIONS"))
        self.assertFalse(self.field(model, "FIXED"))
        for i, joint in enumerate(self.field(model, "JOINTS")):
            self.assertEqual(self.field(joint, "TYPE"), ("PIN", "SLIDER")[i])
            self.assertEqual(self.field(joint, "A"), "WORLD")
            self.assertEqual(self.field(joint, "B"), ("PART_001", "PART_002")[i])
            frame = self.field(joint, "FRAME")
            self.assertEqual(self.field(frame, "POINT-A"), (self.pivot, self.corner)[i])
            self.assertEqual(self.field(frame, "POINT-B"), [0., 0., 0.])
            self.assertEqual(self.field(frame, "AXIS-A"), ([0., 0., 1.], [0., 1., 0.])[i])
            ref = self.call("c3d-g6-coordinate-ref", joint, ("ANGLE", "LINEAR")[i])
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(binding, "COORDINATES")), 0.)
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["AF", "1D"])
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*ci-mode*": "On", "*ci-margin*": 0.,
            "*ci-source*": scene, "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        for part, kind in (("PART_001", "LEVER"), ("PART_002", "SLIDER")):
            self.g["*c3d-ik-request*"] = record(part=part)
            pair = self.call("c3d-r14-start")
            self.assertEqual(self.field(self.g["*r8-detail*"], "STATUS"), "READY")
            self.assertEqual(self.field(pair, "INPUT"), kind)
            self.assertEqual(self.field(pair, "ORIGINAL"), [0., 17.])
            self.assertEqual(self.call("c3d-r14g-profile"), [30., 3., 5., 29.])
        upper = self.call("c3d-r14-solve", 0., 17., "LEVER", 1.)
        self.assertEqual(self.field(upper, "STATUS"), "STOP")
        self.assertAlmostEqual(self.field(upper, "Y"), 29., delta=.001)
        angle = self.field(upper, "ANGLE")
        self.assertAlmostEqual(angle, asin(24. / hypot(30., 3.)) - atan(.1), delta=.0001)
        lower = self.call("c3d-r14-solve", angle, self.field(upper, "Y"), "SLIDER", -24.)
        self.assertEqual(self.field(lower, "STATUS"), "LIMIT")
        self.assertEqual((self.field(lower, "ANGLE"), self.field(lower, "Y")), (0., 8.))
        self.assertIn("기존 세션", self.setup_rotary())
        self.assertEqual(self.pick.call_count, 2)
        self.host.publish.assert_called_once()

    def test_cancel_wrong_pick_duplicate_and_reverse_do_not_write(self):
        for picks in ((None,), ("AF", None), ("25",), ("AF", "AF"),
                      ("AF", "25"), ("1D", "AF")):
            with self.subTest(picks=picks):
                self.reject(*picks)
        self.host.ask.assert_not_called()
        # No stale picks may turn the strict example command into custom setup.
        self.assertIn("C3DEX13_ROTARY.dxf", self.prep.hold())

    def test_unavailable_session_bad_units_and_extra_geometry_never_prompt(self):
        for key in ("*c3d-session*", "*c3d-jm-pending-close*", "*c3d-sync*"):
            with patch.dict(self.g, {key: TRUE}):
                self.reject()
        for key, value in (("INSUNITS", 1), ("CMDACTIVE", 1), ("TILEMODE", 0)):
            with patch.dict(self.host.vars, {key: value}):
                self.reject()
        for items in (["AF", "1D"], ["AF", "1D", "25", "9C"]):
            with patch.object(self.host, "selection", items):
                self.reject()
        self.pick.assert_not_called()
        self.host.ask.assert_not_called()

    def test_invalid_block_shape_base_and_orientation_rejected(self):
        for key, tag in (("AF", cons(41, 2.)), ("1D", cons(50, .1)), ("AF", cons(66, 1)),
                         ("1D", cons(210, [0., 1., 0.])), ("AF", cons(360, "dictionary")),
                         ("AF", cons(330, "other")), ("1A", cons(0, "LINE")), ("25", cons(0, "INSERT"))):
            with self.subTest(tag=tag), patch.dict(self.entities, {key: [tag, *self.entities[key]]}):
                self.reject()
        with patch.dict(self.g, {"c3d-motion-block-reason": lambda e: "dynamic" if e == "1D" else None}):
            self.assertIn("dynamic", self.reject())
        with patch.dict(self.g, {"tblsearch": lambda *_: [cons(10, [1., 0., 0.]), cons(-2, "9C")]}):
            self.reject()
        with patch.dict(self.g, {"entnext": lambda e: "1A" if e == "9C" else None}):
            self.reject()
        self.pick.assert_not_called()

    def test_unproven_geometry_changed_scan_or_height_cannot_end_undo(self):
        with patch.dict(self.entities, {"1D": [cons(10, [16., 17., 2.]), *self.entities["1D"]]}):
            self.reject("AF", "1D")
        with patch.dict(self.prep.children, {"TOOL": "9C"}):
            self.reject("AF", "1D")
        with patch.dict(self.g, {"c3d_ci22_lever_8": lambda *_: "UNPROVEN"}):
            self.reject("AF", "1D")
        for key in ("1D/1A", "25"):
            with patch.dict(self.prep.boxes, {key: "UNPROVEN"}):
                self.reject("AF", "1D")
        with patch.dict(self.g, {"c3d-r14-layout": lambda *_: None}):
            self.reject("AF", "1D")
        self.host.ask.assert_not_called()
        self.assertIn("취소", self.reject("AF", "1D"))
        self.host.ask.return_value = "End"
        changed = deepcopy(self.host.scene)
        changed[3][1][1] -= .1
        self.host.scan.side_effect = [self.host.scene, changed]
        self.reject("AF", "1D")
        self.assertEqual(self.host.vars["UNDOCTL"], 61)

    def test_document_change_between_picks_stops_before_registration(self):
        def switch(prompt):
            self.host.doc = "other"
            return ["AF", [0., 0., 0.]]

        with patch.dict(self.g, {"entsel": switch}):
            self.reject()
        self.assertEqual(self.call("c3d-ci-setting"), ["Off", 0.])
        self.host.doc = "doc"
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.])
        self.host.ask.assert_not_called()
        self.host.scan.assert_not_called()

    def test_shared_nonzero_elevation_and_wrapped_native_profile(self):
        self.pivot[2] = self.corner[2] = 7.
        self.entities["AF"][-1] = cons(10, self.pivot)
        self.entities["1D"][-1] = cons(10, self.corner)
        for _, lo, hi in self.host.scene[2:]:
            lo[2] += 7.
            hi[2] += 7.
        self.profile = [self.profile]
        scene = self.call("c3d-rts-scene", "doc", ["AF", "1D", "25"])
        self.assertTrue(scene)
        self.assertEqual(self.field(scene[3], "PIVOT"), self.pivot)
        self.assertEqual(self.field(scene[3], "BASE"), self.corner)
        self.assertEqual(self.field(scene[3], "PROFILE"), [30., 3., 5., 29.])
        self.prep.lever.assert_called_once_with("AF/9C", 0., [10., 5., 7.])
