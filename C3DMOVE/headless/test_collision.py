"""Run L27's preview and transaction gates. Host callbacks are explicit test doubles."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import core


def record(**fields):
    return [cons(Sym(name), value) for name, value in fields.items()]


def get(row, key):
    return core().call("c3d-get", Sym(key), row)


def poses(x, y=None):
    def at(value):
        return core().call("c3d-g6-pose", [value, 0., 0.], core().call("c3d-g6-mat3-identity"))
    rows = [cons("arm", at(x))]
    if y is not None:
        rows.append(cons("slide", at(y)))
    return rows


def solid(handle, x, active=False, leaf="body"):
    return record(owner=handle, path=[handle, leaf], moving=TRUE if active else None,
                  box=[[x, 0., 0.], [x+1., 1., 1.]], chain=None)


class CollisionTests(TestCase):
    def setUp(self):
        self.call = core().call
        self.g = core().globals
        self.bound = [record(id="arm", handle="A", pose=self.call("c3d-g6-world-pose"))]
        self.scene = record(bodies=[solid("A", 0., True), solid("W", 5.)])
        self.capture = Mock(return_value=self.scene)
        self.probe = Mock(return_value=["NO"])
        self.write = Mock(return_value=record(status="APPLIED"))
        self.show = Mock(side_effect=lambda name, args: ["PREVIEW_SHOWN", *args[:2]])
        self.start = record(poses=poses(0.), serial=1)
        self.permit = Mock(return_value=TRUE)

        def abort():
            raise ValueError(core()._get(Sym("*dc-error*")))

        self.enterContext(patch.dict(self.g, {
            "exit": abort, "getvar": lambda key: 0, "vl-princ-to-string": repr,
            "c3d-ci-probe": self.probe, "c3d-ci-capture": self.capture,
            "c3d-jm-native": self.show, "c3d-jm-permit": self.permit,
            "c3d-pv-environment": lambda: TRUE, "c3d-g6u-verify": lambda: TRUE,
            "c3d-g6-assembly-check": lambda *args: record(status="VALID"),
            "c3d-g6-motion-check": lambda *args: TRUE, "c3d-jm-pending-p": lambda: None,
            "c3d-g6-motion-transact": self.write,
            "*c3d-g6b-context*": record(bodies=self.bound), "*sm-g6-state*": record(last=self.start),
            "*c3d-pv-last*": self.start, "*c3d-pv-sequence*": 0, "*c3d-pv-active*": TRUE,
            "*c3d-jm-token*": "token", "*c3d-jm-mask*": 2, "*c3d-jm-diagnostic*": None,
            "*ci-check*": None, "*ci-hold*": None, "*ci-mode*": "On", "*ci-margin*": 0.,
            "*ci-accepted*": None, "*ci-source*": self.scene,
        }))
        self.g["*ci-bodies*"] = self.call("c3d-ci-bind", self.scene, self.bound)

    def evaluate(self, x, mode="On", margin=0.):
        return self.call("c3d-ci-evaluate", mode, margin, self.g["*ci-bodies*"],
                         poses(0.), poses(x), "PREVIEW")

    def frame(self, x):
        self.g["c3d-ir-plan-tag"] = lambda *args: record(status="CANDIDATE", poses=poses(x))
        result = self.call("c3d-pv-frame", None, "arm", None, None, None)
        return get(get(result, "result"), "status")

    def commit(self):
        self.g["*c3d-jm-token*"] = None
        self.g["*c3d-pv-confirmed*"] = ["PREVIEW_CONFIRMED", "token", self.g["*c3d-pv-sequence*"]]
        self.call("c3d-pv-commit")

    def test_minimum_clearance_is_strict_and_thin_crossing_is_held(self):
        self.assertEqual(get(self.evaluate(1.9, margin=2.), "status"), "PASS")
        self.assertEqual(get(self.evaluate(2., margin=2.), "status"), "BOUND_HOLD")
        self.assertEqual(get(self.evaluate(8.), "status"), "BOUND_HOLD")
        self.assertEqual(get(self.evaluate(8., "Frame"), "status"), "PASS")
        self.probe.assert_not_called()

    def test_overlap_can_be_contact_uncertainty_or_real_interference(self):
        for flag, strict, frame in (("YES", "INTERFERENCE", "INTERFERENCE"),
                                    ("NO", "BOUND_HOLD", "PASS"),
                                    ("UNKNOWN", "SOLID_UNRESOLVED", "SOLID_UNRESOLVED")):
            self.probe.return_value = [flag] if flag == "NO" else [flag, ["A", "body"], ["W", "body"]]
            self.assertEqual(get(self.evaluate(4.5), "status"), strict)
            self.assertEqual(get(self.evaluate(4.5, "Frame"), "status"), frame)
        left, right = self.probe.call_args.args[0][0]
        self.assertAlmostEqual(get(left, "box")[0][0], 4.5)
        self.assertEqual(get(right, "path"), ["W", "body"])

    def test_two_moving_owners_and_multiple_leaves_per_block(self):
        bound = self.bound + [record(id="slide", handle="B", pose=self.call("c3d-g6-world-pose"))]
        scene = record(bodies=[solid("A", 0., True), solid("A", 0., True, "leaf2"),
                               solid("B", 8., True), solid("W", 20.), solid("Y", 20.)])
        bodies = self.call("c3d-ci-bind", scene, bound)
        result = self.call("c3d-ci-evaluate", "On", 0., bodies, poses(0., 0.), poses(5., -5.), "PREVIEW")
        self.assertEqual(get(result, "pairs"), 8)  # excludes A:A and W:Y
        self.assertEqual(get(result, "status"), "BOUND_HOLD")
        self.assertEqual(get(result, "pair"), [["A", "body"], ["B", "body"]])

    def test_missing_or_rebound_owners_do_not_become_stationary(self):
        for bodies in ([solid("W", 0.)], [solid("A", 0.)], [solid("X", 1., True)]):
            with self.assertRaisesRegex(ValueError, "COLLISION_"):
                self.call("c3d-ci-bind", record(bodies=bodies), self.bound)
        with self.assertRaisesRegex(ValueError, "MISSING_POSE"):
            self.call("c3d-ci-evaluate", "Frame", 0., self.g["*ci-bodies*"], poses(0.), None, "PREVIEW")

    def test_hit_then_retreat_commits_only_last_confirmed_frame(self):
        self.assertEqual(self.frame(3.), "PREVIEW_SHOWN")
        self.probe.return_value = ["YES", ["A", "body"], ["W", "body"]]
        self.assertEqual(self.frame(4.5), "HOLD")
        self.assertEqual(self.g["*c3d-pv-sequence*"], 1)
        self.assertEqual(get(self.g["*c3d-pv-last*"], "poses"), poses(3.))
        self.assertEqual(self.frame(2.), "PREVIEW_SHOWN")
        self.assertEqual(self.show.call_count, 2)
        self.write.assert_not_called()
        self.commit()
        self.assertEqual(self.write.call_count, 1)
        self.assertEqual(get(self.write.call_args.args[1], "poses"), poses(2.))
        self.assertEqual(get(self.g["*ci-hold*"], "status"), "INTERFERENCE")
        self.assertEqual(get(self.g["*ci-check*"], "phase"), "COMMIT")

    def test_click_while_blocked_keeps_last_displayed_pose(self):
        self.assertEqual(self.frame(1.), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(9.), "HOLD")
        self.commit()
        self.assertEqual(get(self.write.call_args.args[1], "poses"), poses(1.))
        self.assertEqual(self.show.call_count, 1)

    def test_changed_obstacle_before_or_after_final_probe_blocks_write(self):
        self.g["*ci-mode*"] = "Frame"
        self.assertEqual(self.frame(4.5), "PREVIEW_SHOWN")
        altered = record(bodies=[solid("A", 0., True), solid("W", 4.)])
        for captures in ([altered], [self.scene, altered]):
            self.capture.side_effect = captures
            with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
                self.commit()
        self.write.assert_not_called()

    def test_new_interference_at_commit_blocks_write(self):
        self.g["*ci-mode*"] = "Frame"
        self.assertEqual(self.frame(4.5), "PREVIEW_SHOWN")
        self.probe.return_value = ["YES", ["A", "body"], ["W", "body"]]
        with self.assertRaisesRegex(ValueError, "INTERFERENCE"):
            self.commit()
        self.assertEqual(self.probe.call_count, 2)
        self.write.assert_not_called()

    def test_unacknowledged_display_or_released_key_does_not_advance(self):
        self.permit.side_effect = [TRUE, None, TRUE, TRUE]
        self.assertEqual(self.frame(1.), "HOLD")
        self.show.assert_not_called()
        self.show.side_effect = lambda *args: ["STOP"]
        self.assertEqual(self.frame(1.), "HOLD")
        self.assertIsNone(self.g["*ci-accepted*"])
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.commit()
        self.write.assert_not_called()

    def test_unverified_sequence_or_pose_cannot_commit(self):
        self.assertEqual(self.frame(2.), "PREVIEW_SHOWN")
        for receipt in (None, [0, poses(2.)], [1, poses(1.)]):
            self.g["*ci-accepted*"] = receipt
            with self.assertRaisesRegex(ValueError, "COLLISION_PREVIEW_MISMATCH"):
                self.commit()
        self.write.assert_not_called()

    def test_default_off_bypasses_solid_capture_and_probe(self):
        self.g.update({"princ": lambda *args: None, "tblobjname": lambda *args: "dwg2",
                       "*c3d-ci-setting*": ["dwg1", "On", 3.]})
        self.call("c3d-ci-begin")
        self.assertEqual(self.g["*ci-mode*"], "Off")
        self.assertEqual(self.frame(5.), "PREVIEW_SHOWN")
        self.commit()
        self.capture.assert_not_called()
        self.probe.assert_not_called()
        self.assertEqual(self.write.call_count, 1)


class AutoCAD2022BridgeTests(TestCase):
    """The Lisp side uses simulated ResultBuffer payloads, never the legacy DBX branch."""
    def setUp(self):
        self.call = core().call
        self.g = core().globals
        self.bound = [record(id="arm", handle="A", pose=self.call("c3d-g6-world-pose"))]
        self.scan = ["OK", 1, ["A/BC/12", [0., 0., 0.], [1., 1., 1.]],
                     ["D", [5., 0., 0.], [6., 1., 1.]]]
        self.pair = Mock(return_value="YES")
        self.legacy = Mock(side_effect=AssertionError("legacy CAD route on 2022"))

        def abort():
            raise ValueError(core()._get(Sym("*dc-error*")))

        def search(part, text):
            return text.index(part) if part in text else None

        self.enterContext(patch.dict(self.g, {
            "exit": abort, "princ": Mock(), "getvar": lambda key: "24.1s (LMS Tech)",
            "tblobjname": lambda *args: "dwg1", "initget": Mock(), "getreal": lambda prompt: 2.,
            "c3d-jm-entry": lambda command: TRUE, "c3d-ci22-ready": lambda: TRUE,
            "vl-string-search": search, "vl-princ-to-string": repr,
            "substr": lambda text, start, length: text[start-1:start-1+length],
            "c3d_ci22_scan_3": lambda: self.scan, "c3d_ci22_pair_3": self.pair,
            "c3d_ci22_test_3": lambda: "PASS",
            "c3d-ci-cad-run": self.legacy, "c3d-ci-cad-call": self.legacy,
            "c3d-sm-retired-c3dsafetycheck": self.legacy,
        }))

    def test_nested_instances_and_flat_world_delta(self):
        reference = self.call("c3d-ci-capture", self.bound)
        self.assertEqual(get(reference, "reference-count"), 1)
        self.assertEqual(self.call("c3d-ci22-decode", [self.scan], ["A"]), reference)
        bodies = self.call("c3d-ci-bind", reference, self.bound)
        result = self.call("c3d-ci-evaluate", "Frame", 0., bodies, poses(0.), poses(4.5), "PREVIEW")
        self.assertEqual(get(result, "status"), "INTERFERENCE")
        first, matrix, second, identity = self.pair.call_args.args
        self.assertEqual((first, second), ("A/BC/12", "D"))
        expected = [1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.]
        self.assertEqual(identity, expected)
        expected[3] = 4.5
        self.assertEqual(matrix, expected)
        self.legacy.assert_not_called()

    def test_loader_or_kernel_failure_never_falls_back(self):
        with patch.dict(self.g, {"c3d-ci22-ready": lambda: None}):
            with self.assertRaisesRegex(ValueError, "NETLOAD"):
                self.call("c3d-ci-capture", self.bound)
        bodies = get(self.call("c3d-ci-capture", self.bound), "bodies")
        for result in (None, "CI22_ERROR SOLID_HANDLE_CHANGED", "UNKNOWN"):
            self.pair.return_value = result
            with self.assertRaisesRegex(ValueError, "COLLISION_SOLID"):
                self.call("c3d-ci-probe", [bodies])
        self.legacy.assert_not_called()

    def test_invalid_inventory_cannot_clear_motion(self):
        for scan in ("CI22_ERROR", None, ["OK", 0], [*self.scan, self.scan[2]],
                     ["OK", 0, self.scan[3]], ["OK", 0, ["A", [1, 1, 1], [0, 0, 0]]]):
            with self.assertRaisesRegex(ValueError, "COLLISION_"):
                self.call("c3d-ci22-decode", scan, ["A"])

    def test_command_modes_and_native_self_test(self):
        for keyword, expected in (("ON", ["On", 2.]), ("Frame", ["Frame", 0.]),
                                  ("OFF", ["Off", 0.]), (None, ["Off", 0.])):
            self.g["getkword"] = lambda prompt: keyword
            self.call("c:c3dcollision")
            self.assertEqual(self.call("c3d-ci-setting"), expected)
        self.call("c:c3dcollisiontest")
        self.assertIn("PASS", str(self.g["princ"].call_args_list))
        self.legacy.assert_not_called()

    def test_static_scan_uses_managed_interference_and_ignores_reference(self):
        self.scan[3] = ["D", [.1, .1, .1], [.2, .2, .2]]
        self.g.update({"ssget": lambda *_: ["block"], "sslength": len, "ssname": lambda s, i: s[i],
                       "entget": lambda entity: [cons(5, "A")], "getreal": lambda prompt: None})
        self.call("c3d-ci22-inspect", None)
        self.assertIn("INTERFERENCE", str(self.g["princ"].call_args_list))
        self.pair.assert_called_once()
        self.legacy.assert_not_called()

    def simulate_selection(self, *roots):
        def catch(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as exc:
                return exc
        self.g.update({
            "ssget": lambda *_: list(roots) or None, "sslength": len,
            "ssname": lambda s, i: s[i], "entget": lambda entity: [cons(5, entity)],
            "getreal": lambda prompt: None, "vl-catch-all-apply": catch,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-catch-all-error-message": str,
        })
        self.g["princ"].reset_mock()

    def test_static_single_import_and_explicit_internal_check(self):
        self.scan = ["OK", 0, ["18A34/A/10", [0., 0., 0.], [10., 10., 10.]],
                     ["18A34/B/10", [8., 0., 0.], [18., 10., 10.]]]
        self.simulate_selection("18A34")
        self.call("c:c3dsafetycheck")
        self.assertIn("NO_PAIRS", str(self.g["princ"].call_args_list))
        self.pair.assert_not_called()
        self.g["c3d_ci22_scan_3"] = self.legacy
        selected = self.g["c3d_ci22_selected_3"] = Mock(return_value=self.scan)
        self.simulate_selection("18A34")
        self.call("c:c3dlocalcheck")
        self.assertEqual(selected.call_count, 2)
        selected.assert_called_with(["18A34"])
        self.assertIn("INTERFERENCE", str(self.g["princ"].call_args_list))
        first, delta1, second, delta2 = self.pair.call_args.args
        self.assertEqual({first, second}, {"18A34/A/10", "18A34/B/10"})
        self.assertEqual(delta1, delta2)
        self.assertEqual(delta1, [float(i % 5 == 0) for i in range(16)])
        self.legacy.assert_not_called()

    def test_local_result_is_scoped_and_rechecked(self):
        self.g["c3d_ci22_scan_3"] = self.legacy
        self.g["c3d_ci22_selected_3"] = Mock(return_value=self.scan)
        self.simulate_selection("A", "D")
        self.call("c:c3dlocalcheck")
        text = str(self.g["princ"].call_args_list)
        self.assertIn("LOCAL_CLEAR", text)
        self.assertNotIn("PASS", text)
        self.pair.assert_not_called()
        self.g["c3d_ci22_selected_3"] = Mock(side_effect=[self.scan, ["OK", 0, *self.scan[2:]]])
        self.simulate_selection("A", "D")
        self.call("c:c3dlocalcheck")
        text = str(self.g["princ"].call_args_list)
        self.assertIn("COLLISION_SOURCE_CHANGED", text)
        self.assertNotIn("LOCAL_CLEAR", text)
        self.legacy.assert_not_called()

    def test_unsupported_geometry_and_bad_scope_are_holds(self):
        self.g["c3d_ci22_scan_3"] = self.legacy
        for scan, reason in (("CI22_ERROR XREF B/18A34 NAME=Plant", "XREF B/18A34 NAME=Plant"),
                             (self.scan, "UNEXPECTED_ROOT"), (["OK", 1], "MISSING_SOLID A")):
            self.g["c3d_ci22_selected_3"] = Mock(return_value=scan)
            self.simulate_selection("A")
            self.call("c:c3dlocalcheck")
            text = str(self.g["princ"].call_args_list)
            self.assertIn("HOLD", text)
            self.assertIn(reason, text)
            self.assertNotIn("LOCAL_CLEAR", text)
        self.pair.assert_not_called()
        self.legacy.assert_not_called()

    def test_local_single_solid_cancel_and_other_host(self):
        self.g["c3d_ci22_scan_3"] = self.legacy
        selected = self.g["c3d_ci22_selected_3"] = Mock(return_value=self.scan[:3])
        self.simulate_selection("A")
        self.call("c:c3dlocalcheck")
        self.assertIn("NO_PAIRS", str(self.g["princ"].call_args_list))
        self.simulate_selection()
        self.call("c:c3dlocalcheck")
        self.assertNotIn("CLEAR", str(self.g["princ"].call_args_list))
        self.g["getvar"] = lambda key: "26.0"
        self.simulate_selection("A")
        self.call("c:c3dlocalcheck")
        self.assertIn("2022", str(self.g["princ"].call_args_list))
        self.assertEqual(selected.call_count, 2)
        self.pair.assert_not_called()
        self.legacy.assert_not_called()

    def test_old_or_incomplete_dll_cannot_be_ready(self):
        self.g.pop("c3d-ci22-ready")
        new = set("c3d_ci22_scan_3 c3d_ci22_selected_3 c3d_ci22_pair_3 c3d_ci22_test_3".split())
        for available in ({s[:-1] + "1" for s in new}, {s[:-1] + "2" for s in new}, new - {"c3d_ci22_selected_3"}, new):
            self.g["vl-catch-all-apply"] = lambda f, a: Sym("EXRXSUBR") if a[0] in available else None
            self.assertEqual(self.call("c3d-ci22-ready"), TRUE if available == new else None)

    def test_exploded_pair_reports_volume_proof_and_keeps_modeler_failure_on_hold(self):
        self.scan = ["OK", 0, ["A", [0., 0., 0.], [10., 10., 10.]],
                      ["B", [8., 0., 0.], [18., 10., 10.]]]
        self.g["c3d_ci22_selected_3"] = Mock(return_value=self.scan)
        self.simulate_selection("A", "B")
        self.pair.return_value = "YES_VOLUME"
        self.call("c:c3dlocalcheck")
        text = str(self.g["princ"].call_args_list)
        self.assertIn("INTERFERENCE / VOLUME_BOUND", text)
        self.assertNotIn("LOCAL_CLEAR", text)
        self.simulate_selection("A", "B")
        self.pair.return_value = "CI22_ERROR GeneralModelingFailure STAGE=CHECK_INTERFERENCE B + A"
        self.call("c:c3dlocalcheck")
        text = str(self.g["princ"].call_args_list)
        self.assertIn("HOLD", text)
        self.assertIn("CHECK_INTERFERENCE B + A", text)
        self.assertNotIn("LOCAL_CLEAR", text)

    def test_native_demo_creates_two_boxes_and_reuses_local_selection_check(self):
        self.simulate_selection()
        entities = []
        commands = []
        info = {"DWGTITLED": 0, "TILEMODE": 1, "WORLDUCS": 1, "BLOCKEDITOR": 0,
                "REFEDITNAME": "", "CMDACTIVE": 0, "CLAYER": "0", "UNDOCTL": 53, "ACADVER": "24.1"}
        def command(name, *args):
            commands.append((name, *args))
            if name == "_.BOX":
                entities.append("AB"[len(entities)])
        scan = ["OK", 0, ["A", [0., 0., 0.], [10., 10., 10.]],
                ["B", [8., 0., 0.], [18., 10., 10.]]]
        selected = Mock(return_value=scan)
        self.pair.return_value = "YES_VOLUME"
        self.g.update({
            "getvar": info.get, "logand": lambda a, b: a & b, "command-s": command,
            "tblsearch": lambda *args: [cons(62, 7), cons(70, 0)],
            "entnext": lambda: entities[0] if entities else None,
            "entlast": lambda: entities[-1] if entities else None,
            "entget": lambda entity: [cons(0, "3DSOLID"), cons(5, entity)],
            "*c3d-jb-loaded-product*": "1.86.2-COLLISION",
            "c3d_ci22_selected_3": selected, "ssget": self.legacy,
        })
        # Guard against accidental writes to a saved, non-WCS or occupied drawing.
        for var, blocked in (("DWGTITLED", 1), ("WORLDUCS", 0), ("TILEMODE", 0)):
            with patch.dict(info, {var: blocked}):
                self.call("c:c3dboxdemo")
            self.assertEqual(commands, [])
        self.call("c:c3dboxdemo")
        self.assertEqual(commands, [
            ("_.BOX", "_non", [0.,0.,0.], "_non", [10.,10.,0.], 10.),
            ("_.BOX", "_non", [8.,0.,0.], "_non", [18.,10.,0.], 10.),
            ("_.ZOOM", "_Extents"),
        ])
        self.call("c:c3dboxdemo")
        self.assertEqual(len(commands), 3)
        selected.assert_called_with(["A", "B"])
        self.assertEqual(selected.call_count, 2)
        self.pair.assert_called_once()
        self.assertIn("INTERFERENCE / VOLUME_BOUND", str(self.g["princ"].call_args_list))
        self.legacy.assert_not_called()
