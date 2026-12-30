"""Exercise C3DBRANCHPREP in the assembled R12 core with AutoCAD calls stubbed."""
from copy import deepcopy
from math import sqrt
import re
from unittest import TestCase
from unittest.mock import Mock, patch

import test_push_prep
from lisp import Sym, TRUE, cons
from support import ROOT, branch_core
from test_push_prep import record
from build_branch import COLLISION_FUNCTIONS, JOG_FUNCTIONS, PRODUCT


def fixture():
    """Read the saved INSERTs and leaf handles without requiring a CAD library."""
    lines = (ROOT / "samples/C3DEX11_BRANCH.dxf").read_text(encoding="utf-8-sig").splitlines()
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


class BranchPrepTests(TestCase):
    def setUp(self):
        self.vm = branch_core()
        # Reuse the R8 memory host with the new input and collision protocols.
        self.env = env = test_push_prep.PushPrepTests()
        self.addCleanup(env.doCleanups)
        env.vm = self.vm
        env.setUp()
        self.g, self.call, self.field, self.host = env.g, env.call, env.field, env.host
        env.entities, self.children, model = fixture()
        self.assertEqual(model, ["34", "3B", "42", "45"])
        self.assertEqual(self.children, {"C3DEX11_A": "33", "C3DEX11_B": "3A", "C3DEX11_C": "41"})
        self.host.selection = list(reversed(model))
        self.host.scene = ["OK", 0, ["42/41", [16., -9., 0.], [30., 4., 10.]],
                           ["3B/3A", [16., 6., 0.], [30., 19., 10.]],
                           ["45", [16., 22., 0.], [30., 26., 10.]],
                           ["34/33", [0., 0., 0.], [12., 10., 10.]]]
        n = 1./sqrt(5.)
        self.faces = {
            "3B/3A": ["RAMP", [-n, -2*n, 0.], [16., 13., 0.]],
            "42/41": [["RAMP", [-n, 2*n, 0.], [16., -3., 10.]]],
        }
        self.ramp = Mock(side_effect=self.faces.get)
        self.env.box.side_effect = lambda path: "BOX" if path in ("34/33", "45") else "UNPROVEN"
        self.host.scan.return_value = self.host.scene
        self.host.info.return_value = ["C3D_JOG_23", "ACAD2022", "L27-R12"]
        for name in ("c3d_jog_info_18", "c3d_ci22_scan_6", "c3d_ci22_box_6"):
            self.g.pop(name)
        exports = {Sym(name) for name in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_23": self.host.info,
            "c3d_ci22_box_7": env.box, "c3d_ci22_ramp_7": self.ramp,
            "c3d_ci22_scan_7": self.host.scan,
            "c3d-jb-symbol-type": lambda name: Sym("exrxsubr") if name in exports else None,
            "tblsearch": lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, self.children.get(name))],
        })

    def prep(self):
        self.host.output.clear()
        self.call("c:c3dbranchprep")
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def hold(self):
        text = self.prep()
        self.assertTrue("HOLD" in text or "RECOVERY_BLOCKED" in text, text)
        self.assertNotIn("READY /", text)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.env.enable.assert_not_called()
        return text

    def test_branch_sliders_real_capture_install_reopen_and_solve(self):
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

        self.host.vars["MILLISECS"] = 40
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
        self.assertIn("READY / WORLD SLIDER +X, +Y, +Y", self.prep())
        self.assertEqual(actions, ["_BEGIN", "_END"])
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.assertEqual({x.args[0] for x in self.env.box.call_args_list}, {"34/33", "45"})
        self.assertEqual({x.args[0] for x in self.ramp.call_args_list}, {"3B/3A", "42/41"})
        db = self.call("c3d-db")
        self.assertEqual(self.field(db, "SELECTED"), "PART_001")
        self.assertEqual(len(self.field(db, "MATES")), 3)
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        ids = ["PART_001", "PART_002", "PART_003"]
        self.assertEqual(self.field(binding, "HANDLES"),
                         [cons(part, h) for part, h in zip(ids, ["34", "3B", "42"], strict=True)])
        model = self.field(binding, "MODEL")
        self.assertFalse(self.field(model, "RELATIONS"))
        self.assertFalse(self.field(model, "FIXED"))
        axes = [[1., 0., 0.], [0., 1., 0.], [0., 1., 0.]]
        origins = [[0., 0., 0.], [16., 6., 0.], [16., -9., 0.]]
        for i, (joint, mate) in enumerate(zip(self.field(model, "JOINTS"), self.field(db, "MATES"), strict=True)):
            frame = self.field(mate, "FRAME2")
            self.assertEqual(self.field(frame, "ORIGIN"), origins[i])
            self.assertEqual(self.field(frame, "AXIS"), axes[i])
            self.assertEqual(self.field(joint, "TYPE"), "SLIDER")
            self.assertEqual((self.field(joint, "A"), self.field(joint, "B")), ("WORLD", ids[i]))
            ref = self.call("c3d-g6-coordinate-ref", joint, "LINEAR")
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(binding, "COORDINATES")), 0.)
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["34", "3B", "42"])
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*c3d-pv-last*": binding,
            "*c3d-ik-request*": record(part=ids[0]),
            "*ci-mode*": "On", "*ci-margin*": 0., "*ci-source*": scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        poses = self.field(binding, "POSES")

        self.call("c3d-r12-start")
        self.assertEqual(self.field(self.g["*r8-detail*"], "STATUS"), "READY")
        bodies, walls = self.g["*r12-branch*"]
        self.assertEqual([self.field(body, "PART") for body in bodies], ids)
        self.assertEqual([self.field(body, "OWNER") for body in walls], ["45"])
        self.assertEqual([self.field(body, "AXIS") for body in bodies], axes)
        slides = [self.call("c3d-r11-slide", body, poses) for body in bodies]
        limits = [self.call("c3d-r11-limits", body) for body in bodies]
        directions = [axes[0], axes[1], [0., -1., 0.]]
        for request, status, expected in ((9., "FREE", [9., 0., 0.]), (10., "CONTACT", [10., 0., 0.]),
                                          (14., "PUSH", [14., 2., 2.]), (18., "STOP", [16., 3., 3.])):
            result = self.call("c3d-r12-solve", slides, walls, axes, axes[0], request, 0., limits, None)
            self.assertEqual(self.field(result, "STATUS"), status)
            self.assertTrue(self.call("c3d-r12-valid-tree", result, slides, axes, axes[0], request, limits))
            if status in ("PUSH", "STOP"):
                self.assertEqual(self.field(result, "FANOUT"), 2)
                self.assertEqual(self.field(result, "DIRECTIONS"), directions)
            if status == "STOP":
                self.assertLess(self.field(result, "DISTANCES")[1], 3.)
            for actual, wanted in zip(self.field(result, "DISTANCES"), expected, strict=True):
                self.assertAlmostEqual(actual, wanted, delta=.001)
        # Withdraw the driver from the final allowed pose. Neither slope
        # should follow it back, even though both were in contact.
        parked = self.call("c3d-r11-advance", bodies, directions, self.field(result, "DISTANCES"))
        parked_poses = self.field(parked, "POSES")
        for body, target in zip(bodies, ([16., 0., 0.], [16., 9., 0.], [16., -12., 0.]), strict=True):
            position = self.field(self.call("c3d-r8-pose", body, parked_poses), "POSITION")
            for actual, wanted in zip(position, target, strict=True):
                self.assertAlmostEqual(actual, wanted, delta=.001)
        moved = [self.call("c3d-r11-slide", body, parked_poses) for body in bodies]
        retreat = self.call("c3d-r12-solve", moved, walls, axes, [-1., 0., 0.], 6., 0., limits, None)
        self.assertEqual(self.field(retreat, "STATUS"), "FREE")
        self.assertEqual(self.field(retreat, "DISTANCES"), [6., 0., 0.])
        self.assertIn("기존 세션", self.prep())
        self.host.publish.assert_called_once()
        self.host.doc = "other"
        self.assertFalse(self.call("c3d-r8-enabled-p"))

    def test_wrong_product_or_busy_input_never_prompts(self):
        self.host.vars["UNDOCTL"] = 61
        for key, value in (("*c3d-jb-loaded-product*", "1.86.2-COLLISION-R11"),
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
        for key, tag in (("34", cons(2, "C3DEX10_A")), ("3B", cons(8, "other")),
                         ("3B", cons(10, [16., 7., 0.])), ("42", cons(41, 2.)),
                         ("42", cons(66, 1)), ("3A", cons(0, "LINE")), ("45", cons(330, "other"))):
            with self.subTest(tag=tag), patch.dict(self.env.entities, {key: [tag, *self.env.entities[key]]}):
                self.hold()
        for count in (h.selection[1:], [*h.selection, "3A"]):
            with patch.object(h, "selection", count):
                self.hold()
        for index in range(2, 6):
            wrong = deepcopy(h.scene)
            wrong[index][2][0] -= .1
            h.scan.return_value = wrong
            self.hold()
        h.scan.return_value = ["OK", 1, *h.scene[2:]]
        self.hold()
        h.scan.return_value = h.scene
        with patch.dict(self.children, {"C3DEX11_B": "33"}):
            self.hold()
        for bad in ("34/33", "45"):
            self.env.box.side_effect = lambda path: "UNPROVEN" if path == bad else "BOX"
            self.assertIn(bad, self.hold())
        h.ask.assert_not_called()
        h.undo.assert_not_called()
        h.publish.assert_not_called()

    def test_same_box_with_bad_or_missing_inclination_cannot_publish(self):
        self.host.vars["UNDOCTL"] = 61
        for path in self.faces:
            good = self.faces[path]
            if len(good) == 1:
                good = good[0]
            _, normal, point = good
            for result in ("UNPROVEN", "CI22_ERROR", ["RAMP", normal],
                           ["RAMP", [-x for x in normal], point],
                           ["RAMP", [0., 1., 0.], point],
                           ["RAMP", normal, [point[0], point[1] + .01, point[2]]]):
                with self.subTest(path=path, result=result), patch.dict(self.faces, {path: result}):
                    message = self.hold()
                    self.assertIn(path, message)
                    if isinstance(result, str):
                        self.assertIn(result, message)
        self.host.ask.assert_not_called()
        self.host.publish.assert_not_called()

    def test_repeated_scan_accepts_other_points_on_the_same_face(self):
        first = self.call("c3d-brp-scene", "doc")
        self.assertTrue(first)
        self.faces["3B/3A"][2] = [30., 6., 10.]
        self.faces["42/41"][0][2] = [30., 4., 0.]
        self.assertEqual(self.call("c3d-brp-scene", "doc"), first)

    def test_remapped_insert_and_leaf_handles_follow_open_drawing(self):
        self.env.entities["A1"] = self.env.entities.pop("42")
        self.env.entities["98"] = self.env.entities.pop("41")
        self.children["C3DEX11_C"] = "98"
        self.host.selection = ["A1", "34", "45", "3B"]
        self.host.scene[2][0] = "A1/98"
        self.faces["A1/98"] = self.faces.pop("42/41")
        items, _, _ = self.call("c3d-brp-scene", "doc")
        self.assertEqual(items, ["34", "3B", "A1", "45"])
        self.assertEqual([x.args[0] for x in self.ramp.call_args_list], ["3B/3A", "A1/98"])

    def test_undo_prompt_handles_cancel_and_scene_change(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        self.assertIn("취소", self.hold())
        h.ask.return_value = "End"
        wrong = deepcopy(h.scene)
        wrong[4][1][0] += .5
        h.scan.side_effect = [h.scene, wrong]
        self.hold()
        # A change of inclination need not change the bounding boxes.
        h.scan.side_effect = None
        b, c = self.faces["3B/3A"], self.faces["42/41"]
        self.ramp.side_effect = [b, c, b, "UNPROVEN"]
        self.hold()
        h.undo.assert_not_called()
        h.publish.assert_not_called()
        self.assertEqual(h.vars["UNDOCTL"], 61)

    def test_third_mate_failure_never_publishes_a_partial_session(self):
        self.host.vars["UNDOCTL"] = 61
        self.host.ask.return_value = "End"
        with patch.dict(self.g, {"c3d-motion-block-reason": lambda e: "blocked" if e == "42" else None}):
            self.assertIn("blocked", self.hold())
        self.host.undo.assert_called_once_with("_.UNDO", "_END")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.host.publish.assert_not_called()
        self.env.install.assert_not_called()

    def test_plane_change_after_publication_prevents_binding(self):
        publish = self.host.publish.side_effect

        def change_face(*args):
            result = publish(*args)
            self.faces["42/41"] = "CI22_ERROR STAGE=RAMP_TOPOLOGY"
            return result

        self.host.publish.side_effect = change_face
        message = self.hold()
        self.assertIn("42/41", message)
        self.assertIn("RAMP_TOPOLOGY", message)
        self.assertIn("원본 예제 11", message)
        self.host.publish.assert_called_once()
        self.env.install.assert_not_called()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_incomplete_handle_coverage_cannot_enable_push(self):
        # The R8 host stub deliberately omits HANDLES from its fake ledger.
        self.assertIn("구동 등록", self.hold())
        self.env.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_activation_failure_restores_existing_document_settings(self):
        def install(packet):
            data = self.env.install_core(packet)
            data.extend(record(handles=[cons("PART_001", "34"), cons("PART_002", "3B"), cons("PART_003", "42")]))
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
