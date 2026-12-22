"""Commit, reopen and reverse Example 14 using the actual R15 motion code."""
from unittest import TestCase

import test_push_commit
from lisp import Sym, TRUE, cons
from test_collision import record
from test_mixed_loop import B, D, PARTS, PATHS, MixedFixture, angle_a, coupled, forward, sample


class MixedCommitTests(MixedFixture, TestCase):
    put = test_push_commit.PushCommitTests.put

    def backend(self, stage, frame):
        if stage == "apply" and self.fault == "fourth":
            self.ops.append((self.get(frame, "operation"), stage))
            proposed = self.get(self.get(frame, "next"), "poses")
            partial = proposed[:3] + self.get(self.before, "poses")[3:]
            self.drawing = self.put(self.drawing, "poses", partial)
            return cons(None, "FOURTH_BLOCK_WRITE")
        return test_push_commit.PushCommitTests.backend(self, stage, frame)

    def finish_input(self, targets, status):
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        samples = [sample(50+40*i, self.driver, v) for i, v in enumerate(targets)]
        self.events(*samples, ["CLICK", "tok", samples[-1][2]+20.])
        self.accepted(len(samples), status)
        self.proposed = self.g["*c3d-pv-last*"]
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[PARTS.index(self.driver)]),
        })

    def publish(self):
        self.lever.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        for i in (0, 2):
            self.assertIn(PATHS[i], [c.args[0] for c in self.lever.call_args_list])
        for i in (1, 3, 4):
            self.box.assert_any_call(PATHS[i])
        report = self.g["*ci-check*"]
        # Pairs of stationary solids need no new check. The final B stroke
        # leaves C, D and the wall unchanged, so it checks seven pairs.
        fixed = 1 + sum(x == y for x, y in zip(self.original, self.coordinates(self.proposed)))
        pairs = 10 - fixed*(fixed-1)//2
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "MIXED_SUPPORT", pairs])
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

    def reopen(self, driver):
        # Re-scan WCS geometry in a clean controller using the exact saved snapshot.
        fresh = MixedCommitTests()
        self.addCleanup(fresh.doCleanups)
        fresh.setUp()
        fresh.mixed(driver=driver, source=self.drawing)
        return fresh

    def test_home_to_wall_then_reopen_d_down_then_reopen_b_down(self):
        self.mixed()
        angles = [.0395*(i+1) for i in range(10)]
        self.finish_input(angles, "STOP")
        self.boundary.assert_called_once()
        for i, a in enumerate(angles[:-1]):
            self.frame(i, forward(a))
        self.frame(9, coupled(29.))
        hit = self.detail("bisection")
        self.assertEqual([self.get(hit, k) for k in ("status", "method", "unit")],
                         ["CLIPPED", "MIXED_SUPPORT", "RAD"])
        self.assertLessEqual(self.get(hit, "width"), self.get(hit, "tolerance"))
        self.assertEqual(self.detail("max-moving"), 4)
        self.publish()

        reverse = self.reopen(D)
        for i in (0, 2):
            self.assertEqual(reverse.boxes[PATHS[i]], "UNPROVEN")
        targets = [29.-.66*(i+1) for i in range(19)] + [15.9]
        reverse.finish_input(targets, "LIMIT")
        for i, y in enumerate(targets):
            reverse.frame(i, coupled(max(16., y)))
        reverse.publish()

        lower = reverse.reopen(B)
        targets = [7.-.4*(i+1) for i in range(12)] + [1.9]
        lower.finish_input(targets, "LIMIT")
        for i, y in enumerate(targets):
            b = max(2., y)
            lower.frame(i, (angle_a(b), b, 0., 16.))
        lower.publish()
        for value, expected in zip(lower.coordinates(lower.drawing), (0., 2., 0., 16.)):
            self.assertAlmostEqual(value, expected)

    def finish_push(self):
        self.mixed(forward(.35))
        self.finish_input([.38], "PUSH")
        self.frame(0, forward(.38))

    def test_fourth_entity_write_failure_restores_both_pins_and_both_sliders(self):
        self.finish_push()
        self.fault = "fourth"
        with self.assertRaisesRegex(ValueError, "FOURTH_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_second_lever_proof_lost_despite_identical_envelope(self):
        self.finish_push()
        self.lever.side_effect = lambda path, angle, pivot: (
            "UNPROVEN" if path == PATHS[2] else self.prove_lever(path, angle, pivot))
        with self.assertRaisesRegex(ValueError, "MIXED_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_collision_off_after_confirmation_prevents_all_writes(self):
        self.finish_push()
        self.g["*ci-mode*"] = "Off"
        with self.assertRaisesRegex(ValueError, "MIXED_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_b_penetrates_c_despite_joint_and_display_receipt_consistency(self):
        self.finish_push()
        a, b, c, d = self.detail("values")
        bad = self.call("c3d-r15-state", self.proposed, [a, b+.001, c, d])
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        with self.assertRaisesRegex(ValueError, "MIXED_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
