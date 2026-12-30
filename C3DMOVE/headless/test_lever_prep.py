"""Exercise C3DLEVERPREP and C3DLEVERSET in the assembled R16 core with AutoCAD calls stubbed."""
from copy import deepcopy
from math import radians
from unittest import TestCase
from unittest.mock import Mock, patch

import test_push_prep
import test_rotary_prep
from lisp import Sym, TRUE, cons
from support import ROOT, lever_core
from test_push_prep import record
from build_lever import COLLISION_FUNCTIONS, JOG_FUNCTIONS, PRODUCT


HANDLES = ["34", "3B", "42"]
PATHS = ["34/33", "3B/3A", "42/41", "45"]
IDS = [f"PART_{i:03}" for i in range(1, 4)]


def fixture():
    """Read the saved INSERTs and leaf handles without requiring a CAD library."""
    lines = (ROOT / "samples/C3DEX15_LEVER.dxf").read_text(encoding="utf-8-sig").splitlines()
    rows = []
    for code, value in zip(lines[::2], lines[1::2], strict=True):
        code = int(code)
        if code == 0:
            rows.append({})
        if rows:
            rows[-1].setdefault(code, value)
    entities, children, model = {}, {}, []
    block = None
    for row in rows:
        kind = row[0]
        if kind == "BLOCK":
            block = row[2]
        elif kind == "ENDBLK":
            block = None
        elif kind in ("INSERT", "3DSOLID"):
            handle = row[5]
            tags = [cons(0, kind), cons(8, row[8])]
            if kind == "INSERT":
                tags += [cons(2, row[2]), cons(10, [float(row[k]) for k in (10, 20, 30)])]
            entities[handle] = tags
            if block:
                children[block] = handle
            else:
                model.append(handle)
    return entities, children, model


class LeverPrepTests(TestCase):
    def setUp(self):
        self.vm = lever_core()
        # Reuse the R8 memory host with the new input and collision protocols.
        self.env = env = test_push_prep.PushPrepTests()
        self.addCleanup(env.doCleanups)
        env.vm = self.vm
        env.setUp()
        self.g, self.call, self.field, self.host = env.g, env.call, env.field, env.host
        env.entities, self.children, model = fixture()
        self.assertEqual(model, [*HANDLES, "45"])
        self.assertEqual(self.children, {"C3DEX15_A": "33", "C3DEX15_B": "3A", "C3DEX15_C": "41"})
        self.origins = [[0., 0., 0.], [8., 10., 0.], [16., 20., 0.]]
        self.host.selection = list(reversed(model))
        self.host.scene = ["OK", 0,
                           ["45", [35., 30., 0.], [43., 34., 10.]],
                           ["3B/3A", [6., 8., 0.], [32., 12., 10.]],
                           ["42/41", [14., 18., 0.], [40., 22., 10.]],
                           ["34/33", [-2., -2., 0.], [24., 2., 10.]]]
        self.boxes = {"45": "BOX"}
        env.box.side_effect = lambda path: self.boxes.get(path, "UNPROVEN")
        self.arms = {path: ["PROFILE", [-2., -2., 0.], [24., 2., 10.]] for path in PATHS[:3]}
        self.arms["3B/3A"] = [self.arms["3B/3A"]]
        self.lever = Mock(side_effect=self.check_arm)
        self.pick = Mock()
        self.host.scan.return_value = self.host.scene
        self.host.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        for name in ("c3d_jog_info_18", "c3d_ci22_scan_6", "c3d_ci22_box_6"):
            self.g.pop(name)
        exports = {Sym(name) for name in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_23": self.host.info,
            "c3d_ci22_box_8": env.box, "c3d_ci22_ramp_8": lambda _: "UNPROVEN",
            "c3d_ci22_lever_8": self.lever, "c3d_ci22_scan_8": self.host.scan,
            "c3d-jb-symbol-type": lambda name: Sym("exrxsubr") if name in exports else None,
            "tblsearch": lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, self.children.get(name))],
            "entsel": self.pick,
        })

    def check_arm(self, path, angle, pivot):
        if path in self.arms and angle == 0. and pivot == self.origins[HANDLES.index(path.split("/")[0])]:
            return self.arms[path]
        return "UNPROVEN"

    def command(self, picks=None):
        self.host.output.clear()
        if picks is None:
            self.call("c:c3dleverprep")
        else:
            self.pick.side_effect = [[p, [17., -83., 2.]] if p else None for p in picks]
            self.call("c:c3dleverset")
        self.assertFalse(self.g.get("*c3d-lvp-picks*"))
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def reject(self, picks=None):
        message = self.command(picks)
        self.assertIn("HOLD", message)
        self.assertNotIn("READY /", message)
        self.host.publish.assert_not_called()
        self.host.undo.assert_not_called()
        self.env.install.assert_not_called()
        self.env.enable.assert_not_called()
        self.assertEqual(self.g["*c3d-ci-setting*"], ["doc", "Frame", 0.])
        return message

    def check_setup(self, command, binding):
        self.assertIn(f"[{command}] READY", "".join(self.host.output))
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.assertEqual(self.field(self.call("c3d-db"), "SELECTED"), "PART_001")
        self.assertEqual(self.field(binding, "HANDLES"),
                         [cons(part, h) for part, h in zip(IDS, HANDLES, strict=True)])
        model = self.field(binding, "MODEL")
        self.assertFalse(self.field(model, "FIXED"))
        self.assertFalse(self.field(model, "RELATIONS"))
        joints = self.field(model, "JOINTS")
        self.assertEqual(len(joints), 3)
        for i, joint in enumerate(joints):
            self.assertEqual(self.field(joint, "ID"), f"MATE_{i+1:03}")
            self.assertEqual(self.field(joint, "TYPE"), "PIN")
            self.assertEqual((self.field(joint, "A"), self.field(joint, "B")), ("WORLD", IDS[i]))
            frame = self.field(joint, "FRAME")
            self.assertEqual(self.field(frame, "POINT-A"), self.origins[i])
            self.assertEqual(self.field(frame, "POINT-B"), [0., 0., 0.])
            for key in ("AXIS-A", "AXIS-B"):
                self.assertEqual(self.field(frame, key), [0., 0., 1.])
            self.assertEqual(self.field(frame, "BASE-R"), self.call("c3d-g6-mat3-identity"))
            self.assertEqual(self.field(frame, "BASE-S"), 0.)
            ref = self.call("c3d-g6-coordinate-ref", joint, "ANGLE")
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(binding, "COORDINATES")), 0.)
        self.assertEqual({x.args[0] for x in self.env.box.call_args_list}, set(self.boxes))
        self.assertEqual({x.args[0] for x in self.lever.call_args_list}, set(self.arms))

    def test_example_real_capture_install_readback_and_activation(self):
        actions = test_rotary_prep.RotaryPrepTests.use_typed_ledger(self, "C3DLEVERPREP")
        self.assertIn("READY /", self.command())
        self.pick.assert_not_called()
        self.host.ask.assert_called_once()
        self.assertEqual(actions, ["_END", "_BEGIN", "_END"])
        self.assertEqual(self.field(self.g["*c3d-ue-last*"], "COMMAND"), "C3DLEVERPREP")
        self.assertEqual(self.field(self.g["*c3d-ux-last*"], "COMMAND"), "C3DMATE")
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        self.check_setup("C3DLEVERPREP", binding)
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", HANDLES)
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*ci-mode*": "On", "*ci-margin*": 0.,
            "*ci-source*": scene, "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        for i, part in enumerate(IDS):
            self.g["*c3d-ik-request*"] = record(part=part)
            group = self.call("c3d-r16-start")
            self.assertEqual(self.field(self.g["*r8-detail*"], "STATUS"), "READY")
            self.assertEqual(self.field(group, "INPUT"), "ABC"[i])
            self.assertEqual(self.field(group, "ORIGINAL"), [0., 0., 0.])
            self.assertEqual(self.field(group, "ORIGINS"), self.origins)
            self.assertEqual([self.field(b, "ID") for b in self.field(group, "ALL")], PATHS)
            layout = self.field(group, "LAYOUT")
            self.assertEqual(self.field(layout, "PROFILE"), [24., 2., 24., 2., 24., 2., 8., 10., 8., 10., 10.])
        profile = self.field(layout, "PROFILE")

        def assert_angles(values, expected):
            for value, angle in zip(values, expected, strict=True):
                self.assertAlmostEqual(value, radians(angle), delta=1.e-7)

        # Compare the assembled model's motion to the OpenCascade contact poses.
        maximum = (29.68645323, 26.27144691, 19.76999602)
        assert_angles(self.field(layout, "UPPER"), maximum)
        wall = self.call("c3d-r16-solve", profile, self.field(group, "ORIGINAL"), 0, 1.)
        self.assertEqual(self.field(wall, "STATUS"), "STOP")
        assert_angles(self.field(wall, "VALUES"), maximum)
        reverse = self.call("c3d-r16-solve", profile, self.field(wall, "VALUES"), 2, -1.)
        self.assertEqual(self.field(reverse, "STATUS"), "LIMIT")
        assert_angles(self.field(reverse, "VALUES"), (23.45152224, 14.63762105, 0.))
        middle = self.call("c3d-r16-solve", profile, self.field(reverse, "VALUES"), 1, -1.)
        self.assertEqual(self.field(middle, "STATUS"), "LIMIT")
        assert_angles(self.field(middle, "VALUES"), (14.63762105, 0., 0.))
        self.assertIn("기존 세션", self.command([]))
        self.pick.assert_not_called()
        self.host.publish.assert_called_once()
        self.host.doc = "other"
        self.assertFalse(self.call("c3d-r8-enabled-p"))

    def test_custom_ordered_picks_translate_all_origins_and_ignore_names_and_layers(self):
        def moved(point):
            return [x + offset for x, offset in zip(point, (17., -3., 2.), strict=True)]

        self.origins = [moved(p) for p in self.origins]
        for _, lo, hi in self.host.scene[2:]:
            lo[:], hi[:] = moved(lo), moved(hi)
        for i, (handle, base) in enumerate(zip(HANDLES, self.origins, strict=True)):
            name = f"부품{i}"
            self.children[name] = PATHS[i].split("/")[1]
            self.env.entities[handle] = [cons(0, "INSERT"), cons(8, "0"), cons(2, name), cons(10, base)]
        self.env.entities["45"] = [cons(0, "3DSOLID"), cons(8, "0")]
        self.reject()
        self.g.pop("c3d-r8-enable")

        def install(packet):
            data = self.env.install_core(packet)
            data.extend(record(handles=[cons(part, h) for part, h in zip(IDS, HANDLES, strict=True)]))
            return data

        self.env.install.side_effect = install
        self.assertIn("READY /", self.command(HANDLES))
        self.assertEqual(self.pick.call_count, 3)
        for role, pick in zip("ABC", self.pick.call_args_list, strict=True):
            self.assertIn(role, pick.args[0])
        self.host.ask.assert_not_called()
        self.check_setup("C3DLEVERSET", self.env.store)

    def test_three_refs_to_one_block_remain_distinct_through_the_native_layout(self):
        self.host.vars["UNDOCTL"] = 61
        self.children["COMMON"] = "33"
        for handle, origin in zip(HANDLES, self.origins, strict=True):
            self.env.entities[handle] = [cons(0, "INSERT"), cons(8, "0"), cons(2, "COMMON"), cons(10, origin)]
        for row in self.host.scene[2:]:
            if row[0] in self.arms:
                path = row[0].split("/")[0] + "/33"
                self.arms[path] = self.arms.pop(row[0])
                row[0] = path
        # A cancelled Undo prompt follows a complete, valid scene read.
        self.assertIn("취소", self.reject(HANDLES))
        self.host.ask.assert_called_once()
        self.assertEqual({call.args[0] for call in self.lever.call_args_list}, {"34/33", "3B/33", "42/33"})

    def test_bad_assembly_and_busy_host_never_prompt_or_publish(self):
        self.host.vars["UNDOCTL"] = 61
        for key in ("*c3d-session*", "*c3d-jm-pending-close*", "*c3d-sync*"):
            with patch.dict(self.g, {key: TRUE}):
                self.reject([])
        for key, value in (("INSUNITS", 1), ("CMDACTIVE", 1), ("TILEMODE", 0)):
            with patch.dict(self.host.vars, {key: value}):
                self.reject([])
        for items in (HANDLES, [*HANDLES, "45", "33"]):
            with patch.object(self.host, "selection", items):
                self.reject([])
        for key, tag in (("34", cons(41, 2.)), ("3B", cons(50, .5)), ("42", cons(66, 1)),
                         ("42", cons(210, [0., 1., 0.])), ("41", cons(0, "LINE")),
                         ("45", cons(0, "INSERT")), ("45", cons(330, "other"))):
            with patch.dict(self.env.entities, {key: [tag, *self.env.entities[key]]}):
                self.reject()
                self.reject([])
        self.pick.assert_not_called()
        self.host.ask.assert_not_called()

    def test_cancel_duplicate_wrong_order_or_fixed_pick_never_registers(self):
        self.host.vars["UNDOCTL"] = 61
        for picks in ([None], ["34", None], ["34", "3B", None], ["34", "3B", "3B"],
                      ["34", "3B", "45"], ["3B", "34", "42"], ["34", "42", "3B"],
                      list(reversed(HANDLES))):
            with self.subTest(picks=picks):
                self.reject(picks)
        self.host.ask.assert_not_called()

    def test_every_leaf_and_entire_layout_must_be_proven_before_undo(self):
        self.host.vars["UNDOCTL"] = 61
        for mapping in (self.boxes, self.arms):
            for key in mapping:
                with patch.dict(mapping, {key: "UNPROVEN"}):
                    self.reject()
                    self.reject(HANDLES)
        for key in self.children:
            with patch.dict(self.children, {key: "33" if key != "C3DEX15_A" else "3A"}):
                self.reject()
        with patch.dict(self.g, {"c3d-r16-layout": lambda *_: None}):
            self.reject()
            self.reject(HANDLES)
        self.host.ask.assert_not_called()

    def test_custom_home_y_order_matches_runtime_before_native_scan(self):
        self.host.vars["UNDOCTL"] = 61
        for handle, boundary in (("34", 10.), ("3B", 20.)):
            for y in (boundary, boundary + 1.):
                pos = self.origins[HANDLES.index(handle)].copy()
                pos[1] = y
                with patch.dict(self.env.entities, {handle: [cons(10, pos), *self.env.entities[handle]]}):
                    self.assertIn("Y 좌표", self.reject(HANDLES))
        self.host.scan.assert_not_called()
        self.host.ask.assert_not_called()

    def test_custom_undo_cancel_and_changed_geometry_fail_closed(self):
        self.host.vars["UNDOCTL"] = 61
        self.assertIn("취소", self.reject(HANDLES))
        self.host.ask.return_value = "End"
        wrong = deepcopy(self.host.scene)
        wrong[3][1][1] -= .1
        self.host.scan.side_effect = [self.host.scene, wrong]
        self.reject(HANDLES)
        self.assertEqual(self.host.vars["UNDOCTL"], 61)

    def test_third_joint_rejection_does_not_publish_first_two(self):
        with patch.dict(self.g, {"c3d-motion-block-reason": lambda e: "blocked" if e == "42" else None}):
            self.assertIn("blocked", self.reject())
        self.env.install.assert_not_called()

    def test_interrupted_install_ends_owned_undo_without_enabling_push(self):
        def fail(_):
            self.env.begin_install()
            raise ValueError("FAILED_AFTER_BEGIN")

        self.env.install.side_effect = fail
        self.assertIn("RECOVERY_BLOCKED", self.command())
        self.env.close.assert_called_once()
        self.env.enable.assert_not_called()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.])
