"""Exercise the real R17 loader product, DXF handles and typed PIN/SLIDER binding."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

import test_push_prep
import test_rotary_prep
from build_cam import PRODUCT, JOG_FUNCTIONS, COLLISION_FUNCTIONS, EXAMPLE, ROLLER
from lisp import TRUE, Sym, cons
from support import cam_core
from test_push_prep import record


class CamPrepTests(TestCase):
    use_typed_ledger = test_rotary_prep.RotaryPrepTests.use_typed_ledger

    def setUp(self):
        self.vm = cam_core()
        self.env = env = test_push_prep.PushPrepTests()
        self.addCleanup(env.doCleanups)
        env.vm = self.vm
        env.setUp()
        self.g, self.call, self.field, self.host = env.g, env.call, env.field, env.host
        for name in ("c3d_jog_info_18", "c3d_ci22_scan_6", "c3d_ci22_box_6"):
            self.g.pop(name)
        self.host.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        self.names = {Sym(n) for n in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.builder = Mock(return_value="BUILT")
        self.cylinder = Mock(side_effect=lambda path: self.cylinders.get(path))
        self.env.box.side_effect = lambda path: "BOX" if path in self.boxes else "UNPROVEN"
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_23": self.host.info,
            "c3d_ci22_box_9": env.box, "c3d_ci22_sample_9": self.builder,
            "c3d_ci22_cylinder_9": self.cylinder, "c3d_ci22_scan_9": self.host.scan,
            "c3d-jb-symbol-type": lambda n: Sym("exrxsubr") if n in self.names else None,
            "tblsearch": lambda _, n: [cons(10,[0.,0.,0.]), cons(-2,self.children.get(n))],
        })
        self.load(False)

    def load(self, roller):
        self.env.entities, self.children, model = test_rotary_prep.fixture(ROLLER if roller else EXAMPLE)
        self.assertEqual(model, ["34", "3B", "3E"])
        self.assertEqual(self.children, {"C3DEX16_CAM":"33", "C3DEX16_"+("ROLLER" if roller else "FLAT"):"3A"})
        self.host.selection = list(reversed(model))
        top = 19. if roller else 17.
        bx = 3. if roller else 8.
        self.host.scene = ["OK", 0, ["3B/3A", [-bx,11.,0.], [bx,top-2.,10.]],
                           ["3E", [-9.,top,0.], [9.,top+4.,10.]],
                           ["34/33", [-6.,-10.,0.], [14.,10.,10.]]]
        self.host.scan.return_value = self.host.scene
        self.cylinders = {"34/33":["CYLINDER",[4.,0.,0.],[4.,0.,10.],10.]}
        self.boxes = {"3E"}
        if roller:
            self.cylinders["3B/3A"] = [["CYLINDER",[0.,14.,0.],[0.,14.,10.],3.]]
        else:
            self.boxes.add("3B/3A")

    def invoke(self, name="C3DCAMPREP"):
        self.host.output.clear()
        self.call("c:"+name.lower())
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def rejected(self, name="C3DCAMPREP"):
        output = self.invoke(name)
        self.assertIn("HOLD", output)
        self.assertNotIn("READY /",output)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame",0.])
        self.host.publish.assert_not_called()
        self.env.install.assert_not_called()
        self.host.undo.assert_not_called()
        return output

    def verify_both_drivers(self, kind, y, top, cmd="C3DCAMPREP"):
        actions = self.use_typed_ledger(cmd)
        msg = self.invoke(cmd)
        self.assertIn("READY / WORLD PIN +Z, SLIDER +Y",msg)
        self.assertNotIn("레버",msg)
        self.assertEqual(actions, ["_END","_BEGIN","_END"])
        self.assertEqual(self.host.vars["UNDOCTL"],53)
        self.assertEqual(self.call("c3d-ci-setting"), ["On",0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.assertEqual(len(self.field(self.call("c3d-db"), "MATES")),2)
        binding = self.field(self.call("c3d-g6u-source"),"RECORD")
        model = self.field(binding,"MODEL")
        self.assertEqual([self.field(j,"TYPE") for j in self.field(model,"JOINTS")],["PIN","SLIDER"])
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture",["34","3B"])
        self.g.update({"*sm-g6-state*":record(last=binding), "*ci-mode*":"On","*ci-margin*":0.,
                       "*ci-source*":scene,
                       "*ci-bodies*":self.call("c3d-ci-bind",scene,self.field(source,"BODIES"))})
        for part, driver in (("PART_001","CAM"),("PART_002","FOLLOWER")):
            self.g["*c3d-ik-request*"]=record(part=part)
            pair = self.call("c3d-r17-start")
            self.assertEqual(self.field(pair,"INPUT"),driver)
            self.assertEqual(self.field(pair,"ORIGINAL"),[0.,y])
            self.assertEqual(self.field(self.g["*r8-detail*"],"KIND"),kind)
            self.assertTrue(self.call("c3d-r17-proof",pair))
            step = self.call("c3d-r17-solve",0.,y,driver,20.)
            self.assertEqual(self.field(step,"STATUS"),"STOP")
            self.assertAlmostEqual(self.field(step,"Y"),top,places=8)
        self.host.publish.assert_called_once()

    def test_flat_install_reopen_and_both_drivers(self):
        self.verify_both_drivers("FLAT",11.,13.)

    def test_roller_install_reopen_and_both_drivers(self):
        self.load(True)
        self.verify_both_drivers("ROLLER",14.,16.)

    def test_custom_picks_and_altered_dimensions(self):
        self.g["entsel"] = Mock(side_effect=[["34",[14.,0.,0.]],["3B",[5.,11.,0.]]])
        self.host.scene[4][1][0],self.host.scene[4][2][0] = -7.,13.
        self.cylinders["34/33"] = ["CYLINDER",[3.,0.,0.],[3.,0.,10.],10.]
        self.host.scene[3][1][1],self.host.scene[3][2][1] = 16.,20.
        self.verify_both_drivers("FLAT",11.,12.,"C3DCAMSET")

    def test_curve_certificates_cannot_be_inferred_from_identical_extents(self):
        self.cylinders.clear()
        self.rejected()
        self.load(True)
        self.cylinders.pop("3B/3A")
        self.rejected()

    def test_wrong_cam_axis_and_malformed_proof(self):
        for malformed in (None, [], [None], "UNPROVEN", ["CYLINDER",None,None,4.],
                          ["CYLINDER",[4.,0.,0.],[5.,0.,10.],10.],
                          ["CYLINDER",[4.,1.,0.],[4.,1.,10.],9.],
                          ["CYLINDER",[4.,0.,0.],[4.,0.,10.],12.]):
            self.cylinders["34/33"] = malformed
            self.rejected()
        self.cylinders["34/33"]="CI22_ERROR STAGE=CYLINDER_TOPOLOGY"
        self.assertIn("CYLINDER_TOPOLOGY",self.rejected())

    def test_insufficient_face_width_wrong_stop_or_extra_body(self):
        original=deepcopy(self.host.scene)
        for row,axis,coord,value in [(2,2,0,3.999),(3,1,0,9.),(2,1,2,10.),(3,1,1,18.1)]:
            bad = deepcopy(original)
            bad[row][axis][coord]=value
            self.host.scan.return_value=bad
            self.rejected()
        self.host.scan.return_value = original + [["9D",[30.,0.,0.],[52.,10.,10.]]]
        self.rejected()

    def test_selection_cancel_swapped_roles_and_duplicate_picks(self):
        for keys in (["34",None],["3B","34"],["34","34"]):
            self.g["entsel"]=Mock(side_effect=[[k,[0.,0.,0.]] if k else None for k in keys])
            self.rejected("C3DCAMSET")

    def test_undo_declined_and_changed_source_after_prompt(self):
        self.host.vars["UNDOCTL"]=61
        self.rejected()
        def change(_):
            self.cylinders["34/33"] = None
            return "End"
        self.host.ask.side_effect=change
        self.rejected()

    def test_builder_selects_correct_kind_and_never_zooms_after_native_failure(self):
        zoom = self.g["command-s"] = Mock()
        for choice,kind in [(None,"FLAT"), ("Roller","ROLLER")]:
            self.host.ask.return_value=choice
            self.assertIn("생성 완료",self.invoke("C3DCAMBUILD"))
            self.builder.assert_called_with(kind)
            zoom.assert_called_with("_.ZOOM","_Extents")
        zoom.reset_mock()
        self.builder.return_value="CI22_ERROR SAMPLE_MODEL_NOT_EMPTY"
        self.assertIn("SAMPLE_MODEL_NOT_EMPTY",self.invoke("C3DCAMBUILD"))
        zoom.assert_not_called()
        self.host.publish.assert_not_called()

    def test_builder_requires_model_tab_metric_and_correct_abi(self):
        self.host.vars.update(INSUNITS=1)
        self.assertIn("HOLD",self.invoke("C3DCAMBUILD"))
        self.host.vars.update(INSUNITS=4,TILEMODE=0)
        self.assertIn("HOLD",self.invoke("C3DCAMBUILD"))
        self.host.vars.update(TILEMODE=1)
        self.names.remove(Sym("C3D_CI22_CYLINDER_9"))
        self.assertIn("HOLD",self.invoke("C3DCAMBUILD"))
        self.builder.assert_not_called()
