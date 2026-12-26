"""R8 example 07 registration, actual two-seed capture and guarded installation."""
from copy import deepcopy
import re
from unittest import TestCase
from unittest.mock import Mock, patch

import test_move_prep
from lisp import Runtime, Sym, TRUE, cons, truth
from build_push import COLLISION_FUNCTIONS, CORE, JOG_FUNCTIONS, PRODUCT, render_push


def record(**fields):
    return [cons(Sym(k), v) for k, v in fields.items()]


class PushPrepTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vm = Runtime(render_push()[CORE])

    def setUp(self):
        # Reuse the existing AutoCAD selection, undo, publication and input stubs.
        host = self.host = test_move_prep.MovePrepTests()
        self.addCleanup(host.doCleanups)
        with patch.object(test_move_prep, "orbit_core", return_value=self.vm):
            host.setUp()
        self.g, self.call = host.g, host.call
        origin = cons(10, [0., 0., 0.])
        self.entities = {
            "34": [cons(0, "INSERT"), cons(2, "C3DEX07_DRIVER"), cons(8, "C3D_MOVE"), origin],
            "3B": [cons(0, "INSERT"), cons(2, "C3DEX07_FOLLOWER"), cons(8, "C3D_FOLLOW"),
                   cons(10, [20., 0., 0.])],
            "3E": [cons(0, "3DSOLID"), cons(8, "C3D_STOP")],
            "33": [cons(0, "3DSOLID")], "3A": [cons(0, "3DSOLID")],
        }
        host.selection = ["3E", "3B", "34"]
        host.scene = ["OK", 0, ["3B/3A", [20., 0., 0.], [30., 10., 10.]],
                      ["34/33", [0., 0., 0.], [10., 10., 10.]],
                      ["3E", [40., 0., 0.], [50., 10., 10.]]]
        host.scan.return_value = host.scene
        host.info.return_value = ["C3D_JOG_18", "ACAD2022", "L27-R8"]
        self.g.pop("c3d_jog_info_17", None)
        self.g.pop("c3d_ci22_scan_5", None)
        exports = {Sym(name) for name in JOG_FUNCTIONS | COLLISION_FUNCTIONS}
        self.box = Mock(return_value="BOX")
        self.enable = Mock(return_value=TRUE)
        self.store = None
        self.install = Mock(side_effect=self.install_core)
        self.close = Mock(side_effect=self.install_close)
        self.read = Mock(side_effect=self.read_source)
        self.g.update({
            "*c3d-jb-loaded-product*": PRODUCT, "c3d_jog_info_18": host.info, "c3d_ci22_scan_6": host.scan,
            "c3d-jb-symbol-type": lambda name: Sym("exrxsubr") if name in exports else None,
            "c3d_ci22_box_6": self.box, "c3d-r8-enable": self.enable,
            "entget": lambda e: [*self.entities.get(e, []), cons(5, e), cons(330, "owner")],
            "tblsearch": lambda _, name: [origin, cons(-2, "33" if name == "C3DEX07_DRIVER" else "3A")],
            "vl-remove-if-not": lambda fn, items: [x for x in items or [] if truth(self.vm._apply(fn, [x]))] or None,
            "vl-remove-if": lambda fn, items: [x for x in items or [] if not truth(self.vm._apply(fn, [x]))] or None,
            "dictsearch": lambda _, name: self.store if name == "C3D_G6_LEGACY_V1" else None,
            "c3d-g6l-read-core": self.read, "c3d-g6b-install-core": self.install,
            "c3d-g6b-install-close": self.close, "c3d-g6b-install-block": lambda: TRUE,
            "c3d-g6b-install-verify": lambda: TRUE,
        })

    def field(self, obj, key):
        return self.call("c3d-get", Sym(key), obj)

    def read_source(self):
        db = self.call("c3d-db")
        snaps = [cons(self.field(p, "ID"), self.call("c3d-data-transform",
                 self.call("entget", self.field(p, "ENAME")))) for p in self.field(db, "PARTS")]
        return record(db=db, snapshots=snaps)

    def begin_install(self):
        self.assertFalse(self.host.vars["UNDOCTL"] & 8)
        self.vm._set(Sym("*g6b-install-begin*"), TRUE)
        self.host.vars["UNDOCTL"] |= 8

    def install_core(self, capture):
        self.begin_install()
        packet = self.field(capture, "PACKET")
        self.store = record(model=self.field(packet, "MODEL"), coordinates=self.field(packet, "COORDINATES"))
        return self.store

    def install_close(self):
        self.assertTrue(self.host.vars["UNDOCTL"] & 8)
        self.host.vars["UNDOCTL"] &= ~8
        return [TRUE]

    def prepare(self):
        self.host.output.clear()
        self.call("c:c3dpushprep")
        self.host.move.assert_not_called()
        return "".join(self.host.output)

    def rejected(self):
        text = self.prepare()
        self.assertNotIn("READY /", text)
        self.assertTrue("HOLD" in text or "RECOVERY_BLOCKED" in text, text)
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.enable.assert_not_called()
        return text

    def test_abi18_handshake_and_pending_input_ownership(self):
        check = self.call("c3d-jb-check")
        self.assertEqual(self.field(check, "STATUS"), "READY")
        self.assertEqual(self.field(check, "INFO"), ["C3D_JOG_18", "ACAD2022", "L27-R8"])
        end = self.g["c3d_jog_end_18"] = Mock(return_value=["CLOSED", "sample"])
        self.call("c3d-jm-own-input", "sample", "doc")
        pending = self.g["*c3d-jm-pending-close*"]
        self.assertEqual(self.field(pending, "END-FUNCTION"), Sym("C3D_JOG_END_18"))
        self.rejected()
        end.assert_not_called()
        self.assertEqual(self.call("c3d-jm-input-ready"), [TRUE])
        end.assert_called_once_with("sample")
        self.assertFalse(self.call("c3d-jm-pending-p"))

    def test_two_independent_world_sliders_in_one_publish_and_one_binding(self):
        self.assertIn("READY / WORLD SLIDER x2", self.prepare())
        self.host.publish.assert_called_once()
        self.install.assert_called_once()
        self.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.call("c3d-ci-setting"), ["On", 0.0])
        self.enable.assert_called_once_with(TRUE)
        self.assertEqual({c.args[0] for c in self.box.call_args_list}, {"34/33", "3B/3A", "3E"})
        db = self.call("c3d-db")
        self.assertEqual(self.field(db, "SELECTED"), "PART_001")
        self.assertEqual([self.field(p, "HANDLE") for p in self.field(db, "PARTS")], ["34", "3B"])
        mates = self.field(db, "MATES")
        self.assertEqual(len(mates), 2)
        packet = self.field(self.install.call_args.args[0], "PACKET")
        self.assertEqual(self.field(packet, "ROUTE"), "G4_FOREST")
        self.assertEqual(self.field(packet, "SEED"), ["PART_001", "PART_002"])
        self.assertIsNone(self.field(packet, "OUTSIDE-PARTS"))
        model = self.field(self.store, "MODEL")
        self.assertFalse(self.field(model, "RELATIONS"))
        self.assertFalse(self.field(model, "FIXED"))
        joints = self.field(model, "JOINTS")
        self.assertEqual(len(joints), 2)
        for i, (mate, joint) in enumerate(zip(mates, joints)):
            frame = self.field(mate, "FRAME2")
            self.assertEqual(self.field(frame, "ORIGIN"), [i * 20., 0., 0.])
            self.assertEqual(self.field(frame, "AXIS"), [1., 0., 0.])
            self.assertEqual(self.field(joint, "TYPE"), "SLIDER")
            self.assertEqual(self.field(joint, "A"), "WORLD")
            self.assertEqual(self.field(joint, "B"), f"PART_{i+1:03d}")
            ref = self.call("c3d-g6-coordinate-ref", joint, "LINEAR")
            self.assertEqual(self.call("c3d-g6-coordinate-value", ref, self.field(self.store, "COORDINATES")), 0.)
        self.assertIn("기존 세션", self.prepare())
        self.host.publish.assert_called_once()
        self.install.assert_called_once()
        self.enable.assert_called_once()

    def test_open_group_requires_end_and_unchanged_drawing(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        for answer in (None, "Cancel"):
            h.ask.return_value = answer
            self.assertIn("취소", self.rejected())
            self.assertEqual(h.vars["UNDOCTL"], 61)
        h.ask.return_value = "End"
        wrong = deepcopy(h.scene)
        wrong[-1][2][0] += 1.
        h.scan.side_effect = [h.scene, wrong]
        self.rejected()
        h.scan.side_effect = None
        h.undo.assert_not_called()
        h.publish.assert_not_called()
        self.assertIn("READY /", self.prepare())
        h.undo.assert_called_once_with("_.UNDO", "_END")
        self.assertEqual(h.vars["UNDOCTL"], 53)
        self.assertEqual(h.vars["CMDECHO"], 1)

    def test_real_capture_install_and_record_readback_in_memory(self):
        # Use the actual capture/read/install/close/verify path. Represent the
        # DWG dictionary in memory and substitute strings for native ENAMEs.
        for name in ("c3d-g6l-read-core", "c3d-g6b-install-core", "c3d-g6b-install-close",
                     "c3d-g6b-install-verify", "c3d-r8-enable"):
            self.g.pop(name)
        get_entity = self.g["entget"]
        drawing = {"doc": [cons(5, "1F"), cons(330, "owner")]}
        records = {}
        actions = []

        def command(cmd, op):
            self.assertEqual(cmd, "_.UNDO")
            self.assertTrue(self.g["*c3d-owned-undo*"])
            self.assertEqual(self.host.vars["CMDECHO"], 0)
            if op == "_BEGIN":
                self.assertFalse(self.host.vars["UNDOCTL"] & 8)
                self.host.vars["UNDOCTL"] |= 8
            else:
                self.assertEqual(op, "_END")
                self.assertTrue(self.host.vars["UNDOCTL"] & 8)
                self.host.vars["UNDOCTL"] &= ~8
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
        self.g.update({
            "c3d-mate-publish": publish,
            "command-s": command, "entmakex": allocate, "dictadd": attach,
            "dictsearch": lambda _, key: records.get(key),
            "entget": lambda entity, *_: drawing[entity] if entity in drawing else get_entity(entity),
            "c3d-pd-block-tree": lambda name, _: [name],
            "c3d-sync-base-reason": lambda: None, "c3d-sync-scene-reason": lambda *_: None,
            "c3d-g6l-environment": lambda: ["doc"], "c3d-g6b-environment": lambda: ["doc"],
            "c3d-bi-available-p": lambda: None,
            "c3d-g6q-entity": lambda entity, _: entity,
            "substr": lambda s, i, n=None: s[i-1:][:n],
            "vl-symbol-name": str.upper,
            "wcmatch": lambda handle, _: TRUE if re.search("[^0-9A-F]", handle) else None,
        })
        self.assertIn("READY / WORLD SLIDER x2", self.prepare())
        self.assertEqual(actions, ["_BEGIN", "_END"])
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.host.vars["CMDECHO"], 1)
        binding = self.field(self.call("c3d-g6u-source"), "RECORD")
        self.assertEqual(self.field(binding, "HANDLES"), [cons("PART_001", "34"), cons("PART_002", "3B")])
        self.assertTrue(self.call("c3d-r8-enabled-p"))
        source = self.call("c3d-g6l-read-core")
        scene = self.call("c3d-ci22-capture", ["34", "3B"])
        self.g.update({
            "*sm-g6-state*": record(last=binding), "*c3d-ik-request*": record(part="PART_001"),
            "*ci-mode*": "On", "*ci-margin*": 0., "*ci-source*": scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, self.field(source, "BODIES")),
        })
        driver, follower, walls = self.call("c3d-r8-start")
        self.assertEqual([self.field(body, "OWNER") for body in (driver, follower, *walls)], ["34", "3B", "3E"])
        self.assertEqual(self.field(driver, "AXIS"), [1., 0., 0.])
        self.assertEqual(self.field(follower, "AXIS"), [1., 0., 0.])
        self.host.doc = "other"
        self.assertFalse(self.call("c3d-r8-enabled-p"))

    def test_wrong_or_contaminated_fixture_rejected_before_prompt(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        for key, tag in (("34", cons(2, "C3DEX01_SLIDER")), ("3B", cons(8, "C3D_MOVE")),
                         ("3B", cons(10, [19., 0., 0.])), ("34", cons(41, 2.)),
                         ("3B", cons(50, 1.)), ("3B", cons(66, 1)), ("3A", cons(0, "LINE")),
                         ("3E", cons(8, "other")), ("3E", cons(330, "other"))):
            with self.subTest(tag=tag), patch.dict(self.entities, {key: [tag, *self.entities[key]]}):
                self.rejected()
        with patch.object(h, "selection", [*h.selection, "3A"]):
            self.rejected()
        for index in (2, 3, 4):
            wrong = deepcopy(h.scene)
            wrong[index][2][0] -= .1
            h.scan.return_value = wrong
            self.rejected()
        for scene in (["OK", 1, *h.scene[2:]], h.scene[:-1], [*h.scene, ["99", [0.]*3, [10.]*3]]):
            h.scan.return_value = scene
            self.rejected()
        h.scan.return_value = h.scene
        for answer in ("UNPROVEN", "CI22_ERROR"):
            self.box.return_value = answer
            self.rejected()
        h.ask.assert_not_called()
        h.undo.assert_not_called()
        h.publish.assert_not_called()

    def test_no_preparation_with_existing_session_wrong_product_or_busy_input(self):
        h = self.host
        h.vars["UNDOCTL"] = 61
        with patch.dict(h.vars, {"INSUNITS": 0}):
            self.rejected()
        for key, value in (("*c3d-jb-loaded-product*", "1.86.2-COLLISION-R7"),
                           ("*c3d-session*", TRUE), ("*c3d-sync*", TRUE), ("*c3d-g6b-context*", TRUE),
                           ("*c3d-jm-pending-close*", TRUE), ("*c3d-owned-undo*", TRUE),
                           ("dictsearch", lambda *_: TRUE), ("c3d-sync-reactor-live-p", lambda: None)):
            with patch.dict(self.g, {key: value}):
                self.rejected()
        with patch.dict(self.g, {"c3d-jb-symbol-type":
                lambda sym: None if sym == Sym("C3D_CI22_BOX_6") else Sym("exrxsubr")}):
            self.rejected()
        h.info.return_value = ["C3D_JOG_17", "ACAD2022", "L27-R7"]
        self.rejected()
        h.ask.assert_not_called()
        h.publish.assert_not_called()

    def test_second_slider_failure_never_publishes_first(self):
        with patch.dict(self.g, {"c3d-motion-block-reason": lambda ent: "blocked" if ent == "3B" else None}):
            self.assertIn("blocked", self.rejected())
        self.host.publish.assert_not_called()
        self.install.assert_not_called()

    def test_publish_failure_never_installs(self):
        self.host.publish.side_effect = lambda *_: cons(None, "PUBLISH_FAILED")
        self.assertIn("PUBLISH_FAILED", self.rejected())
        self.install.assert_not_called()

    def test_capture_failure_after_publish_never_installs(self):
        self.read.side_effect = ValueError("SOURCE_CHANGED")
        self.assertIn("SOURCE_CHANGED", self.rejected())
        self.host.publish.assert_called_once()
        self.install.assert_not_called()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_install_interruption_closes_its_own_group_and_does_not_enable(self):
        def fail(_):
            self.begin_install()
            raise ValueError("FAILED_AFTER_BEGIN")
        self.install.side_effect = fail
        self.assertIn("RECOVERY_BLOCKED", self.rejected())
        self.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
        self.assertEqual(self.field(self.g["*c3d-ux-last*"], "STATUS"), "RECOVERY_BLOCKED")

    def test_changed_wall_after_install_does_not_enable(self):
        def verify():
            self.host.scene[-1][1][0] -= .1
            return TRUE
        with patch.dict(self.g, {"c3d-g6b-install-verify": verify}):
            self.rejected()
        self.close.assert_called_once()
        self.assertEqual(self.host.vars["UNDOCTL"], 53)

    def test_enable_failure_restores_settings(self):
        self.g["*c3d-r8-doc*"] = "previous"
        def fail(_):
            self.g["*c3d-r8-doc*"] = "doc"
            return None
        self.enable.side_effect = fail
        self.assertIn("HOLD", self.prepare())
        self.assertEqual(self.call("c3d-ci-setting"), ["Frame", 0.0])
        self.assertEqual(self.g["*c3d-r8-doc*"], "previous")
        self.assertEqual(self.host.vars["UNDOCTL"], 53)
