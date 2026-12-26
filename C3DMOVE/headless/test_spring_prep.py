"""Use actual R18 DXF handles, mock native shape replies and the typed ledger."""
from copy import deepcopy
from math import pi
from unittest import TestCase
from unittest.mock import Mock, patch

import build_spring as release
import test_cam_prep as parent
from lisp import Sym
from support import spring_core
from test_push_prep import record
from test_rotary_prep import fixture


class SpringPrepTests(TestCase):
    use_typed_ledger = parent.CamPrepTests.use_typed_ledger
    invoke = parent.CamPrepTests.invoke

    def setUp(self):
        with patch.multiple(parent, PRODUCT=release.PRODUCT, JOG_FUNCTIONS=release.JOG_FUNCTIONS,
                            COLLISION_FUNCTIONS=release.COLLISION_FUNCTIONS, cam_core=spring_core):
            parent.CamPrepTests.setUp(self)
        for key in ("cylinder", "box", "scan", "sample"):
            name = "c3d_ci22_" + key
            self.g[name + "_10"] = self.g.pop(name + "_9")
        self.g["c3d_jog_info_24"] = self.g.pop("c3d_jog_info_23")
        self.host.info.return_value = list(release.JOG_INFO)

    def load(self, roller):
        self.env.entities, self.children, model = fixture(release.ROLLER if roller else release.EXAMPLE)
        self.assertEqual(model, ["34", "3B", "3E"])
        self.assertEqual(self.children, {"C3DEX17_CAM":"33", "C3DEX17_"+("ROLLER" if roller else "FLAT"):"3A"})
        self.host.selection = list(reversed(model))
        lo, hi = ([-3.,9.,0.],[3.,15.,10.]) if roller else ([-8.,10.,0.],[8.,14.,10.])
        self.host.scene = ["OK", 0, ["3B/3A", lo,hi],
                           ["3E", [-9.,23.,0.], [9.,25.,10.]],
                           ["34/33", [-5.,-10.,0.], [15.,10.,10.]]]
        self.host.scan.return_value = self.host.scene
        self.cylinders = {"34/33":["CYLINDER",[5.,0.,0.],[5.,0.,10.],10.]}
        self.boxes = {"3E"}
        if roller:
            self.cylinders["3B/3A"] = [["CYLINDER",[0.,12.,0.],[0.,12.,10.],3.]]
        else:
            self.boxes.add("3B/3A")

    def rejected(self, name="C3DSPRINGPREP"):
        return parent.CamPrepTests.rejected(self, name)

    def prepared(self, kind, y, top, cmd="C3DSPRINGPREP"):
        actions = self.use_typed_ledger(cmd)
        msg = self.invoke(cmd)
        self.assertIn("READY / WORLD PIN +Z, SLIDER +Y", msg)
        self.assertNotIn("레버", msg)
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
                       "*ci-source*":scene,
                       "*ci-bodies*":self.call("c3d-ci-bind",scene,self.field(source,"BODIES"))})
        for part, driver in (("PART_001","CAM"),("PART_002","FOLLOWER")):
            self.g["*c3d-ik-request*"] = record(part=part)
            pair = self.call("c3d-r17-start")
            self.assertEqual(self.field(pair,"INPUT"), driver)
            self.assertEqual(self.field(pair,"ORIGINAL"),[0.,y])
            self.assertEqual(self.field(self.g["*r8-detail*"],"KIND"),kind)
            self.assertEqual(self.field(self.g["*r8-detail*"],"TYPE"), "SPRING")
            self.assertTrue(self.call("c3d-r17-proof",pair))
            step = self.call("c3d-r18-solve",0.,y,driver,pi*4.5 if driver=="CAM" else 20.)
            self.assertEqual(self.field(step,"STATUS"),"PUSH" if driver=="CAM" else "LIMIT")
            self.assertAlmostEqual(self.field(step,"Y"),top)
        self.host.publish.assert_called_once()

    def test_flat_install_reopen_and_both_drivers(self):
        self.prepared("FLAT",10.,15.)

    def test_roller_install_reopen_and_both_drivers(self):
        self.load(True)
        self.prepared("ROLLER",12.,18.)

    def test_custom_flat_with_other_eccentricity(self):
        self.g["entsel"] = Mock(side_effect=[["34",[14.,0.,0.]],["3B",[5.,11.,0.]]])
        self.host.scene[4][1][0],self.host.scene[4][2][0] = -7.,13.
        self.cylinders["34/33"] = ["CYLINDER",[3.,0.,0.],[3.,0.,10.],10.]
        self.prepared("FLAT",10.,13.,"C3DSPRINGSET")

    def test_parent_prep_rejects_named_spring_and_wrong_command(self):
        self.rejected("C3DCAMPREP")
        self.g["entsel"] = Mock(side_effect=[["34",[14.,0.,0.]],["3B",[5.,11.,0.]]])
        self.rejected("C3DCAMSET")
        parent.CamPrepTests.load(self, False)
        self.assertIn("17_SPRING",self.rejected())

    def test_initial_gap_or_offset_axis_cannot_use_tangent_roller(self):
        self.load(True)
        for x,y in ((0.,12.001),(0.,11.999),(.1,12.)):
            self.cylinders["3B/3A"] = ["CYLINDER",[x,y,0.],[x,y,10.],3.]
            self.rejected()

    def test_custom_plate_covers_both_sides_and_clears_global_peak(self):
        original = deepcopy(self.host.scene)
        for row,axis,coord,value in [(2,1,0,-4.999),(2,2,0,4.999),(3,1,0,.1),
                                     (2,1,2,10.),(3,1,1,19.), (3,1,1,18.9)]:
            bad = deepcopy(original)
            bad[row][axis][coord] = value
            self.host.scan.return_value = bad
            self.g["entsel"] = Mock(side_effect=[["34",[14.,0.,0.]],["3B",[5.,11.,0.]]])
            self.rejected("C3DSPRINGSET")
        self.host.scan.return_value = original + [["9D",[30.,0.,0.],[52.,10.,10.]]]
        self.rejected()

    def test_cancel_or_changed_cylinder_on_undo_prompt(self):
        self.host.vars["UNDOCTL"] = 61
        self.rejected()
        def change(_):
            self.cylinders["34/33"] = None
            return "End"
        self.host.ask.side_effect = change
        self.rejected()

    def test_native_builder_selectors_and_nonempty_model(self):
        zoom = self.g["command-s"] = Mock()
        for choice,kind in [(None,"SPRING_FLAT"),("Roller","SPRING_ROLLER")]:
            self.host.ask.return_value = choice
            self.assertIn("생성 완료",self.invoke("C3DSPRINGBUILD"))
            self.builder.assert_called_with(kind)
            zoom.assert_called_with("_.ZOOM","_Extents")
        zoom.reset_mock()
        self.builder.return_value = "CI22_ERROR SAMPLE_MODEL_NOT_EMPTY"
        self.assertIn("SAMPLE_MODEL_NOT_EMPTY",self.invoke("C3DSPRINGBUILD"))
        zoom.assert_not_called()
        self.host.publish.assert_not_called()

    def test_native_builder_requires_mm_model_tab_and_new_dll(self):
        for units,tab in [(1,1),(4,0)]:
            self.host.vars.update(INSUNITS=units,TILEMODE=tab)
            self.assertIn("HOLD",self.invoke("C3DSPRINGBUILD"))
        self.host.vars.update(TILEMODE=1)
        self.names.remove(Sym("C3D_CI22_CYLINDER_10"))
        self.assertIn("HOLD",self.invoke("C3DSPRINGBUILD"))
        self.builder.assert_not_called()
