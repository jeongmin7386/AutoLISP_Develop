"""Exercise C3DROTARYPREP in the assembled R14 core with AutoCAD calls stubbed."""
from copy import deepcopy
from math import asin, atan, sqrt
import re
from unittest import TestCase
from unittest.mock import Mock, patch

import test_push_prep
from lisp import Sym, TRUE, cons
from support import ROOT, rotary_core
from test_push_prep import record
from build_rotary import COLLISION_FUNCTIONS, JOG_FUNCTIONS, PRODUCT


def fixture(filename="C3DEX13_ROTARY.dxf"):
    """Read the saved INSERTs and leaf handles without requiring a CAD library."""
    lines = (ROOT / "samples" / filename).read_text(encoding="utf-8-sig").splitlines()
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


class RotaryPrepTests(TestCase):
    def setUp(self):
        self.vm = rotary_core()
        # Reuse the R8 memory host with the new input and collision protocols.
        self.env = env = test_push_prep.PushPrepTests()
        self.addCleanup(env.doCleanups)
        env.vm = self.vm
        env.setUp()
        self.g, self.call, self.field, self.host = env.g, env.call, env.field, env.host
        env.entities, self.children, model = fixture()
        self.assertEqual(model, ["34", "3B", "3E"])
        self.assertEqual(self.children, {"C3DEX13_LEVER": "33", "C3DEX13_SLIDER": "3A"})
        self.host.selection = list(reversed(model))
        self.host.scene = ["OK", 0, ["3B/3A", [6., 8., 0.], [24., 14., 10.]],
                           ["3E", [6., 22., 0.], [24., 26., 10.]],
                           ["34/33", [-2., -2., 0.], [20., 2., 10.]]]
        self.boxes = dict.fromkeys(("34/33", "3B/3A", "3E"), "BOX")
        self.env.box.side_effect = lambda path: self.boxes.get(path, "UNPROVEN")
        self.lever = Mock(return_value="LEVER")
        self.host.scan.return_value = self.host.scene
        self.host.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        for name in ("c3d_jog_info_18", "c3d_ci22_scan_6", "c3d_ci22_box_6"):
            self.g.pop(name)
        exports = {Sym(name) for name in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_23": self.host.info,
            "c3d_ci22_box_8": env.box, "c3d_ci22_ramp_8": lambda _: "UNPROVEN",
            "c3d_ci22_lever_8": self.lever,
            "c3d_ci22_scan_8": self.host.scan,
            "c3d-jb-symbol-type": lambda name: Sym("exrxsubr") if name in exports else None,
            "tblsearch": lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, self.children.get(name))],
        })

    def prep(self):
        self.host.output.clear()
        self.call("c:c3drotaryprep")
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def hold(self):
        text = self.prep()
        self.assertTrue("HOLD" in text or "RECOVERY_BLOCKED" in text, text)
        self.assertNotIn("READY /", text)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.env.enable.assert_not_called()
        return text

    def use_typed_ledger(self, command_name):
        # Keep the real multi-component capture, typed Xrecord codec, Undo
        # boundary, install verification and CMOVE source readback.
        for name in ("c3d-g6l-read-core", "c3d-g6b-install-core", "c3d-g6b-install-close",
                     "c3d-g6b-install-verify", "c3d-r8-enable"):
            self.g.pop(name)
        get_entity = self.g["entget"]
        drawing = {"doc": [cons(5, "1F"), cons(330, "owner")]}
        records, actions = {}, []

        def command(cmd, op):
            self.assertEqual(cmd, "_.UNDO")
            self.assertTrue(self.g["*c3d-owned-undo*"])
            self.assertEqual(self.host.vars["CMDECHO"], 0)
            self.assertEqual(bool(self.host.vars["UNDOCTL"] & 8), op == "_END")
            self.host.vars["UNDOCTL"] ^= 8
            actions.append(op)

        def allocate(data):
            self.assertTrue(self.host.vars["UNDOCTL"] & 8)
            drawing["record"] = [cons(-1, "record"), *data]
            return "record"

        def attach(nod, name, entity):
            self.assertEqual((nod, name, entity), ("nod", "C3D_G6_LEGACY_V1", "record"))
            self.assertNotIn(name, records)
            drawing[entity].insert(1, cons(330, nod))
            records[name] = drawing[entity]
            return entity

        def publish(db, before, sync):
            self.g["*c3d-session*"] = record(db=db, history=[self.field(before, "DB")])
            return [TRUE]

        self.host.vars.update(MILLISECS=40, CMDACTIVE=32, CMDNAMES=command_name, UNDOCTL=61)
        self.host.ask.return_value = "End"
        self.host.publish.side_effect = publish
        self.g.update({
            "command-s": command, "entmakex": allocate, "dictadd": attach,
            "dictsearch": lambda _, key: records.get(key),
            "entget": lambda entity, *_: drawing[entity] if entity in drawing else get_entity(entity),
            "c3d-pd-block-tree": lambda name, _: [name],
            "c3d-sync-base-reason": lambda: None, "c3d-sync-scene-reason": lambda *_: None,
            "c3d-g6l-environment": lambda: ["doc"], "c3d-g6b-environment": lambda: ["doc"],
            "c3d-bi-available-p": lambda: None, "c3d-g6q-entity": lambda entity, _: entity,
            "substr": lambda s, i, n=None: s[i-1:][:n], "vl-symbol-name": str.upper,
            "wcmatch": lambda h, _: TRUE if re.search("[^0-9A-F]", h) else None,
        })
        return actions

    def test_world_pin_and_slider_real_capture_install_and_reopen(self):
        actions = self.use_typed_ledger("C3DROTARYPREP")
        self.assertIn("READY / WORLD PIN +Z, SLIDER +Y", self.prep())
        self.host.ask.assert_called_once()
        self.assertEqual(actions, ["_END", "_BEGIN", "_END"])
        self.assertEqual(self.field(self.g["*c3d-ue-last*"], "COMMAND"), "C3DROTARYPREP")
        self.assertEqual(self.field(self.g["*c3d-ue-last*"], "RESULT"), "IDLE_GROUP_ENDED")
        self.assertEqual(self.field(self.g["*c3d-ux-last*"], "COMMAND"), "C3DMATE")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.assertEqual({x.args[0] for x in self.env.box.call_args_list}, set(self.boxes))
        self.assertEqual({x.args for x in self.lever.call_args_list}, {("34/33", 0.)})
        db = self.call("c3d-db")
        self.assertEqual(self.field(db, "SELECTED"), "PART_001")
        self.assertEqual(len(self.field(db, "MATES")), 2)
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        ids = ["PART_001", "PART_002"]
        self.assertEqual(self.field(binding, "HANDLES"),
                         [cons(part, h) for part, h in zip(ids, ["34", "3B"], strict=True)])
        model = self.field(binding, "MODEL")
        self.assertFalse(self.field(model, "RELATIONS"))
        self.assertFalse(self.field(model, "FIXED"))
        axes = [[0., 0., 1.], [0., 1., 0.]]
        origins = [[0., 0., 0.], [6., 8., 0.]]
        refs = []
        for i, (joint, mate) in enumerate(zip(self.field(model, "JOINTS"), self.field(db, "MATES"), strict=True)):
            frame = self.field(mate, "FRAME2")
            self.assertEqual(self.field(frame, "ORIGIN"), origins[i])
            self.assertEqual(self.field(frame, "AXIS"), axes[i])
            self.assertEqual(self.field(joint, "ID"), f"MATE_{i+1:03}")
            self.assertEqual(self.field(joint, "TYPE"), ("PIN", "SLIDER")[i])
            self.assertEqual((self.field(joint, "A"), self.field(joint, "B")), ("WORLD", ids[i]))
            frame = self.field(joint, "FRAME")
            self.assertEqual(self.field(frame, "POINT-A"), origins[i])
            self.assertEqual(self.field(frame, "POINT-B"), [0., 0., 0.])
            for key in ("AXIS-A", "AXIS-B"):
                self.assertEqual(self.field(frame, key), axes[i])
            self.assertEqual(self.field(frame, "BASE-R"), self.call("c3d-g6-mat3-identity"))
            self.assertEqual(self.field(frame, "BASE-S"), 0.)
            ref = self.call("c3d-g6-coordinate-ref", joint, ("ANGLE", "LINEAR")[i])
            self.assertEqual(self.field(ref, "UNIT"), ("RADIAN", "DRAWING_LENGTH")[i])
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(binding, "COORDINATES")), 0.)
            refs.append(ref)
        # Exercise the saved joint frames at contact, maximum lift and reverse.
        order = self.field(self.call("c3d-g6af-span", model), "ORDER")
        rest = self.field(binding, "POSES")
        q = self.field(binding, "COORDINATES")
        for height in (8., 12., 16., 8., 2.):
            angle = asin(height / sqrt(404.)) - atan(.1) if height > 2. else 0.
            q = self.call("c3d-g6-coordinate-write", refs[0], angle, q)
            q = self.call("c3d-g6-coordinate-write", refs[1], height - 8., q)
            poses = self.field(self.call("c3d-g6-forest-poses", model, rest, q, order), "POSES")
            arm, slide = (self.call("c3d-g6-data-pose", key, poses) for key in ids)
            self.assertEqual(self.field(arm, "POSITION"), origins[0])
            self.assertEqual(self.field(slide, "POSITION"), [6., height, 0.])
            tip = self.call("c3d-g6-pose-to-world", arm, [20., 2., 0.])
            self.assertAlmostEqual(tip[1], height)
            self.assertAlmostEqual(tip[0], sqrt(404. - height**2))
        # Feed the real ledger and reopened bodies back to the CMOVE selector.
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["34", "3B"])
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*ci-mode*": "On", "*ci-margin*": 0.,
            "*ci-source*": scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        self.lever.side_effect = lambda path, angle, pivot: (
            ["PROFILE", [-2., -2., 0.], [20., 2., 10.]]
            if (path, angle, pivot) == ("34/33", 0., [0., 0., 0.]) else "UNPROVEN")
        for part, kind in zip(ids, ("LEVER", "SLIDER"), strict=True):
            self.g["*c3d-ik-request*"] = record(part=part)
            pair = self.call("c3d-r14-start")
            self.assertEqual(self.field(self.g["*r8-detail*"], "STATUS"), "READY")
            self.assertEqual(self.field(pair, "INPUT"), kind)
            self.assertEqual(self.field(pair, "ORIGINAL"), [0., 8.])
            self.assertEqual(self.field(pair, "PIN-REF"), refs[0])
            self.assertEqual(self.field(pair, "SLIDE-REF"), refs[1])
            self.assertEqual([self.field(self.field(pair, slot), "ID")
                              for slot in ("LEVER", "SLIDER", "STOP")], ["34/33", "3B/3A", "3E"])
        self.lever.assert_called_with("34/33", 0., [0., 0., 0.])
        upper = self.call("c3d-r14-solve", *self.field(pair, "ORIGINAL"), "LEVER", 1.)
        self.assertEqual(self.field(upper, "STATUS"), "STOP")
        self.assertAlmostEqual(self.field(upper, "Y"), 16., delta=.001)
        angle = self.field(upper, "ANGLE")
        self.assertAlmostEqual(angle, asin(16. / sqrt(404.)) - atan(.1), delta=.0001)
        lower = self.call("c3d-r14-solve", angle, self.field(upper, "Y"), "SLIDER", -15.)
        self.assertEqual(self.field(lower, "STATUS"), "LIMIT")
        self.assertEqual((self.field(lower, "ANGLE"), self.field(lower, "Y")), (0., 2.))
        self.assertIn("기존 세션", self.prep())
        self.host.publish.assert_called_once()
        self.host.doc = "other"
        self.assertFalse(self.call("c3d-r8-enabled-p"))

    def test_wrong_product_or_busy_input_never_prompts(self):
        self.host.vars["UNDOCTL"] = 61
        for active in (1, 2, 33):
            with patch.dict(self.host.vars, {"CMDACTIVE": active}):
                self.hold()
        for key, value in (("*c3d-jb-loaded-product*", "1.86.2-COLLISION-R13"),
                           ("*c3d-session*", TRUE), ("*c3d-jm-pending-close*", TRUE),
                           ("*c3d-g6b-context*", TRUE), ("dictsearch", lambda *_: TRUE)):
            with patch.dict(self.g, {key: value}):
                self.hold()
        self.host.info.return_value = ["C3D_JOG_22", "ACAD2022", "L27-R11"]
        self.hold()
        self.host.ask.assert_not_called()
        self.host.publish.assert_not_called()

    def test_bad_scene_rejected_before_undo_or_publish(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        for key, tag in (("34", cons(2, "C3DEX07_DRIVER")), ("3B", cons(8, "other")),
                         ("3B", cons(10, [6., 9., 0.])), ("3B", cons(41, 2.)),
                         ("3B", cons(66, 1)), ("3A", cons(0, "LINE")), ("3E", cons(330, "other"))):
            with self.subTest(tag=tag), patch.dict(self.env.entities, {key: [tag, *self.env.entities[key]]}):
                self.hold()
        for count in (h.selection[1:], [*h.selection, "3A"]):
            with patch.object(h, "selection", count):
                self.hold()
        for index in range(2, 5):
            wrong = deepcopy(h.scene)
            wrong[index][2][0] -= .1
            h.scan.return_value = wrong
            self.hold()
        h.scan.return_value = ["OK", 1, *h.scene[2:]]
        self.hold()
        h.scan.return_value = h.scene
        with patch.dict(self.children, {"C3DEX13_SLIDER": "33"}):
            self.hold()
        self.env.box.side_effect = lambda _: "UNPROVEN"
        self.hold()
        h.ask.assert_not_called()
        h.undo.assert_not_called()
        h.publish.assert_not_called()

    def test_each_solid_requires_a_positive_box_proof(self):
        self.host.vars["UNDOCTL"] = 61
        for path in self.boxes:
            for result in ("UNPROVEN", "CI22_ERROR"):
                with self.subTest(path=path, result=result), patch.dict(self.boxes, {path: result}):
                    message = self.hold()
                    self.assertIn(path, message)
                    self.assertIn(result, message)
        self.host.ask.assert_not_called()
        self.host.publish.assert_not_called()

    def test_lever_with_wrong_local_frame_cannot_publish_even_if_extents_match(self):
        self.host.vars["UNDOCTL"] = 61
        for result in ("UNPROVEN", "CI22_ERROR", "BOX", None):
            with self.subTest(result=result):
                self.lever.return_value = result
                self.assertIn("34/33", self.hold())
        self.host.ask.assert_not_called()
        self.host.publish.assert_not_called()

    def test_remapped_insert_and_leaf_handles_follow_open_drawing(self):
        self.env.entities["A1"] = self.env.entities.pop("34")
        self.env.entities["98"] = self.env.entities.pop("33")
        self.children["C3DEX13_LEVER"] = "98"
        self.host.selection = ["3B", "A1", "3E"]
        self.host.scene[4][0] = "A1/98"
        self.boxes["A1/98"] = self.boxes.pop("34/33")
        items, _, _ = self.call("c3d-rtp-scene", "doc")
        self.assertEqual(items, ["A1", "3B", "3E"])
        self.assertEqual([x.args[0] for x in self.env.box.call_args_list], ["A1/98", "3B/3A", "3E"])
        self.lever.assert_called_once_with("A1/98", 0.)

    def test_undo_prompt_handles_cancel_and_scene_change(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        self.assertIn("취소", self.hold())
        h.ask.return_value = "End"
        wrong = deepcopy(h.scene)
        wrong[4][1][0] += .5
        h.scan.side_effect = [h.scene, wrong]
        self.hold()
        # A changed solid may keep the same extents.
        h.scan.side_effect = None
        self.env.box.side_effect = ["BOX"] * 3 + ["UNPROVEN"]
        self.hold()
        h.undo.assert_not_called()
        h.publish.assert_not_called()
        self.assertEqual(h.vars["UNDOCTL"], 61)

    def test_second_mate_failure_never_publishes_a_partial_session(self):
        self.host.vars["UNDOCTL"] = 61
        self.host.ask.return_value = "End"
        with patch.dict(self.g, {"c3d-motion-block-reason": lambda e: "blocked" if e == "3B" else None}):
            self.assertIn("blocked", self.hold())
        self.host.undo.assert_called_once_with("_.UNDO", "_END")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.host.publish.assert_not_called()
        self.env.install.assert_not_called()

    def test_incomplete_handle_coverage_cannot_enable_push(self):
        # The R8 host stub deliberately omits HANDLES from its fake ledger.
        self.assertIn("구동 등록", self.hold())
        self.env.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_activation_failure_restores_existing_document_settings(self):
        def install(packet):
            data = self.env.install_core(packet)
            data.extend(record(handles=[cons("PART_001", "34"), cons("PART_002", "3B")]))
            return data

        def fail(_):
            self.g["*c3d-r8-doc*"] = "doc"
            return None

        self.g["*c3d-r8-doc*"] = "other"
        self.env.install.side_effect = install
        self.env.enable.side_effect = fail
        text = self.prep()
        self.assertIn("밀기 설정", text)
        self.assertNotIn("READY /", text)
        self.env.enable.assert_called_once_with(TRUE)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.])
        self.assertEqual(self.g["*c3d-r8-doc*"], "other")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_interrupted_install_ends_owned_undo(self):
        def fail(_):
            self.env.begin_install()
            raise ValueError("FAILED_AFTER_BEGIN")
        self.env.install.side_effect = fail
        self.assertIn("RECOVERY_BLOCKED", self.hold())
        self.env.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
