"""R9 commit and rollback across three sliders using the actual transaction code."""
from unittest import TestCase
from unittest.mock import Mock

import test_chain_loop
import test_push_commit
from lisp import Sym, TRUE, cons
from test_arrow_loop import tick
from test_collision import record


class ChainCommitTests(test_chain_loop.ChainFixture, TestCase):
    put = test_push_commit.PushCommitTests.put

    def finish_input(self, *, retreat=False):
        self.sliders()
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        extra = [tick(50, 0, 21.)] if retreat else []
        self.events(tick(30, 0, 26.), *extra, ["CLICK", "tok", 70.])
        self.accepted(2 if retreat else 1, "FREE" if retreat else "PUSH")
        self.proposed = self.g["*c3d-pv-last*"]
        # The real command closes the native preview before allowing any writes.
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[0]),
        })

    def backend(self, stage, frame):
        if stage == "apply" and self.fault == "third":
            self.ops.append((self.get(frame, "operation"), stage))
            # A and B have been written when the third entity write fails.
            proposed = self.get(self.get(frame, "next"), "poses")
            partial = proposed[:2] + self.get(self.before, "poses")[2:]
            self.drawing = self.put(self.drawing, "poses", partial)
            return cons(None, "THIRD_BLOCK_WRITE")
        return test_push_commit.PushCommitTests.backend(self, stage, frame)

    def test_one_guarded_step_and_finish_publish_the_whole_chain(self):
        self.finish_input()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")],
                         ["COMMIT", "PASS", 6])  # three mutual and three wall pairs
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

    def test_third_write_failure_restores_all_three_poses_and_coordinates(self):
        self.finish_input()
        self.fault = "third"
        with self.assertRaisesRegex(ValueError, "THIRD_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_withdrawal_commits_driver_and_both_stationary_followers(self):
        self.finish_input(retreat=True)
        self.frame(1, 0, (21., 36., 46.))
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        q = self.get(self.drawing, "coordinates")
        for ref, value in zip(self.refs, (21., 16., 6.)):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), value)
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_third_shape_losing_certification_cancels_before_any_write(self):
        self.finish_input()
        self.box.side_effect = ["BOX", "BOX", "UNPROVEN"]
        with self.assertRaisesRegex(ValueError, "SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_wall_change_after_final_check_prevents_every_write(self):
        self.finish_input()
        self.g["c3d-ci-capture"] = Mock(side_effect=[self.g["*ci-source*"], None])
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
