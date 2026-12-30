"""Exercise C3DCHAINPREP in the assembled R9 core with AutoCAD calls stubbed."""
from copy import deepcopy
import re
from unittest import TestCase
from unittest.mock import patch

import test_push_prep
from lisp import Sym, TRUE, cons
from support import ROOT, chain_core
from test_push_prep import record
from build_chain import COLLISION_FUNCTIONS, JOG_FUNCTIONS, PRODUCT


def fixture():
    """Read the saved INSERTs and leaf handles without requiring a CAD library."""
    lines = (ROOT / "samples/C3DEX08_CHAIN.dxf").read_text(encoding="utf-8-sig").splitlines()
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


class ChainPrepTests(TestCase):
    def setUp(self):
        self.vm = chain_core()
        # Reuse the R8 memory host, overriding the input handshake, drawing
        # and three-root source. The R8 test fixture files stay unchanged.
        self.env = env = test_push_prep.PushPrepTests()
        self.addCleanup(env.doCleanups)
        env.vm = self.vm
        env.setUp()
        self.g, self.call, self.field, self.host = env.g, env.call, env.field, env.host
        env.entities, self.children, model = fixture()
        self.assertEqual(model, ["34", "3B", "42", "45"])
        self.assertEqual(self.children, {"C3DEX08_A": "33", "C3DEX08_B": "3A", "C3DEX08_C": "41"})
        self.host.selection = list(reversed(model))
        self.host.scene = ["OK", 0, ["42/41", [40., 0., 0.], [50., 10., 10.]],
                           ["34/33", [0., 0., 0.], [10., 10., 10.]],
                           ["45", [60., 0., 0.], [70., 10., 10.]],
                           ["3B/3A", [20., 0., 0.], [30., 10., 10.]]]
        self.host.scan.return_value = self.host.scene
        self.host.info.return_value = ["C3D_JOG_19", "ACAD2022", "L27-R9"]
        self.g.pop("c3d_jog_info_18")
        exports = {Sym(name) for name in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_19": self.host.info,
            "c3d-jb-symbol-type": lambda name: Sym("exrxsubr") if name in exports else None,
            "tblsearch": lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, self.children.get(name))],
        })

    def prep(self):
        self.host.output.clear()
        self.call("c:c3dchainprep")
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def hold(self):
        text = self.prep()
        self.assertTrue("HOLD" in text or "RECOVERY_BLOCKED" in text, text)
        self.assertNotIn("READY /", text)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.env.enable.assert_not_called()
        return text

    def test_three_world_sliders_real_capture_install_and_reopen(self):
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
        self.assertIn("READY / WORLD SLIDER x3", self.prep())
        self.assertEqual(actions, ["_BEGIN", "_END"])
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        self.assertEqual({x.args[0] for x in self.env.box.call_args_list}, {"34/33", "3B/3A", "42/41", "45"})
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
        for i, (joint, mate) in enumerate(zip(self.field(model, "JOINTS"), self.field(db, "MATES"), strict=True)):
            frame = self.field(mate, "FRAME2")
            self.assertEqual(self.field(frame, "ORIGIN"), [i * 20., 0., 0.])
            self.assertEqual(self.field(frame, "AXIS"), [1., 0., 0.])
            self.assertEqual(self.field(joint, "TYPE"), "SLIDER")
            self.assertEqual((self.field(joint, "A"), self.field(joint, "B")), ("WORLD", ids[i]))
            ref = self.call("c3d-g6-coordinate-ref", joint, "LINEAR")
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(binding, "COORDINATES")), 0.)
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["34", "3B", "42"])
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*c3d-ik-request*": record(part=ids[0]),
            "*ci-mode*": "On", "*ci-margin*": 0., "*ci-source*": scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        bodies, walls = self.call("c3d-r9-start")
        self.assertEqual(self.field(self.g["*r8-detail*"], "STATUS"), "READY")
        self.assertEqual([self.field(body, "PART") for body in bodies], ids)
        self.assertEqual([self.field(body, "OWNER") for body in bodies + walls], ["34", "3B", "42", "45"])
        self.assertEqual([self.field(body, "AXIS") for body in bodies], [[1., 0., 0.]] * 3)
        self.assertIn("기존 세션", self.prep())
        self.host.publish.assert_called_once()
        self.host.doc = "other"
        self.assertFalse(self.call("c3d-r8-enabled-p"))

    def test_wrong_product_or_busy_input_never_prompts(self):
        self.host.vars["UNDOCTL"] = 61
        for key, value in (("*c3d-jb-loaded-product*", "1.86.2-COLLISION-R8"),
                           ("*c3d-session*", TRUE), ("*c3d-jm-pending-close*", TRUE),
                           ("*c3d-g6b-context*", TRUE), ("dictsearch", lambda *_: TRUE)):
            with patch.dict(self.g, {key: value}):
                self.hold()
        self.host.info.return_value = ["C3D_JOG_18", "ACAD2022", "L27-R8"]
        self.hold()
        self.host.ask.assert_not_called()
        self.host.publish.assert_not_called()

    def test_bad_scene_rejected_before_undo_or_publish(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        for key, tag in (("34", cons(2, "C3DEX07_DRIVER")), ("3B", cons(8, "other")),
                         ("42", cons(10, [39., 0., 0.])), ("42", cons(41, 2.)),
                         ("42", cons(66, 1)), ("41", cons(0, "LINE")), ("45", cons(330, "other"))):
            with self.subTest(tag=tag), patch.dict(self.env.entities, {key: [tag, *self.env.entities[key]]}):
                self.hold()
        for count in (h.selection[1:], [*h.selection, "41"]):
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
        with patch.dict(self.children, {"C3DEX08_C": "3A"}):
            self.hold()
        self.env.box.side_effect = lambda path: "UNPROVEN" if path == "42/41" else "BOX"
        self.hold()
        h.ask.assert_not_called()
        h.undo.assert_not_called()
        h.publish.assert_not_called()

    def test_undo_prompt_handles_cancel_and_scene_change(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        self.assertIn("취소", self.hold())
        h.ask.return_value = "End"
        wrong = deepcopy(h.scene)
        wrong[4][1][0] += .5
        h.scan.side_effect = [h.scene, wrong]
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

    def test_incomplete_handle_coverage_cannot_enable_push(self):
        # The R8 host stub deliberately omits HANDLES from its fake ledger.
        self.assertIn("구동 등록", self.hold())
        self.env.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_interrupted_install_ends_owned_undo(self):
        def fail(_):
            self.env.begin_install()
            raise ValueError("FAILED_AFTER_BEGIN")
        self.env.install.side_effect = fail
        self.assertIn("RECOVERY_BLOCKED", self.hold())
        self.env.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
