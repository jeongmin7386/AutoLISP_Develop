"""Save and re-arm both R17 cam configurations with the original WCS solids."""
from unittest import TestCase

import test_rotary_commit
from lisp import Sym, TRUE
from test_cam_loop import (
    B, FLAT, FLOOR, HOME, LIMIT, PATHS, ROLLER, CamFixture, angle_at, height, slide, turn,
)


class CamCommitTests(CamFixture, TestCase):
    put = test_rotary_commit.RotaryCommitTests.put
    backend = test_rotary_commit.RotaryCommitTests.backend
    finish_input = test_rotary_commit.RotaryCommitTests.finish_input

    def publish(self):
        self.cylinder.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.proven()
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "CAM_SUPPORT", 3])
        angle, qy = self.coordinates(self.proposed)
        self.metrics(report, angle, HOME[self.kind]+qy)
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), self.get(self.before, "serial")+2)
        for field in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, field), self.get(self.proposed, field))
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[-1][3])

    def round_trip(self, kind):
        self.cam(kind)
        count, reverse_count, step = (22, 7, .48) if kind == FLAT else (24, 9, .41)
        angles = [.0395*(i+1) for i in range(count)]
        self.finish_input([turn(50+40*i, a) for i, a in enumerate(angles)], "STOP")
        self.boundary.assert_called_once()
        for i, angle in enumerate(angles[:-1]):
            self.frame(i, angle, max(HOME[kind], height(kind, angle)))
        wall = angle_at(kind, LIMIT[kind])
        self.frame(count-1, wall, LIMIT[kind])
        self.publish()

        # Fresh CMOVE re-identifies the rotated eccentricity from the saved
        # poses and world cylinders, then drives the same PIN from B.
        rev = CamCommitTests()
        self.addCleanup(rev.doCleanups)
        rev.setUp()
        rev.cam(kind, driver=B, source=self.drawing)
        self.assertAlmostEqual(rev.original_angle, wall)
        targets = [LIMIT[kind]-step*(i+1) for i in range(reverse_count)]
        rev.finish_input([slide(50+40*i, kind, y) for i, y in enumerate(targets)], "LIMIT")
        for i, y in enumerate(targets[:-1]):
            rev.frame(i, angle_at(kind, y), y)
        rev.frame(reverse_count-1, 0., FLOOR[kind])
        rev.publish()
        angle, qy = rev.coordinates(rev.drawing)
        self.assertAlmostEqual(angle, 0.)
        self.assertAlmostEqual(qy, FLOOR[kind]-HOME[kind])

    def test_flat_from_home_to_wall_reopen_then_lower_to_zero(self):
        self.round_trip(FLAT)

    def test_roller_from_home_to_wall_reopen_then_lower_to_zero(self):
        self.round_trip(ROLLER)

    def finish_push(self, kind):
        self.cam(kind, .5, height(kind, .5))
        self.finish_input([turn(50, .53)], "PUSH")
        self.frame(0, .53, height(kind, .53))

    def test_roller_proof_lost_despite_matching_envelope_blocks_transaction(self):
        self.finish_push(ROLLER)
        self.cylinders[PATHS[1]] = "UNPROVEN"
        with self.assertRaisesRegex(ValueError, "CAM_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_roller_inside_cam_despite_matching_poses_coordinates_and_receipt(self):
        self.finish_push(ROLLER)
        bad = self.call("c3d-r17-state", self.proposed, .53, height(ROLLER, .53)-.001)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        with self.assertRaisesRegex(ValueError, "CAM_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_collision_off_after_display_confirmation_prevents_both_writes(self):
        self.finish_push(FLAT)
        self.g["*ci-mode*"] = "Off"
        with self.assertRaisesRegex(ValueError, "CAM_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_failed_follower_write_restores_cam_rotation_and_coordinates(self):
        self.finish_push(ROLLER)
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)
