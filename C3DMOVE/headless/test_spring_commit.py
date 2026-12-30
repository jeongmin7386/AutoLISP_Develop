"""Keep the signed cam coordinate and contact constraint through R18 commits."""
from math import pi, tau
from unittest import TestCase

import test_rotary_commit
from lisp import Sym, TRUE
from test_spring_loop import B, FLAT, HOME, PATHS, ROLLER, SpringFixture, height, slide, turn


class SpringCommitTests(SpringFixture, TestCase):
    put = test_rotary_commit.RotaryCommitTests.put
    backend = test_rotary_commit.RotaryCommitTests.backend
    finish_input = test_rotary_commit.RotaryCommitTests.finish_input

    def publish(self, expected):
        self.cylinder.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.proven()
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "SPRING_SUPPORT", 3])
        self.metrics(report, expected)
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
        angle, qy = self.coordinates(self.drawing)
        self.assertAlmostEqual(angle, expected)
        self.assertAlmostEqual(qy, height(self.kind, expected)-HOME[self.kind])

    def test_save_across_three_pi_then_reopen_and_drive_roller_on_falling_branch(self):
        # The displayed rotation is now close to -pi. The committed PIN must
        # still exceed +3*pi and the next CMOVE must recover that revolution.
        seam = 3.*pi
        self.spring(ROLLER, seam-.012)
        self.finish_input([turn(50, seam+.015)], "RETURN")
        self.frame(0, seam+.015)
        self.publish(seam+.015)

        fresh = SpringCommitTests()
        self.addCleanup(fresh.doCleanups)
        fresh.setUp()
        fresh.spring(ROLLER, driver=B, source=self.drawing)
        self.assertAlmostEqual(fresh.original_angle, seam+.015)
        goal = seam+.035
        fresh.finish_input([slide(50, ROLLER, height(ROLLER, goal))], "RETURN")
        fresh.frame(0, goal)
        fresh.publish(goal)

    def return_stroke(self):
        self.spring(FLAT, -tau+.012)
        self.finish_input([turn(50, -tau-.015)], "RETURN")
        self.frame(0, -tau-.015)

    def test_same_displayed_rotation_cannot_authorize_an_extra_revolution(self):
        self.return_stroke()
        angle, _ = self.coordinates(self.proposed)
        q = self.call("c3d-g6-coordinate-write", self.refs[0], angle+tau, self.get(self.proposed, "coordinates"))
        bad = self.put(self.proposed, "coordinates", q)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.assertEqual(self.get(bad, "poses"), self.g["*ci-accepted*"][1])
        self.g["*c3d-pv-last*"] = bad
        with self.assertRaisesRegex(ValueError, "CAM_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_raised_follower_without_penetration_still_loses_spring_contact(self):
        self.return_stroke()
        angle, qy = self.coordinates(self.proposed)
        bad = self.call("c3d-r17-state", self.proposed, angle, HOME[FLAT]+qy+.001)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        with self.assertRaisesRegex(ValueError, "CAM_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_lost_cam_axis_proof_before_save_prevents_all_writes(self):
        self.return_stroke()
        self.cylinders[PATHS[0]] = "UNPROVEN"
        with self.assertRaisesRegex(ValueError, "CAM_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_second_write_failure_restores_negative_turn_and_follower(self):
        self.return_stroke()
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)
