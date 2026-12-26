"""Drive the R7 WORLD slider through the real preview loop and ABI 17 receipts."""
from math import hypot, radians
from unittest import TestCase
from unittest.mock import Mock

import test_arrow_loop
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_collision import record


START = 7.95  # 10-unit cube, wall at 20, On gap 2. One tick crosses X=8.


class BoundaryLoopTests(TestCase):
    get = test_arrow_loop.ArrowLoopTests.get

    def setUp(self):
        test_arrow_loop.ArrowLoopTests.setUp(self)
        initial = self.g["*c3d-pv-last*"]
        model = self.get(initial, "model")
        joint = self.get(model, "joints")[0]
        self.ref = self.call("c3d-g6-coordinate-ref", joint, "LINEAR")
        q = self.call("c3d-g6-coordinate-write", self.ref, START, self.get(initial, "coordinates"))
        pose = self.call("c3d-g6-joint-relative-target", joint, q)
        self.source = record(model=model, poses=[cons("A", pose)], coordinates=q, serial=1)
        bound = [record(id="A", handle="36", pose=pose)]
        self.g.update({
            "substr": lambda s, i, n: s[i-1:i-1+n],
            "vl-string-search": lambda part, s: s.index(part) if part in s else None,
        })
        scene = self.call("c3d-ci22-decode", [
            "OK", 0, ["36/35", [START, 0., 0.], [START + 10., 10., 10.]],
            ["38", [20., 0., 0.], [30., 10., 10.]]], ["36"])
        self.boundary = Mock(side_effect=lambda tok, seq, *_: ["BOUNDARY_SHOWN", tok, seq, "SHOWN"])
        self.alert = Mock(side_effect=lambda tok, seq, *_: ["ALERT_SHOWN", tok, seq])
        pick = [START, 10., 0.]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part="A", local=[0., 10., 0.], origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
            "c3d_pv_boundary_17": self.boundary, "c3d_pv_alert_17": self.alert,
        })

    def events(self, *events):
        self.poll.side_effect = [self.rebase, *events]
        try:
            self.assertEqual(self.call("c3d-jm-events-run", self.start), [TRUE])
            self.assertEqual(self.poll.call_count, len(events) + 1)
        finally:
            self.write.assert_not_called()
            self.assertEqual(self.get(self.g["*sm-g6-state*"], "last"), self.source)

    def clipped(self, mask):
        self.boundary.assert_called_once()
        self.alert.assert_not_called()
        token, seq, actual_mask, rows, kind, a, b, *box = self.boundary.call_args.args
        self.assertEqual((token, seq, actual_mask, kind, a, b),
                         ("tok", 1, mask, "BOUND_HOLD", "36/35", "38"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "36")
        x = rows[0][1]
        self.assertTrue(7.999 <= x < 8., x)
        hold = self.g["*ci-hold*"]
        self.assertEqual(self.get(hold, "status"), "BOUND_HOLD")
        self.assertEqual(self.get(hold, "alert"), "SHOWN")
        self.assertEqual(self.get(hold, "marker"), "BOUND")
        self.assertEqual(self.get(self.g["*ci-check*"], "status"), "PASS")
        bracket = self.get(hold, "bisection")
        self.assertEqual(self.get(bracket, "status"), "CLIPPED")
        safe, blocked = self.get(bracket, "safe"), self.get(bracket, "blocked")
        self.assertAlmostEqual(START + safe, x)
        self.assertGreaterEqual(START + blocked, 8. - 1.e-8)
        self.assertAlmostEqual(blocked - safe, self.get(bracket, "width"))
        self.assertTrue(0. < self.get(bracket, "width") <= .001)
        # The marker spans the facing surfaces at the first rejected bracket.
        self.assertEqual(len(box), 6)
        for coord, expected in zip(box, (START + blocked + 10., 0., 0., 20., 10., 10.)):
            self.assertAlmostEqual(coord, expected)
        return x

    def displayed(self, seq, x):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        last = self.g["*c3d-pv-last*"]
        poses = self.get(last, "poses")
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        pose = self.call("c3d-g6-data-pose", "A", poses)
        self.assertAlmostEqual(self.get(pose, "position")[0], x)
        self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", self.ref,
                                         self.get(last, "coordinates")), x)
        frame = self.get(self.g["*c3d-jm-diagnostic*"], "last-frame")
        self.assertEqual(self.get(frame, "status"), "PREVIEW_SHOWN")

    def test_held_arrow_clips_once_and_enter_confirms_only_displayed_pose(self):
        self.events(tick(30, 2, START), tick(50, 2, START), tick(70, 2, START),
                    tick(90, 0, START), ["CONFIRM_WAIT", "tok", 110.],
                    ["CONFIRM_WAIT", "tok", 2110.], ["CLICK", "tok", 2130.])
        self.displayed(1, self.clipped(2))
        self.show.assert_not_called()
        self.confirm.assert_called_once_with("tok", 1)
        self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", 1])

    def test_arrow_release_and_reverse_retreat_on_first_tick(self):
        self.events(tick(30, 2, START), tick(50, 2, START), tick(70, 0, START),
                    tick(90, 1, START), tick(110, 0, START), ["CLICK", "tok", 130.])
        clipped = self.clipped(2)
        self.show.assert_called_once()
        tok, seq, mask, rows = self.show.call_args.args
        self.assertEqual((tok, seq, mask), ("tok", 2, 1))
        self.assertAlmostEqual(rows[0][1], clipped - hypot(START, 10.) * radians(30) * .020)
        self.displayed(2, rows[0][1])
        self.confirm.assert_called_once_with("tok", 2)

    def test_mouse_push_latches_and_first_small_reverse_releases(self):
        self.events(tick(30, 0, 8.3), tick(50, 0, 10.), tick(70, 0, 15.),
                    tick(90, 0, 20.), tick(110, 0, 19.9), ["CLICK", "tok", 130.])
        clipped = self.clipped(0)
        self.show.assert_called_once()
        tok, seq, mask, rows = self.show.call_args.args
        self.assertEqual((tok, seq, mask), ("tok", 2, 0))
        self.assertAlmostEqual(rows[0][1], clipped - .1)
        self.displayed(2, rows[0][1])
        self.confirm.assert_called_once_with("tok", 2)

    def test_escape_during_enter_wait_keeps_clipped_pose_unconfirmed(self):
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 2, START), tick(50, 0, START), ["CONFIRM_WAIT", "tok", 70.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 90.])
        self.displayed(1, self.clipped(2))
        self.assertIsNone(self.g["*c3d-pv-confirmed*"])
        self.confirm.assert_not_called()
        self.show.assert_not_called()

    def test_stale_boundary_receipt_cannot_advance_or_confirm(self):
        self.boundary.side_effect = [["BOUNDARY_SHOWN", "tok", 0, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 2, START), tick(50, 0, START), ["CLICK", "tok", 70.])
        self.boundary.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.confirm.assert_not_called()
        self.show.assert_not_called()

    def test_changed_input_during_display_leaves_same_sequence_for_retry(self):
        self.boundary.side_effect = [["STOP", "INPUT_CHANGED"],
                                     ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        self.events(tick(30, 2, START), tick(50, 2, START), tick(70, 0, START),
                    ["CLICK", "tok", 90.])
        self.assertEqual(self.boundary.call_count, 2)
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.assertTrue(7.999 <= retry.args[3][0][1] < 8.)
        self.displayed(1, retry.args[3][0][1])
        self.confirm.assert_called_once_with("tok", 1)
        self.show.assert_not_called()
