"""Run the R7 core through the real preview gate and ABI 17 dispatch."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import orbit_core
from test_collision import record


class AlertTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.call = vm.call
        self.g = vm.globals
        self.alert = Mock(side_effect=lambda tok, seq, *_: ["ALERT_SHOWN", tok, seq])
        self.show = Mock(side_effect=lambda tok, seq, *_: ["PREVIEW_SHOWN", tok, seq])
        self.probe = Mock(return_value="YES_VOLUME")
        self.strict = Mock(return_value="YES_VOLUME")
        self.write = Mock(return_value=record(status="APPLIED"))
        self.bound = [record(id="arm", handle="36", pose=self.call("c3d-g6-world-pose"))]
        self.start = record(poses=self.poses(0.), serial=1)

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        def safe_apply(name, args):
            try:
                return self.call(name, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(self.g, {
            "exit": abort, "getvar": lambda key: "24.1" if key == "ACADVER" else 0,
            "vl-princ-to-string": repr, "vl-catch-all-apply": safe_apply,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-catch-all-error-message": str, "substr": lambda s, i, n: s[i-1:i-1+n],
            "vl-string-search": lambda token, s: s.index(token) if token in s else None,
            "c3d_ci22_pair_5": self.strict, "c3d_ci22_preview_5": self.probe, "c3d_pv_alert_17": self.alert,
            "c3d_pv_show_17": self.show,
            "c3d_jog_check_17": lambda token, mask: ["VALID", token],
            "c3d_pv_confirm_17": lambda token, seq: ["PREVIEW_CONFIRMED", token, seq],
            "c3d-pv-environment": lambda: TRUE, "c3d-g6u-verify": lambda: TRUE,
            "c3d-g6-assembly-check": lambda *args: record(status="VALID"),
            "c3d-g6-motion-check": lambda *args: TRUE, "c3d-jm-pending-p": lambda: None,
            "c3d-g6-motion-transact": self.write,
            "*c3d-g6b-context*": record(bodies=self.bound), "*sm-g6-state*": record(last=self.start),
            "*c3d-pv-last*": self.start, "*c3d-pv-sequence*": 0, "*c3d-pv-active*": TRUE,
            "*c3d-jm-token*": "tok", "*c3d-jm-mask*": 2, "*c3d-jm-diagnostic*": None,
            "*ci-model-pair*": None, "*ci-check*": None, "*ci-hold*": None, "*ci-mode*": "On", "*ci-margin*": 2.,
            "*ci-accepted*": None,
        }))
        # Production CI22 path format, with a nested insert and an unrelated
        # copy of the very same definition outside the movement envelope.
        self.scene = self.call("c3d-ci22-decode", ["OK", 1,
            ["36/3A/35", [0., 0., 0.], [10., 10., 10.]],
            ["39/3A/35", [0., 50., 0.], [10., 60., 10.]],
            ["38", [20., 0., 0.], [30., 10., 10.]]], ["36"])
        self.g.update({"*ci-source*": self.scene, "c3d-ci-capture": lambda _: self.scene,
                       "*ci-bodies*": self.call("c3d-ci-bind", self.scene, self.bound)})

    def poses(self, x):
        pose = self.call("c3d-g6-pose", [x, 0., 0.], self.call("c3d-g6-mat3-identity"))
        return [cons("arm", pose)]

    def get(self, data, key):
        return self.call("c3d-get", Sym(key), data)

    def frame(self, x):
        self.g["c3d-ir-plan-tag"] = lambda *_: record(status="CANDIDATE", poses=self.poses(x))
        result = self.call("c3d-pv-frame", None, "arm", None, None, None)
        return self.get(self.get(result, "result"), "status")

    def confirm(self):
        self.call("c3d-pv-confirm")
        self.g["*c3d-jm-token*"] = None
        self.call("c3d-pv-commit")

    def assert_alert(self, seq, status, kind, x0, x1):
        args = self.alert.call_args.args
        self.assertEqual(args[:6], ("tok", seq, 2, status, "36/3A/35", "38"))
        self.assertEqual(len(args), 12)
        for v, target in zip(args[6:], [x0, 0., 0., x1, 10., 10.]):
            self.assertAlmostEqual(v, target, places=5)
        report = self.g["*ci-hold*"]
        self.assertEqual(self.get(self.get(report, "region"), "kind"), kind)
        self.assertEqual(self.get(report, "alert"), "SHOWN")
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.write.assert_not_called()

    def test_click_during_orange_clearance_hold_commits_last_displayed_pose(self):
        # On with a 2 mm margin. The second request leaves exactly 2 mm,
        # so its orange marker belongs to the accepted X=7.9 frame.
        self.assertEqual(self.frame(7.9), "PREVIEW_SHOWN")
        safe = self.g["*c3d-pv-last*"]
        self.assertEqual(self.frame(8.), "HOLD")
        self.assert_alert(1, "BOUND_HOLD", "GAP", 18., 20.)
        self.assertIs(self.g["*c3d-pv-last*"], safe)
        self.assertEqual(self.g["*ci-accepted*"], [1, self.poses(7.9)])

        self.confirm()
        self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", 1])
        self.assertEqual(self.get(self.g["*ci-check*"], "phase"), "COMMIT")
        self.assertEqual(self.get(self.g["*ci-check*"], "status"), "PASS")
        self.assertEqual(self.get(self.g["*ci-hold*"], "status"), "BOUND_HOLD")
        self.show.assert_called_once()
        self.alert.assert_called_once()
        self.write.assert_called_once()
        self.assertEqual(self.get(self.write.call_args.args[1], "poses"), self.poses(7.9))

    def test_click_during_first_orange_clearance_hold_keeps_the_start(self):
        self.assertEqual(self.frame(8.), "HOLD")
        self.assert_alert(0, "BOUND_HOLD", "GAP", 18., 20.)
        self.confirm()
        self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", 0])
        self.assertIs(self.g["*c3d-pv-last*"], self.start)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.show.assert_not_called()
        self.write.assert_not_called()

    def test_orange_click_refuses_an_obstacle_changed_during_final_recheck(self):
        self.assertEqual(self.frame(7.9), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(8.), "HOLD")
        self.assert_alert(1, "BOUND_HOLD", "GAP", 18., 20.)
        moved = self.call("c3d-ci22-decode", ["OK", 1,
            ["36/3A/35", [0., 0., 0.], [10., 10., 10.]],
            ["39/3A/35", [0., 50., 0.], [10., 60., 10.]],
            ["38", [17., 0., 0.], [27., 10., 10.]]], ["36"])
        # The accepted endpoint passes against the original scene. Invalidate
        # the second inventory just before the drawing transaction.
        scan = self.g["c3d-ci-capture"] = Mock(side_effect=[self.scene, moved])
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.confirm()
        self.assertEqual(scan.call_count, 2)
        self.write.assert_not_called()

    def test_clearance_then_retreat_and_commit(self):
        self.assertEqual(self.frame(7.9), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(8.), "HOLD")
        self.assert_alert(1, "BOUND_HOLD", "GAP", 18., 20.)
        self.assertEqual(self.g["*ci-accepted*"], [1, self.poses(7.9)])
        self.probe.assert_not_called()
        self.assertEqual(self.frame(6.), "PREVIEW_SHOWN")
        self.assertEqual(self.show.call_count, 2)
        self.confirm()
        self.assertEqual(self.get(self.write.call_args.args[1], "poses"), self.poses(6.))
        self.assertEqual(self.alert.call_count, 1)

    def test_frame_hit_click_commits_only_prior_safe_pose(self):
        self.g["*ci-mode*"] = "Frame"
        self.assertEqual(self.frame(9.), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(11.), "HOLD")
        self.assert_alert(1, "INTERFERENCE", "OVERLAP", 20., 21.)
        self.assertEqual(self.get(self.g["*ci-hold*"], "volume-bound"), TRUE)
        self.confirm()
        self.assertEqual(self.get(self.write.call_args.args[1], "poses"), self.poses(9.))
        self.assertEqual(self.show.call_count, 1)

    def test_crossing_at_sequence_zero_is_held_without_show_or_write(self):
        self.assertEqual(self.frame(34.), "HOLD")
        self.assert_alert(0, "BOUND_HOLD", "SWEEP", 20., 20.)
        self.confirm()
        self.show.assert_not_called()
        self.write.assert_not_called()

    def test_unavailable_visual_never_authorizes_preview(self):
        self.alert.side_effect = lambda token, seq, *_: ["ALERT_UNAVAILABLE", token, seq]
        self.assertEqual(self.frame(11.), "HOLD")
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "UNAVAILABLE")
        self.show.assert_not_called()
        self.assertIsNone(self.g["*ci-accepted*"])

    def test_changed_input_during_probe_can_retry_safely(self):
        self.alert.side_effect = lambda *_: ["STOP", "INPUT_CHANGED"]
        self.assertEqual(self.frame(11.), "HOLD")
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "INPUT_CHANGED")
        self.assertEqual(self.frame(5.), "PREVIEW_SHOWN")
        self.assertEqual(self.g["*ci-accepted*"], [1, self.poses(5.)])

    def test_missing_region_clears_previous_alert_and_keeps_hold(self):
        self.assertEqual(self.frame(8.), "HOLD")
        self.g["c3d-alert-region"] = Mock(side_effect=ValueError("unavailable"))
        self.assertEqual(self.frame(11.), "HOLD")
        self.alert.assert_called_with("tok", 0, 2, "CLEAR", "-", "-", *([0.]*6))
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "NO_REGION")
        self.assertEqual(self.get(self.g["*ci-hold*"], "status"), "INTERFERENCE")
        self.show.assert_not_called()

    def test_stale_malformed_and_cancel_receipts_fail_closed(self):
        for reply in (["ALERT_SHOWN", "old", 0], ["ALERT_SHOWN", "tok", 1],
                      ["PREVIEW_SHOWN", "tok", 1], ["CANCEL", "USER_CANCELLED"]):
            self.alert.side_effect = lambda *args: reply
            with self.subTest(reply=reply), self.assertRaisesRegex(ValueError, "ALERT_RECEIPT|JOG_INPUT_CANCEL"):
                self.frame(8.)
            self.assertIsNone(self.g["*ci-accepted*"])
            self.show.assert_not_called()
            self.write.assert_not_called()

    def test_off_or_commit_never_dispatches_alert(self):
        self.g["*ci-mode*"] = "Off"
        self.assertEqual(self.frame(11.), "PREVIEW_SHOWN")
        self.probe.assert_not_called()
        report = self.call("c3d-ci-evaluate", "On", 0., self.g["*ci-bodies*"],
                           self.poses(0.), self.poses(11.), "COMMIT")
        self.assertEqual(self.get(report, "status"), "INTERFERENCE")
        self.assertIsNone(self.get(report, "region"))
        self.alert.assert_not_called()

    def test_slight_contact_holds_then_positive_proof_changes_marker(self):
        self.g["*ci-mode*"] = "Frame"
        self.g["*ci-margin*"] = 0.
        self.probe.side_effect = ["BOUND_TOUCH", "YES_VOLUME"]
        self.assertEqual(self.frame(9.), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(10.01), "HOLD")
        self.assert_alert(1, "BOUND_HOLD", "GAP", 20., 20.01)
        self.assertEqual(self.get(self.g["*ci-hold*"], "bound-source"), "BOUND_TOUCH")
        self.assertIsNone(self.get(self.g["*ci-hold*"], "volume-bound"))
        self.assertEqual(self.frame(11.), "HOLD")
        self.assert_alert(1, "INTERFERENCE", "OVERLAP", 20., 21.)
        self.assertEqual(self.probe.call_count, 2)
        self.confirm()
        self.assertEqual(self.get(self.write.call_args.args[1], "poses"), self.poses(9.))

    def test_model_failure_never_approves_pose_repeats_or_blocks_retreat(self):
        self.g["*ci-mode*"] = "Frame"
        self.g["*ci-margin*"] = 0.
        self.probe.side_effect = ["BOUND_MODEL", "YES"]
        self.assertEqual(self.frame(9.), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(10.5), "HOLD")
        self.assertEqual(self.get(self.g["*ci-hold*"], "bound-source"), "BOUND_MODEL")
        self.assert_alert(1, "BOUND_HOLD", "GAP", 20., 20.5)
        for x in (10.6, 11., 10.2):
            self.assertEqual(self.frame(x), "HOLD")
        self.assertEqual(self.probe.call_count, 1)
        self.assertEqual(self.g["*ci-accepted*"], [1, self.poses(9.)])
        self.assertEqual(self.frame(8.), "PREVIEW_SHOWN")
        self.assertEqual(self.frame(11.), "HOLD")
        self.assert_alert(2, "INTERFERENCE", "OVERLAP", 20., 21.)
        self.assertEqual(self.probe.call_count, 2)
        self.confirm()
        self.assertEqual(self.get(self.write.call_args.args[1], "poses"), self.poses(8.))

    def test_fetch_transform_and_dispose_errors_still_abort(self):
        for stage in ("RESOLVE_A", "TRANSFORM_A", "DISPOSE", "READ_COMMIT"):
            self.probe.return_value = "CI22_ERROR GeneralModelingFailure STAGE=" + stage
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "COLLISION_SOLID"):
                self.frame(11.)
        self.alert.assert_not_called()
        self.write.assert_not_called()
        self.show.assert_not_called()

    def test_commit_never_uses_the_preview_exception_policy(self):
        self.g["*ci-mode*"] = "Frame"
        self.probe.return_value = "NO"
        self.assertEqual(self.frame(11.), "PREVIEW_SHOWN")
        self.strict.return_value = "CI22_ERROR GeneralModelingFailure STAGE=CHECK_INTERFERENCE 36/3A/35 + 38"
        with self.assertRaisesRegex(ValueError, "CHECK_INTERFERENCE"):
            self.confirm()
        self.strict.assert_called_once()
        self.probe.assert_called_once()
        self.write.assert_not_called()

    def test_static_check_cannot_use_a_cached_preview_hold(self):
        self.probe.return_value = "BOUND_MODEL"
        self.assertEqual(self.frame(11.), "HOLD")
        self.assertIsNotNone(self.g["*ci-model-pair*"])
        rows = self.call("c3d-ci-rows", self.g["*ci-bodies*"], self.poses(0.), self.poses(11.), None)
        self.strict.return_value = "YES_VOLUME"
        report = self.call("c3d-ci-assess", "Frame", 0., rows, "LOCAL")
        self.assertEqual(self.get(report, "status"), "INTERFERENCE")
        self.strict.assert_called_once()
        self.probe.assert_called_once()
