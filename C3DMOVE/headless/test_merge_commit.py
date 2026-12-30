"""R13 revalidation, atomic five-body commit and rollback on a late fault."""
from unittest import TestCase

import test_push_commit
from lisp import Sym, TRUE, cons
from test_arrow_loop import tick
from test_collision import record
from test_merge_loop import PATHS, MergeFixture


class MergeCommitTests(MergeFixture, TestCase):
    put = test_push_commit.PushCommitTests.put

    def backend(self, stage, frame):
        if stage == "apply" and self.fault == "fifth":
            self.ops.append((self.get(frame, "operation"), stage))
            # A through D have been updated when the ramp write fails.
            proposed = self.get(self.get(frame, "next"), "poses")
            partial = proposed[:4] + self.get(self.before, "poses")[4:]
            self.drawing = self.put(self.drawing, "poses", partial)
            return cons(None, "FIFTH_BLOCK_WRITE")
        return test_push_commit.PushCommitTests.backend(self, stage, frame)

    def finish_input(self, wall=False):
        self.sliders()
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        self.events(tick(30, 0, 24. if wall else 18.), ["CLICK", "tok", 50.])
        self.accepted(1, "STOP" if wall else "PUSH")
        self.proposed = self.g["*c3d-pv-last*"]
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[0]),
        })

    def test_clipped_receipt_publishes_the_five_displayed_poses_in_one_step(self):
        self.finish_input(wall=True)
        self.boundary.assert_called_once()
        self.ramp.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.ramp.assert_called_once_with(PATHS[4])
        self.assertCountEqual([call.args[0] for call in self.box.call_args_list], PATHS[:4])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")],
                         ["COMMIT", "PASS", 15])
        links = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4)]
        pairs = [frozenset(path[0] for path in pair) for pair in self.get(report, "relay-pairs")]
        self.assertCountEqual(pairs, [frozenset((PATHS[i], PATHS[j])) for i, j in links])
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        for key in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, key), self.get(self.proposed, key))
        rows = self.call("c3d-pv-rows", self.get(self.drawing, "poses"))
        self.assertEqual(rows, self.boundary.call_args.args[3])
        self.assertTrue(19.999 <= rows[0][1] < 20.)
        self.frame(0, rows[0][1])

    def test_changed_ramp_plane_at_same_extents_prevents_all_writes(self):
        self.finish_input()
        self.faces[PATHS[4]] = ["RAMP", self.faces[PATHS[4]][1], [42., 30.9, 0.]]
        with self.assertRaisesRegex(ValueError, "PUSH_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
        self.assertEqual(self.drawing, self.before)

    def test_fifth_write_failure_rolls_back_both_paths_and_their_common_follower(self):
        self.finish_input()
        self.fault = "fifth"
        with self.assertRaisesRegex(ValueError, "FIFTH_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)
