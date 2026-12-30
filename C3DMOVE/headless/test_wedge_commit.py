"""Wedge confirmation, source revalidation and the actual STEP/FINISH protocol."""
from unittest import TestCase
from unittest.mock import Mock

import test_push_commit
import test_wedge_loop
from lisp import Sym, TRUE
from test_arrow_loop import tick
from test_collision import record


class WedgeCommitTests(test_wedge_loop.WedgeFixture, TestCase):
    # R8's in-memory backend writes the first entity before a second-write fault.
    put = test_push_commit.PushCommitTests.put
    backend = test_push_commit.PushCommitTests.backend

    def finish_input(self, *, retreat=False, reverse=False):
        self.sliders(driver="B" if reverse else "A")
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        event = test_wedge_loop.vertical(30, 4.) if reverse else tick(30, 0, 16.)
        extra = [tick(50, 0, 12.)] if retreat else []
        self.events(event, *extra, ["CLICK", "tok", 70.])
        self.accepted(2 if retreat else 1, "FREE" if retreat else "PUSH")
        self.proposed = self.g["*c3d-pv-last*"]
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[0]),
        })

    def test_one_commit_publishes_both_directions_of_travel(self):
        self.finish_input()
        self.frame(0, 16., 13.)
        self.ramp.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertCountEqual([c.args[0] for c in self.ramp.call_args_list], test_wedge_loop.PATHS)
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")],
                         ["COMMIT", "PASS", 3])
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        for key in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, key), self.get(self.proposed, key))

    def test_reverse_push_writes_both_negative_joint_values(self):
        self.finish_input(reverse=True)
        self.frame(0, -2., 4.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        q = self.get(self.drawing, "coordinates")
        for ref, amount in zip(self.refs, (-2., -6.)):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), amount)

    def test_retreat_preserves_the_raised_part_at_commit(self):
        self.finish_input(retreat=True)
        self.frame(1, 12., 13.)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[1][3])
        self.assertEqual(self.detail("push-frames"), 1)

    def test_failed_vertical_write_rolls_back_the_horizontal_insert(self):
        self.finish_input()
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_changed_ramp_at_identical_extents_fails_before_writes(self):
        self.finish_input()
        path = test_wedge_loop.PATHS[1]
        # The raw scan is unchanged. Only the second plane's intercept differs.
        self.faces[path] = ["RAMP", self.faces[path][1], [22., 13.9, 0.]]
        with self.assertRaisesRegex(ValueError, "PUSH_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_alternate_vertices_on_same_planes_are_valid_on_recheck(self):
        self.finish_input()
        # Opposite vertices still lie on X+2Y=40 and X+2Y=50 in the source.
        for path, point in zip(test_wedge_loop.PATHS, ([32., 4., 10.], [30., 10., 10.])):
            self.faces[path] = ["RAMP", self.faces[path][1], point]
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.assertEqual(self.get(self.g["*ci-check*"], "status"), "PASS")
        self.assertEqual(self.get(self.drawing, "poses"), self.get(self.proposed, "poses"))

    def test_lost_solid_proof_blocks_both_writes(self):
        self.finish_input()
        self.faces[test_wedge_loop.PATHS[0]] = "UNPROVEN"
        with self.assertRaisesRegex(ValueError, "PUSH_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_ceiling_changed_during_final_check_blocks_both_writes(self):
        self.finish_input()
        self.g["c3d-ci-capture"] = Mock(side_effect=[self.g["*ci-source*"], None])
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
