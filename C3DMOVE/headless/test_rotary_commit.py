"""Reopen a committed rotary motion and drive the mechanism from the slider."""
from unittest import TestCase

import test_push_commit
from lisp import Sym, TRUE
from test_collision import record
from test_rotary_loop import A, B, PATHS, RotaryFixture, angle_at, height, slider, tip


class RotaryCommitTests(RotaryFixture, TestCase):
    put = test_push_commit.PushCommitTests.put
    backend = test_push_commit.PushCommitTests.backend

    def finish_input(self, samples, status):
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        self.events(*samples, ["CLICK", "tok", samples[-1][2]+20.])
        self.accepted(len(samples), status)
        self.proposed = self.g["*c3d-pv-last*"]
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[0 if self.driver == A else 1]),
        })

    def publish(self):
        self.lever.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.lever.assert_called()
        self.assertEqual(self.lever.call_args.args[0], PATHS[0])
        self.assertAlmostEqual(self.lever.call_args.args[1], self.original_angle)
        for path in PATHS[1:]:
            self.box.assert_any_call(path)
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "ROTARY_SUPPORT", 3])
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

    def test_from_home_to_clipped_wall_then_fresh_slider_command_back_to_zero(self):
        self.rotary()
        # One mouse sample per real 40 ms input budget, below the angle cap.
        stroke = [tip(50+40*i, .0395*(i+1)) for i in range(21)]
        self.finish_input(stroke, "STOP")
        self.boundary.assert_called_once()
        for i in range(len(stroke)-1):
            angle = .0395*(i+1)
            self.frame(i, angle, max(8., height(angle)))
        self.frame(20, angle_at(16.), 16.)
        self.publish()

        # New controller, fresh WCS scan, exact model/poses/coordinates and
        # serial from FINISH. The rotated lever now fails ordinary BOX_8.
        reverse = RotaryCommitTests()
        self.addCleanup(reverse.doCleanups)
        reverse.setUp()
        reverse.rotary(driver=B, source=self.drawing)
        reverse.assertEqual(reverse.boxes[PATHS[0]], "UNPROVEN")
        reverse.assertAlmostEqual(reverse.original_angle, angle_at(16.))
        targets = [16. - .84*(i+1) for i in range(16)] + [1.9]
        reverse.finish_input([slider(50+40*i, y) for i, y in enumerate(targets)], "LIMIT")
        for i, y in enumerate(targets[:-1]):
            reverse.frame(i, angle_at(y), y)
        reverse.frame(16, 0., 2.)
        reverse.publish()
        q = reverse.get(reverse.drawing, "coordinates")
        for ref, value in zip(reverse.refs, (0., -6.)):
            reverse.assertAlmostEqual(reverse.call("c3d-g6-coordinate-value", ref, q), value)

    def test_local_lever_proof_lost_at_identical_bounds_prevents_both_writes(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        self.lever.side_effect = lambda *_: "UNPROVEN"
        with self.assertRaisesRegex(ValueError, "ROTARY_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
        self.assertEqual(self.drawing, self.before)

    def test_failed_slider_write_restores_insert_rotation_and_both_coordinates(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_collision_off_cannot_skip_rotary_guard_after_confirmation(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        self.g["*ci-mode*"] = "Off"
        with self.assertRaisesRegex(ValueError, "ROTARY_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_changed_support_profile_invalidates_receipt_before_any_write(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        self.g["*r14-profile*"] = [19., 2., 0., 16.]
        with self.assertRaisesRegex(ValueError, "ROTARY_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_angular_coordinate_changed_while_pose_and_receipt_match(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        q = self.call("c3d-g6-coordinate-write", self.refs[0], .54, self.get(self.proposed, "coordinates"))
        self.g["*c3d-pv-last*"] = self.put(self.proposed, "coordinates", q)
        with self.assertRaisesRegex(ValueError, "PREVIEW_COMMIT_CONSTRAINT"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_consistent_coordinates_and_receipt_cannot_authorize_penetration(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        bad = self.call("c3d-r14-state", self.proposed, .54, height(.53))
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        with self.assertRaisesRegex(ValueError, "ROTARY_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_setting_changed_during_final_source_scan_blocks_the_transaction(self):
        self.rotary(.5, height(.5))
        self.finish_input([tip(50, .53)], "PUSH")
        captures = []

        def capture(bound):
            captures.append(bound)
            if len(captures) == 2:
                self.g["*c3d-ci-setting*"] = ["modelspace", "On", 1.]
            return self.g["*ci-source*"]

        self.g["c3d-ci-capture"] = capture
        with self.assertRaisesRegex(ValueError, "ROTARY_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(len(captures), 2)
        self.assertEqual(self.ops, [])
