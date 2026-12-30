"""Check actual R9 frame routing at the size limits and across legacy modes."""
from unittest import TestCase
from unittest.mock import patch

import test_chain_loop as chain
import test_push_loop
from test_arrow_loop import tick
from lisp import TRUE
from test_collision import record


class ChainGuards(chain.ChainFixture, TestCase):
    def test_all_sixteen_poses_and_warning_share_a_single_receipt(self):
        parts = tuple(chr(65+i) for i in range(16))
        handles = tuple(f'{i+128:X}' for i in range(16))
        paths = tuple(h+'/1' for h in handles)
        origins = tuple(-125. + 11.*i for i in range(16))
        self.box.side_effect = dict.fromkeys(paths, "BOX").__getitem__
        with patch.multiple(chain, PARTS=parts, HANDLES=handles, PATHS=paths, ORIGINS=origins):
            self.sliders(origins)
            self.events(tick(30, 0, -90.), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", paths[-1], "42"))
        self.assertEqual(self.detail("chain-frames"), 1)
        self.assertEqual(self.detail("max-moving"), 16)
        self.assertEqual(self.get(self.g["*ci-check*"], "pairs"), 136)
        rows = self.draws[0][3]
        self.assertEqual([r[0] for r in rows], list(handles))
        for i, row in enumerate(rows):
            self.assertTrue(49.999 <= row[1] + (15-i)*10 < 50.)
        self.assertEqual(self.call("c3d-g6-motion-check", self.g["*c3d-pv-last*"]), TRUE)

    def test_roundoff_at_an_inner_face_cannot_cascade_back_through_the_driver(self):
        # Translation of 16 exactly touching boxes. IEEE rounding at the
        # coordinate sign change can force a correction on 12+ predecessors.
        parts = tuple(chr(65+i) for i in range(16))
        handles = tuple(f'{i+128:X}' for i in range(16))
        paths = tuple(h+'/1' for h in handles)
        origins = tuple(-125. + 10.*i for i in range(16))
        self.box.side_effect = dict.fromkeys(paths, "BOX").__getitem__
        with patch.multiple(chain, PARTS=parts, HANDLES=handles, PATHS=paths, ORIGINS=origins):
            self.sliders(origins)
        bodies = self.g["*r9-chain*"][0]
        for travel in (0.22946360492973633, 0.15131231962886926):
            with self.subTest(travel=travel):
                plan = record(distances=[travel]*16, drive=travel)
                proposed, corrected = self.call("c3d-r9-fit", bodies, [1., 0., 0.], plan)
                for delta in self.get(corrected, "distances"):
                    self.assertTrue(travel - 1.e-6 <= delta <= travel)
                check = self.call("c3d-r9-check", self.get(self.source, "poses"),
                                  self.get(proposed, "poses"), "PREVIEW")
                self.assertEqual(self.get(check, "status"), "PASS")

    def test_r8_pair_with_new_show_and_boundary_exports(self):
        self.box.side_effect = dict.fromkeys(("36/35", "38/37"), "BOX").__getitem__
        test_push_loop.PushLoopTests.sliders(self, 19.95, 29.95)
        self.call("c3d-r9-start")
        self.assertIsNone(self.g["*r9-chain*"])
        self.assertTrue(self.g["*r8-pair*"])
        self.events(tick(30, 0, 20.2), ["CLICK", "tok", 50.])
        self.assertEqual(self.detail("status"), "STOP")
        self.assertEqual(self.detail("push-frames"), 1)
        self.assertEqual(self.detail("follower"), "B")
        self.boundary.assert_called_once()
        self.assertEqual(len(self.boundary.call_args.args[3]), 2)

    def test_mode_and_enable_flags_never_reuse_a_chain(self):
        self.sliders()
        for mode in ("Off", "Frame"):
            with patch.dict(self.g, {"*ci-mode*": mode}):
                self.assertIsNone(self.call("c3d-r9-start"))
                self.assertIsNone(self.g["*r9-chain*"])
        self.call("c3d-r8-enable", None)
        self.assertIsNone(self.call("c3d-r9-start"))
        self.assertIsNone(self.g["*r9-chain*"])

    def test_positive_clearance_and_rejected_preexisting_motion(self):
        self.g["*ci-margin*"] = 2.
        self.sliders()
        third = self.g["*r9-chain*"][0][-1]
        wrong = self.call("c3d-r8-advance", self.source, third, [1., 0., 0.], 1.)
        wrong = self.call("c3d-r8-advance", wrong, self.g["*r9-chain*"][0][0], [1., 0., 0.], 2.)
        self.assertEqual(self.call("c3d-r9-preview", wrong, "A", None, None, None)[1],
                         ["COLLISION_HOLD", "PUSH_REQUEST_UNVERIFIED"])
        self.events(tick(30, 0, 31.), ["CLICK", "tok", 50.])
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("max-moving"), 1)
        self.assertEqual(self.detail("push-frames"), 0)
        self.assertTrue(7.999 <= self.draws[0][3][0][1] < 8.)
        self.assertEqual(self.detail("distances")[1:], [0., 0.])
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *chain.PATHS[:2]))

    def test_gap_proof_rejects_order_inversion_and_external_wall_crossing(self):
        self.sliders()
        before = self.get(self.source, "poses")
        bodies, _ = self.g["*r9-chain*"]
        wrong = self.call("c3d-r8-advance", self.source, bodies[0], [1., 0., 0.], 35.)
        with self.assertRaisesRegex(ValueError, "PUSH_FACE_ORDER_INVALID"):
            self.call("c3d-r9-check", before, self.get(wrong, "poses"), "PREVIEW")
        jumped = self.source
        for part in bodies:
            jumped = self.call("c3d-r8-advance", jumped, part, [1., 0., 0.], 90.)
        report = self.call("c3d-r9-check", before, self.get(jumped, "poses"), "PREVIEW")
        self.assertEqual(self.get(report, "status"), "BOUND_HOLD")
        self.assertIn(["42"], self.get(report, "pair"))
        self.assertFalse(self.call("c3d-r9-verify-pair", bodies[0], bodies[1]))
