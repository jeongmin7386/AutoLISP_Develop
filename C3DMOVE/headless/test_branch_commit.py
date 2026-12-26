"""Commit both branches together, or roll the entire R12 move back."""
from unittest import TestCase

import test_relay_commit
from lisp import Sym, TRUE
from test_arrow_loop import tick
from test_branch_loop import PARTS, PATHS, BranchFixture, vertical
from test_collision import record


class BranchCommitTests(BranchFixture, TestCase):
    # Exercise the same backend faults and sequence guards as in R11, now
    # with two siblings moving in opposite directions on a single receipt.
    put = test_relay_commit.RelayCommitTests.put
    backend = test_relay_commit.RelayCommitTests.backend
    reject = test_relay_commit.RelayCommitTests.reject
    test_third_write_failure_restores_both_siblings_and_driver = (
        test_relay_commit.RelayCommitTests.test_third_write_fault_restores_every_pose_coordinate_and_serial)
    test_wall_changed_between_source_rechecks_blocks_all_three = (
        test_relay_commit.RelayCommitTests.test_wall_changes_between_source_rechecks_prevent_every_write)
    test_stale_confirmation_prevents_all_three_writes = (
        test_relay_commit.RelayCommitTests.test_confirmation_for_wrong_collision_sequence_prevents_every_write)

    def finish_input(self, *, retreat=False, wall=False, reverse=False):
        if reverse:
            self.sliders(14., 8., -11., driver="C")
            first = vertical(30, "C", -10.)
        else:
            self.sliders()
            first = tick(30, 0, 20. if wall else 14.)
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        extra = [tick(50, 0, 10.)] if retreat else []
        self.events(first, *extra, ["CLICK", "tok", 70.])
        status = "FREE" if retreat else "STOP" if wall else "PUSH"
        self.accepted(2 if retreat else 1, status, "RELAY" if reverse else "BRANCH")
        self.proposed = self.g["*c3d-pv-last*"]
        # Switch from the no-writes preview guard to the real commit handlers.
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[PARTS.index(self.driver)]),
        })

    def coordinates(self, expected):
        q = self.get(self.drawing, "coordinates")
        for ref, value in zip(self.refs, expected):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), value)

    def test_one_guarded_step_and_finish_for_both_signed_outputs(self):
        self.finish_input()
        self.frame(0, 14., 8., -11.)
        self.ramp.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertCountEqual([call.args[0] for call in self.ramp.call_args_list], PATHS[1:])
        self.box.assert_any_call(PATHS[0])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")],
                         ["COMMIT", "PASS", 6])
        # Only the two driver-to-sibling pairs get supporting plane proofs.
        pairs = [frozenset(path[0] for path in pair) for pair in self.get(report, "relay-pairs")]
        self.assertCountEqual(pairs, [frozenset((PATHS[0], p)) for p in PATHS[1:]])
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), 5)
        self.coordinates((14., 2., -2.))
        for key in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, key), self.get(self.proposed, key))
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[0][3])

    def test_withdrawal_commits_driver_without_resetting_either_sibling(self):
        self.finish_input(retreat=True)
        self.frame(1, 10., 8., -11.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.coordinates((10., 2., -2.))
        self.assertEqual(self.detail("branch-frames"), 1)

    def test_lower_ramp_driving_up_keeps_upper_ramp_stationary(self):
        self.finish_input(reverse=True)
        self.frame(0, 12., 8., -10.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.coordinates((12., 2., -1.))
        self.assertEqual(self.detail("branch-frames"), 0)

    def test_wall_commit_writes_only_the_clipped_triple(self):
        self.finish_input(wall=True)
        self.boundary.assert_called_once()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        rows = self.call("c3d-pv-rows", self.get(self.drawing, "poses"))
        self.assertEqual(rows, self.boundary.call_args.args[3])
        a = rows[0][1]
        self.assertTrue(15.999 <= a < 16.)
        self.frame(0, a, 1.+a*.5, -4.-a*.5)

    def test_lower_plane_changed_at_same_extents_invalidates_the_group(self):
        self.finish_input()
        self.faces[PATHS[2]] = ["RAMP", self.faces[PATHS[2]][1], [16., -2.9, 0.]]
        self.reject("PUSH_SOURCE_CHANGED")

    def test_alternate_vertices_at_opposite_ends_of_both_planes_are_valid(self):
        self.finish_input()
        for path, point in ((PATHS[1], [30., 6., 10.]), (PATHS[2], [30., 4., 10.])):
            self.faces[path] = ["RAMP", self.faces[path][1], point]
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertEqual(self.get(self.drawing, "poses"), self.get(self.proposed, "poses"))

    def test_driver_loses_box_proof_before_commit(self):
        self.finish_input()
        self.boxes[PATHS[0]] = "UNPROVEN"
        self.reject("PUSH_SOURCE_CHANGED")

    def test_collision_off_after_confirmation_cannot_bypass_commit_guard(self):
        self.finish_input()
        self.g["*ci-mode*"] = "Off"
        self.reject("BRANCH_MODE_CHANGED")

    def test_frame_mode_cannot_replace_the_confirmed_sweep(self):
        self.finish_input()
        self.g["*ci-mode*"] = "Frame"
        self.reject("BRANCH_MODE_CHANGED")

    def test_clearance_changed_after_confirmation_invalidates_the_branch(self):
        self.finish_input()
        self.g["*ci-margin*"] = 1.
        self.reject("BRANCH_MODE_CHANGED")

    def test_turning_off_c3dpush_after_confirmation_blocks_every_write(self):
        self.finish_input()
        self.assertEqual(self.call("c3d-r8-enable", None), TRUE)
        self.assertIsNone(self.call("c3d-r8-enabled-p"))
        self.reject("BRANCH_MODE_CHANGED")

    def test_changed_document_setting_during_final_capture_blocks_transaction(self):
        self.finish_input()
        captures = []

        def capture(bound):
            captures.append(bound)
            if len(captures) == 2:
                self.g["*c3d-ci-setting*"] = ["modelspace", "Off", 0.]
            return self.g["*ci-source*"]

        self.g["c3d-ci-capture"] = capture
        self.reject("BRANCH_MODE_CHANGED")
        self.assertEqual(len(captures), 2)

    def test_reordered_sibling_identities_no_longer_match_preview(self):
        self.finish_input()
        (a, b, c), walls = self.g["*r12-branch*"]
        self.g["*r12-branch*"] = [[a, c, b], walls]
        self.reject("BRANCH_MODE_CHANGED")

    def test_one_penetrating_sibling_blocks_commit_even_with_matching_receipt(self):
        self.finish_input()
        # The joints still solve, but C is 0.001 too high while B is valid.
        lower = self.g["*r12-branch*"][0][2]
        bad = self.call("c3d-r8-advance", self.proposed, lower, [0., 1., 0.], .001)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        self.reject("PUSH_FACE_ORDER_INVALID")
