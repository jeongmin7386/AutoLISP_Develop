"""Run the R8 close/commit code with a two-pose in-memory drawing backend."""
from unittest import TestCase
from unittest.mock import Mock, patch

import test_push_loop
from test_arrow_loop import tick
from test_collision import record
from lisp import Sym, TRUE, cons


class PushCommitTests(TestCase):
    def setUp(self):
        self.host = h = test_push_loop.PushLoopTests()
        self.addCleanup(h.doCleanups)
        h.setUp()
        h.sliders()
        self.g, self.call, self.get = h.g, h.call, h.get
        self.before = self.drawing = h.source
        self.ops = []
        self.fault = None

    def put(self, obj, name, value):
        return self.call("c3d-put", Sym(name), value, obj)

    def finish_input(self, retreat=False):
        h = self.host
        h.events(tick(30, 0, 10.1), *([tick(50, 0, 10.0)] if retreat else []),
                 ["CLICK", "tok", 70.])
        h.write.assert_not_called()
        for key in ("c3d-pv-commit", "c3d-g6-motion-transact"):
            self.g.pop(key)
        self.g.update({
            "*c3d-jm-token*": None, "c3d-jm-pending-p": lambda: None,
            "vl-symbol-name": str.upper, "c3d-g6b-io": self.backend,
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=h.refs[0]),
        })
        self.proposed = self.g["*c3d-pv-last*"]

    def backend(self, stage, frame):
        if stage == "read":
            return cons(TRUE, self.drawing)
        self.ops.append((self.get(frame, "operation"), stage))
        next_state = self.get(frame, "next")
        if stage == "begin":
            self.drawing = self.put(self.drawing, "open", TRUE)
        elif stage == "apply":
            poses = self.get(next_state, "poses")
            if self.fault == "second":
                # Simulate a failed second entity write *after* moving the driver.
                self.drawing = self.put(self.drawing, "poses",
                    [poses[0], self.get(self.before, "poses")[1]])
                return cons(None, "SECOND_BLOCK_WRITE")
            self.drawing = self.put(self.drawing, "poses", poses)
        elif stage == "publish":
            self.drawing = next_state
        elif stage == "rollback":
            self.drawing = self.get(frame, "last")
        else:
            self.fail(str(stage))
        return [TRUE]

    def test_real_step_and_finish_publish_both_poses_and_signed_coordinates(self):
        self.finish_input()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "pairs")], ["COMMIT", "PASS", 3])
        self.assertEqual(self.get(report, "separating-axis"), [["36/35"], ["38/37"]])
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), 5)
        for field in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, field), self.get(self.proposed, field))

    def test_write_fault_rolls_back_both(self):
        self.finish_input()
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops[-1], ("STEP", "rollback"))
        self.assertEqual(self.drawing, self.before)

    def test_retreat_preserves_follower_and_rechecks_its_wall(self):
        self.finish_input(retreat=True)
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        q = self.get(self.drawing, "coordinates")
        for ref, expected in zip(self.host.refs, (10., .1)):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), expected)
        self.assertEqual(self.get(self.g["*r8-detail*"], "push-frames"), 1)

    def test_source_changing_between_rechecks_fails_before_writing(self):
        self.finish_input()
        self.g["c3d-ci-capture"] = Mock(side_effect=[self.g["*ci-source*"], None])
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertFalse(self.ops)

    def test_box_replaced_in_same_bounds_never_writes(self):
        self.finish_input()
        self.host.box.side_effect = ["BOX", "UNPROVEN"]
        with self.assertRaisesRegex(ValueError, "PUSH_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.assertFalse(self.ops)

    def test_wrong_sequence_blocks_both(self):
        self.finish_input()
        self.g["*ci-accepted*"][0] += 1
        with self.assertRaisesRegex(ValueError, "COLLISION_PREVIEW_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertFalse(self.ops)

    def test_penetration_and_side_swap_are_never_authorized(self):
        a, _b, _walls = self.g["*r8-pair*"]
        for distance in (.0500001, 32.):
            changed = self.call("c3d-r8-advance", self.before, a, [1., 0., 0.], distance)
            with self.assertRaisesRegex(ValueError, "PUSH_FACE_ORDER_INVALID"):
                self.call("c3d-r8-check", self.get(self.before, "poses"),
                          self.get(changed, "poses"), "PREVIEW")
        self.assertFalse(self.ops)

    def test_third_body_cannot_be_exempted_as_a_contact_partner(self):
        a, b, _walls = self.g["*r8-pair*"]
        changed = self.before
        for body, length in ((a, 41.05), (b, 41.)):
            changed = self.call("c3d-r8-advance", changed, body, [1., 0., 0.], length)
        # At 51 and 61 both would be clear of the wall after jumping it.
        chk = self.call("c3d-r8-check", self.get(self.before, "poses"),
                        self.get(changed, "poses"), "PREVIEW")
        self.assertEqual(self.get(chk, "status"), "BOUND_HOLD")
        self.assertIn(["40"], self.get(chk, "pair"))

    def test_disabled_frame_off_multi_leaf_and_unverified_shape_never_enable_pair(self):
        with patch.dict(self.g, {"c3d-r8-enabled-p": lambda: None}):
            self.assertIsNone(self.call("c3d-r8-start"))
        for mode in ("Frame", "Off"):
            with patch.dict(self.g, {"*ci-mode*": mode}):
                self.assertIsNone(self.call("c3d-r8-start"))
        bodies = self.g["*ci-bodies*"]
        with patch.dict(self.g, {"*ci-bodies*": [*bodies, bodies[0]]}):
            self.assertIsNone(self.call("c3d-r8-start"))
        self.host.box.side_effect = ["BOX", "UNPROVEN"]
        self.assertIsNone(self.call("c3d-r8-start"))

    def test_from_example_origins_through_contact_to_wall_and_back(self):
        h = self.host
        h.box.reset_mock()
        h.sliders(0., 20.)
        self.g["*c3d-jm-mask*"] = 0
        a, b, _ = self.g["*r8-pair*"]
        right = [1., 0., 0.]
        for i, (target, phase) in enumerate(((6., "FREE"), (10., "CONTACT"), (15., "PUSH"),
                                             (65., "STOP"), (18., "FREE")), 1):
            h.permit = 0
            previous = self.g["*c3d-pv-last*"]
            x = self.get(self.call("c3d-r8-pose", a, self.get(previous, "poses")), "position")[0]
            proposal = self.call("c3d-r8-advance", previous, a, right, target - x)
            # Stress the preview gate with a step larger than one input budget.
            answer = self.call("c3d-r8-preview", proposal, "A", None, None, None)
            self.assertEqual(answer[1], ["PREVIEW_SHOWN", "tok", i])
            self.g["*c3d-pv-last*"], self.g["*c3d-pv-sequence*"] = answer[0], i
            report = self.g["*r8-detail*"]
            self.assertEqual(self.get(report, "status"), phase)
            x, y = [self.get(report, key)[0] for key in ("driver-pos", "follower-pos")]
            self.assertLessEqual(x + 10, y)
            if phase == "STOP":
                self.assertTrue(19.999 <= x < 20. and 29.999 <= y < 30.)
                stop_y = y
            elif i == 5:
                self.assertAlmostEqual(x, target)
                self.assertEqual(y, stop_y)
            else:
                self.assertEqual((x, y), (target, max(20., target + 10.)))
        self.assertEqual(self.get(report, "push-frames"), 2)
        h.write.assert_not_called()
