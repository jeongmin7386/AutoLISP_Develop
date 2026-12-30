"""R19 preparation, creation and body identification with the saved DXF handles."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock, patch

import build_profile as release
import test_cam_prep as parent
from lisp import Sym
from profile_mock import ellipse, custom, prism, track, trilobe
from support import profile_core
from test_push_prep import record
from test_rotary_prep import fixture


class ProfilePrepTests(TestCase):
    use_typed_ledger = parent.CamPrepTests.use_typed_ledger
    invoke = parent.CamPrepTests.invoke

    def setUp(self):
        with patch.multiple(parent, PRODUCT=release.PRODUCT, JOG_FUNCTIONS=release.JOG_FUNCTIONS,
                            COLLISION_FUNCTIONS=release.COLLISION_FUNCTIONS, cam_core=profile_core):
            parent.CamPrepTests.setUp(self)
        for key in ("cylinder", "box", "scan", "sample"):
            name = "c3d_ci22_" + key
            self.g[name + "_11"] = self.g.pop(name + "_9")
        self.g["c3d_jog_info_25"] = self.g.pop("c3d_jog_info_23")
        self.host.info.return_value = list(release.JOG_INFO)
        self.g.update({"c3d_ci22_prism_11": lambda path: self.packet if path == "34/33" else None,
                       "c3d_ci22_track_11": track, "c3d_ci22_builder_11": self.builder,
                       "strcase": str.upper, "getreal": Mock(return_value=None),
                       "getint": Mock(return_value=None), "command-s": Mock()})

    def load(self, roller, law=False):
        filename = release.ROLLER if roller else (release.CUSTOM if law else release.EXAMPLE)
        self.env.entities, self.children, model = fixture(filename)
        self.assertEqual(model, ["34", "3B", "3E"])
        self.assertEqual(self.children, {"C3DEX18_CAM":"33", "C3DEX18_"+("ROLLER" if roller else "FLAT"):"3A"})
        self.host.selection = list(reversed(model))
        h = 13.9 if roller else 10. if law else 9.
        lo,hi = ([-3.,h-3.,0.],[3.,h+3.,10.]) if roller else ([-16.,h,0.],[16.,h+4.,10.])
        v = (trilobe if roller else custom if law else ellipse)(360)
        self.packet = prism(v)
        xs, ys, _ = zip(*v)
        self.host.scene = ["OK", 0, ["3B/3A", lo,hi],
                           ["3E", [-10.,25.,0.], [10.,27.,10.]],
                           ["34/33", [min(xs),min(ys),0.], [max(xs),max(ys),10.]]]
        self.host.scan.return_value = self.host.scene
        self.cylinders = {}
        self.boxes = {"3E"}
        if roller:
            self.cylinders["3B/3A"] = [["CYLINDER",[0.,h,0.],[0.,h,10.],3.]]
        else:
            self.boxes.add("3B/3A")

    def rejected(self, name="C3DPROFILEPREP"):
        return parent.CamPrepTests.rejected(self, name)

    def prepared(self, kind, y, top, cmd="C3DPROFILEPREP"):
        actions = self.use_typed_ledger(cmd)
        msg = self.invoke(cmd)
        self.assertIn("READY / WORLD PIN +Z, SLIDER +Y", msg)
        self.assertEqual(actions, ["_END", "_BEGIN", "_END"])
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.call("c3d-ci-setting"), ["On",0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        model = self.field(binding, "MODEL")
        self.assertEqual([self.field(j,"TYPE") for j in self.field(model,"JOINTS")], ["PIN","SLIDER"])
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["34","3B"])
        self.g.update({"*sm-g6-state*":record(last=binding), "*ci-mode*":"On","*ci-margin*":0.,
                       "*ci-source*":scene, "*c3d-ik-request*":record(part="PART_001"),
                       "*ci-bodies*":self.call("c3d-ci-bind",scene,self.field(source,"BODIES"))})
        pair = self.call("c3d-r17-start")
        self.assertEqual(self.field(pair,"INPUT"), "CAM")
        self.assertEqual(self.field(pair,"ORIGINAL"),[0.,y])
        self.assertEqual(self.field(self.g["*r8-detail*"],"KIND"),kind)
        self.assertEqual(self.field(self.g["*r8-detail*"],"TYPE"), "PROFILE")
        self.assertTrue(self.call("c3d-r17-proof",pair))
        self.assertAlmostEqual(self.g["*r17-profile*"][7],top)
        self.host.publish.assert_called_once()

    def test_ellipse_prep(self):
        self.prepared("FLAT",9.,14.)

    def test_trilobe_prep(self):
        self.load(True)
        self.prepared("ROLLER",13.9,16.1)

    def test_custom_prep(self):
        self.load(False,True)
        self.prepared("FLAT",10.,14.)

    def test_manual_shape_with_different_vertex_count(self):
        self.packet = prism(ellipse(48))
        self.rejected()
        self.g["entsel"] = Mock(side_effect=[["34",[12.,0.,0.]],["3B",[4.,10.,0.]]])
        self.prepared("FLAT",9.,14.,"C3DPROFILESET")

    def test_reject_wrong_assembly_and_legacy_commands(self):
        self.rejected("C3DSPRINGPREP")
        self.rejected("C3DCAMPREP")
        self.g["entsel"] = Mock(side_effect=[["34",[12.,0.,0.]],["3B",[4.,10.,0.]]])
        self.rejected("C3DSPRINGSET")
        parent.CamPrepTests.load(self, False)
        self.assertIn("18C", self.rejected())

    def test_reject_uncertified_profile_and_bad_result(self):
        original = self.packet
        for pkt in [None, ["PRISM",0.,10.], ["PRISM",0.,9.,*original[3:]], original[:3]+original[:2:-1],
                    "CI22_ERROR PRISM_READ", ["PRISM",0.,10.,None,*original[4:]]]:
            self.packet = pkt
            self.rejected()
        self.packet = original
        for reply in [None, ["TRACK",9.], ["TRACK",9.,0.,9.,0.,.9,0.,8.9,14.,14.]]:
            self.g["c3d_ci22_track_11"] = Mock(return_value=reply)
            self.rejected()

    def test_initial_separation_short_plate_and_obstructed_crest(self):
        original = deepcopy(self.host.scene)
        for row,axis,coord,value in [(2,1,0,-13.99),(2,2,0,13.99),(3,1,0,.1),
                                     (2,1,1,9.01),(2,1,2,10.),(3,1,1,18.),(3,1,1,17.9)]:
            bad = deepcopy(original)
            bad[row][axis][coord] = value
            self.host.scan.return_value = bad
            self.rejected()
        self.host.scan.return_value = original + [["9D",[30.,0.,0.],[52.,10.,10.]]]
        self.rejected()

    def test_refuse_shape_replaced_during_undo(self):
        self.host.vars["UNDOCTL"] = 61
        def change(_):
            self.packet = None
            return "End"
        self.host.ask.side_effect = change
        self.rejected()

    def test_create_defaults_and_custom_parameters(self):
        for key,kind,r in [(None,"ELLIPSE",0.),("Trilobe","TRILOBE",3.),("Custom","CUSTOM",0.)]:
            self.host.ask.side_effect = [key,None]
            self.assertIn("생성 완료",self.invoke("C3DPROFILEBUILD"))
            self.builder.assert_called_with(kind,10.,4.,140.,40.,140.,r)
            self.g["command-s"].assert_called_with("_.ZOOM","_Extents")
        self.host.ask.side_effect = ["Custom","Roller"]
        self.g["getint"].side_effect = [120,60,135]
        self.g["getreal"].side_effect = [8.5,4.5]
        self.assertIn("45°",self.invoke("C3DPROFILEBUILD"))
        self.builder.assert_called_with("CUSTOM",8.5,4.5,120.,60.,135.,3.)
        self.host.publish.assert_not_called()

    def test_creation_guards(self):
        self.builder.return_value = "CI22_ERROR BUILDER_MODEL_NOT_EMPTY"
        self.host.ask.side_effect = ["Custom","Flat"]
        self.assertIn("BUILDER_MODEL_NOT_EMPTY",self.invoke("C3DPROFILEBUILD"))
        self.builder.reset_mock()
        for units,tab in [(1,1),(4,0)]:
            self.host.vars.update(INSUNITS=units,TILEMODE=tab)
            self.assertIn("HOLD",self.invoke("C3DPROFILEBUILD"))
        self.host.vars.update(TILEMODE=1)
        self.names.remove(Sym("C3D_CI22_PRISM_11"))
        self.assertIn("HOLD",self.invoke("C3DPROFILEBUILD"))
        self.builder.assert_not_called()
        self.g["command-s"].assert_not_called()
