"""Exercise R16 commit, rollback and reactivation of three rotated PINs."""
from unittest import TestCase

import test_push_commit
from lisp import Sym, TRUE, cons
from test_collision import record
from test_lever_loop import A, B, C, HOME, PARTS, PATHS, WALL, LeverFixture, forward, lead, reverse, sample


class LeverCommitTests(LeverFixture, TestCase):
    put = test_push_commit.PushCommitTests.put

    def backend(self, stage, frame):
        if stage == "apply" and self.fault == "third":
            self.ops.append((self.get(frame, "operation"), stage))
            proposed = self.get(self.get(frame, "next"), "poses")
            partial = proposed[:2] + self.get(self.before, "poses")[2:]
            self.drawing = self.put(self.drawing, "poses", partial)
            return cons(None, "THIRD_BLOCK_WRITE")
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

    def publish(self, pairs):
        self.lever.reset_mock()
        self.box.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        for path in PATHS[:3]:
            self.assertIn(path, [c.args[0] for c in self.lever.call_args_list])
        self.box.assert_any_call(PATHS[3])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "LEVER_SUPPORT", pairs])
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
        fresh = LeverCommitTests()
        self.addCleanup(fresh.doCleanups)
        fresh.setUp()
        fresh.levers(driver=driver, source=self.drawing)
        return fresh

    def test_wall_then_reopen_c_b_a_in_turn_and_restore_home(self):
        self.levers()
        # Each request fits the normal 40 ms Jog budget. Only the end of
        # each stroke is clipped by the wall or the zero-angle limit.
        targets = [.0399*(i+1) for i in range(13)]
        self.finish_input(targets, "STOP")
        self.boundary.assert_called_once()
        for i, angle in enumerate(targets[:-1]):
            self.frame(i, forward(angle))
        self.frame(12, WALL)
        hit = self.detail("bisection")
        self.assertEqual([self.get(hit, k) for k in ("status", "method", "unit")],
                         ["CLIPPED", "LEVER_SUPPORT", "RAD"])
        self.assertLessEqual(self.get(hit, "width"), self.get(hit, "tolerance"))
        self.assertEqual(self.detail("max-moving"), 3)
        self.publish(6)

        # New CMOVE each time, with exactly the previous FINISH snapshot.
        # The fixed stop stays in the scene. Only pairs with movement count.
        upper = self.reopen(C)
        for path in PATHS[:3]:
            self.assertEqual(upper.boxes[path], "UNPROVEN")
        targets = [WALL[2]-.039*(i+1) for i in range(9)]
        upper.finish_input(targets, "LIMIT")
        for i, angle in enumerate(targets):
            upper.frame(i, reverse(max(0., angle)))
        upper.publish(6)

        middle = upper.reopen(B)
        targets = [lead(0.)-.038*(i+1) for i in range(7)]
        middle.finish_input(targets, "LIMIT")
        for i, angle in enumerate(targets):
            b = max(0., angle)
            middle.frame(i, (lead(b), b, 0.))
        middle.publish(5)

        lower = middle.reopen(A)
        lower.finish_input(targets, "LIMIT")
        for i, angle in enumerate(targets):
            lower.frame(i, (max(0., angle), 0., 0.))
        lower.publish(3)
        self.assertEqual(lower.coordinates(lower.drawing), HOME)

    def finish_push(self):
        self.levers(forward(.46))
        self.finish_input([.49], "PUSH")
        self.frame(0, forward(.49))

    def test_third_insert_write_failure_rolls_back_two_rotations_and_all_coordinates(self):
        self.finish_push()
        self.fault = "third"
        with self.assertRaisesRegex(ValueError, "THIRD_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)

    def test_middle_lever_proof_lost_despite_identical_bounds(self):
        self.finish_push()
        self.lever.side_effect = lambda path, angle, pivot: (
            "UNPROVEN" if path == PATHS[1] else self.prove_lever(path, angle, pivot))
        with self.assertRaisesRegex(ValueError, "LEVER_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_collision_off_after_confirmation_prevents_every_write(self):
        self.finish_push()
        self.g["*ci-mode*"] = "Off"
        with self.assertRaisesRegex(ValueError, "LEVER_MODE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_b_tip_inside_c_despite_matching_rotations_and_preview_receipt(self):
        self.finish_push()
        a, b, c = self.detail("values")
        bad = self.call("c3d-r16-state", self.proposed, [a, b+.001, c])
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.g["*c3d-pv-last*"] = bad
        self.g["*ci-accepted*"] = [self.g["*c3d-pv-sequence*"], self.get(bad, "poses")]
        with self.assertRaisesRegex(ValueError, "LEVER_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])
