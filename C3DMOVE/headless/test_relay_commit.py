"""Guarded STEP/FINISH and rollback after a real R11 relay presentation."""
from unittest import TestCase
from unittest.mock import Mock

import test_chain_commit
import test_relay_loop
from lisp import Sym, TRUE
from test_arrow_loop import tick
from test_collision import record
from test_relay_loop import PARTS, PATHS, upper


class RelayCommitTests(test_relay_loop.RelayFixture, TestCase):
    # Reuse the R9 backend, including the fault after two entity writes.
    put = test_chain_commit.ChainCommitTests.put
    backend = test_chain_commit.ChainCommitTests.backend

    def finish_input(self, *, retreat=False, reverse=False, wall=False):
        self.sliders(driver="C" if reverse else "A")
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        first = upper(30, 15.) if reverse else tick(30, 0, 30. if wall else 20.)
        extra = [tick(50, 0, 13.)] if retreat else []
        self.events(first, *extra, ["CLICK", "tok", 70.])
        self.accepted(2 if retreat else 1, "FREE" if retreat else "STOP" if wall else "PUSH")
        self.proposed = self.g["*c3d-pv-last*"]
        # Close preview before invoking the production transaction code.
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[PARTS.index(self.driver)]),
        })

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
        self.assertEqual(self.drawing, self.before)

    def test_one_step_and_finish_write_exactly_the_three_displayed_poses(self):
        self.finish_input()
        self.frame(0, 20., 17., 26.)
        self.ramp.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertCountEqual([c.args[0] for c in self.ramp.call_args_list], [PATHS[0], PATHS[2]])
        self.box.assert_any_call(PATHS[1])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")],
                         ["COMMIT", "PASS", 6])
        pairs = [frozenset(path[0] for path in pair) for pair in self.get(report, "relay-pairs")]
        self.assertCountEqual(pairs, [frozenset(PATHS[:2]), frozenset(PATHS[1:])])
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), 5)
        for key in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, key), self.get(self.proposed, key))
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[0][3])

    def test_reverse_commit_publishes_signed_coordinates_in_model_order(self):
        self.finish_input(reverse=True)
        self.frame(0, -2., 6., 15.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        q = self.get(self.drawing, "coordinates")
        for ref, value in zip(self.refs, (-2., -6., -9.)):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), value)

    def test_withdrawal_preserves_both_previously_pushed_followers(self):
        self.finish_input(retreat=True)
        self.frame(1, 13., 17., 26.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[1][3])
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_click_at_wall_commits_the_clipped_pose_and_never_the_requested_pose(self):
        self.finish_input(wall=True)
        self.boundary.assert_called_once()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        rows = self.call("c3d-pv-rows", self.get(self.drawing, "poses"))
        self.assertEqual(rows, self.boundary.call_args.args[3])
        self.assertTrue(21.999 <= rows[0][1] < 22.)
        self.assertTrue(26.999 <= rows[2][1] < 27.)

    def test_third_write_fault_restores_every_pose_coordinate_and_serial(self):
        self.finish_input()
        self.fault = "third"
        with self.assertRaisesRegex(ValueError, "THIRD_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_same_bounds_different_upper_plane_rejected_before_any_write(self):
        self.finish_input()
        self.faces[PATHS[2]] = ["RAMP", self.faces[PATHS[2]][1], [24., 44.9, 0.]]
        self.reject("PUSH_SOURCE_CHANGED")

    def test_other_vertices_on_same_planes_pass_the_source_recheck(self):
        self.finish_input()
        for path, point in ((PATHS[0], [32., 4., 10.]), (PATHS[2], [45., 24., 10.])):
            self.faces[path] = ["RAMP", self.faces[path][1], point]
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertEqual(self.get(self.drawing, "poses"), self.get(self.proposed, "poses"))

    def test_middle_slider_losing_box_proof_blocks_the_relay(self):
        self.finish_input()
        self.boxes[PATHS[1]] = "UNPROVEN"
        self.reject("PUSH_SOURCE_CHANGED")

    def test_wall_changes_between_source_rechecks_prevent_every_write(self):
        self.finish_input()
        self.g["c3d-ci-capture"] = Mock(side_effect=[self.g["*ci-source*"], None])
        self.reject("COLLISION_SOURCE_CHANGED")

    def test_confirmation_for_wrong_collision_sequence_prevents_every_write(self):
        self.finish_input()
        self.g["*ci-accepted*"][0] += 1
        self.reject("COLLISION_PREVIEW_MISMATCH")

    def test_matching_sequence_and_joint_values_cannot_authorize_penetration(self):
        self.finish_input()
        # Inject an internally consistent snapshot with C 0.001 too far left.
        # The COMMIT gate must still prove the actual B–C plane separation.
        c = self.g["*r11-relay*"][0][2]
        bad = self.call("c3d-r8-advance", self.proposed, c, [-1., 0., 0.], .001)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        self.reject("PUSH_FACE_ORDER_INVALID")
