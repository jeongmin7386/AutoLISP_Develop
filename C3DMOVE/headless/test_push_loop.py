"""R8 assembly, island planner, two-body preview, input and receipt integration."""
from math import hypot, radians
from unittest import TestCase
from unittest.mock import Mock, patch

import test_arrow_loop
from lisp import TRUE, cons
from support import push_core
from test_arrow_loop import tick
from test_collision import record


class PushLoopTests(TestCase):
    get = test_arrow_loop.ArrowLoopTests.get

    def setUp(self):
        # Borrow only the host adapters, not the R7 runtime or test methods.
        with patch.object(test_arrow_loop, "orbit_core", push_core):
            test_arrow_loop.ArrowLoopTests.setUp(self)
        self.draws, self.replies = [], []
        self.show.side_effect = self.draw
        self.boundary = Mock(side_effect=self.draw)
        self.alert = Mock(side_effect=self.mark)
        self.box = Mock(side_effect={"36/35": "BOX", "38/37": "BOX", "40": "BOX"}.__getitem__)
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm"):
            self.g[name + "_18"] = self.g.pop(name + "_17")
        self.g.update({
            "princ": lambda *args: None, "substr": lambda s, i, n: s[i-1:i-1+n],
            "vl-string-search": lambda part, s: s.index(part) if part in s else None,
            "c3d_ci22_box_6": self.box, "c3d_pv_alert_18": self.alert,
            "c3d_pv_boundary_18": self.boundary, "c3d-r8-enabled-p": lambda: TRUE,
            "*ci-margin*": 0., "*r8-pair*": None, "*r8-detail*": None,
        })

    def draw(self, tok, seq, mask, rows, *marker):
        # A SHOW consumes the current TICK. A standalone ALERT immediately
        # afterwards would fail Bridge.Permit, even with the same mask.
        self.assertEqual(mask, self.permit)
        self.permit = None
        self.draws.append((tok, seq, mask, rows))
        if self.replies:
            return self.replies.pop(0)
        if marker:
            self.assertEqual(len(marker), 9)
            return ["BOUNDARY_SHOWN", tok, seq, "SHOWN"]
        return ["PREVIEW_SHOWN", tok, seq]

    def mark(self, tok, seq, mask, *_):
        self.assertEqual(mask, self.permit)
        return ["ALERT_SHOWN", tok, seq]

    def sliders(self, a=9.95, b=20., driver="A", follow_limit=None):
        # Registration at X=0 and X=20. Start this drag after some prior
        # travel, so neither captured WCS bounds nor q can be used as deltas.
        zero, axis, second = [0., 0., 0.], [1., 0., 0.], [20., 0., 0.]
        rest = [cons("A", self.call("c3d-g6-world-pose")),
                cons("B", self.call("c3d-g6-pose", second, self.call("c3d-g6-mat3-identity")))]
        joints = []
        for part, anchor in (("A", zero), ("B", second)):
            reg = self.call("c3d-g6-joint-create", "J" + part, 1, "SLIDER", "WORLD", part,
                            rest, anchor, axis, zero, axis)
            joints.append(self.get(reg, "joint"))
        self.refs = [self.call("c3d-g6-coordinate-ref", j, "LINEAR") for j in joints]
        relations = None
        if follow_limit is not None:
            limit = self.call("c3d-g6-relation-create", "L", 1, "LIMIT", self.refs[1],
                              None, None, None, None, follow_limit, joints)
            relations = [self.get(limit, "relation")]
        assembly = self.call("c3d-g6-assembly-create", 1, rest, None, joints, relations)
        model, q = self.get(assembly, "model"), self.get(assembly, "coordinates")
        for ref, value in zip(self.refs, (a, b - 20.)):
            q = self.call("c3d-g6-coordinate-write", ref, value, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="demo", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=part, handle=handle, pose=self.call("c3d-g6-data-pose", part, poses))
                 for part, handle in (("A", "36"), ("B", "38"))]
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            ["36/35", [a, 0., 0.], [a+10., 10., 10.]],
            ["38/37", [b, 0., 0.], [b+10., 10., 10.]],
            ["40", [40., 0., 0.], [50., 10., 10.]]], ["36", "38"])
        pick = [a if driver == "A" else b, 10., 0.]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=[0., 10., 0.], origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r8-start")
        self.assertTrue(self.g["*r8-pair*"])
        self.assertEqual(self.get(self.g["*r8-detail*"], "driver"), driver)
        self.assertCountEqual([call.args[0] for call in self.box.call_args_list], ["36/35", "38/37"])

    def events(self, *events):
        def inputs():
            for event in (self.rebase, *events):
                self.permit = event[4] if event[0] == "TICK" else None
                yield event

        self.poll.side_effect = inputs()
        try:
            self.assertEqual(self.call("c3d-jm-events-run", self.start), [TRUE])
            self.assertEqual(self.poll.call_count, len(events) + 1)
        finally:
            self.write.assert_not_called()
            self.assertEqual(self.get(self.g["*sm-g6-state*"], "last"), self.source)

    def frame(self, index, mask, a, b):
        tok, serial, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, serial, actual_mask), ("tok", index+1, mask))
        self.assertEqual([r[0] for r in rows], ["36", "38"])
        self.assertAlmostEqual(rows[0][1], a, places=6)
        self.assertAlmostEqual(rows[1][1], b, places=6)
        self.assertLessEqual(rows[0][1] + 10., rows[1][1] + 1.e-8)
        self.assertLessEqual(rows[1][1] + 10., 40. + 1.e-8)

    def wall_stop(self, mask):
        # The pair can share a face. The wall still uses R7's strict sweep.
        self.boundary.assert_called_once()
        b = self.boundary.call_args.args[3][1][1]
        self.assertTrue(29.999 <= b < 30., b)
        self.frame(0, mask, b - 10., b)
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", "38/37", "40"))
        return b

    def accepted(self, seq, status, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[-1][3])
        for part, ref, base in zip(("A", "B"), self.refs, (0., 20.)):
            pose = self.call("c3d-g6-data-pose", part, poses)
            value = self.call("c3d-g6-coordinate-value", ref, q)
            self.assertAlmostEqual(self.get(pose, "position")[0], base + value)
        self.assertEqual(self.get(self.g["*r8-detail*"], "status"), status)
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])

    def test_first_arrow_consumes_gap_then_held_key_pushes_both_until_enter(self):
        self.sliders()
        self.events(tick(30, 2, 9.95), tick(50, 2, 9.95), tick(70, 2, 9.95),
                    tick(90, 0, 9.95), ["CONFIRM_WAIT", "tok", 110.], ["CLICK", "tok", 130.])
        step = hypot(9.95, 10.) * radians(30) * .020
        self.assertEqual(self.show.call_count, 3)
        for i in range(3):
            a = 9.95 + (i+1) * step
            self.frame(i, 2, a, a + 10.)
        self.accepted(3, "PUSH")
        for key in ("drive", "follow"):
            self.assertAlmostEqual(self.get(self.g["*r8-detail*"], key), step)
        self.alert.assert_not_called()

    def test_mouse_approach_push_then_retreat_does_not_pull_follower(self):
        self.sliders()
        self.events(tick(30, 0, 9.98), tick(50, 0, 10.1), tick(70, 0, 10.22),
                    tick(90, 0, 10.12), tick(110, 0, 10.19), ["CLICK", "tok", 130.])
        expected = [(9.98, 20.), (10.1, 20.1), (10.22, 20.22), (10.12, 20.22), (10.19, 20.22)]
        self.assertEqual(self.show.call_count, len(expected))
        for i, (a, b) in enumerate(expected):
            self.frame(i, 0, a, b)
        self.accepted(5, "FREE")
        self.assertAlmostEqual(self.get(self.g["*r8-detail*"], "follow"), 0.)
        self.alert.assert_not_called()

    def test_exact_contact_moves_just_the_driver(self):
        self.sliders(9.875)
        self.events(tick(30, 0, 10.), ["CLICK", "tok", 50.])
        self.show.assert_called_once()
        self.frame(0, 0, 10., 20.)
        self.accepted(1, "CONTACT")
        self.assertEqual(self.get(self.g["*r8-detail*"], "follow"), 0.)
        self.alert.assert_not_called()

    def test_selecting_second_slider_pushes_first_to_the_left(self):
        self.sliders(driver="B")
        self.events(tick(30, 0, 19.9), tick(50, 0, 19.8), ["CLICK", "tok", 70.])
        self.assertEqual(self.show.call_count, 2)
        self.frame(0, 0, 9.9, 19.9)
        self.frame(1, 0, 9.8, 19.8)
        self.accepted(2, "PUSH")
        self.alert.assert_not_called()

    def test_follower_limit_stops_both_without_a_wall_hit(self):
        self.sliders(follow_limit=.07)
        self.events(tick(30, 2, 9.95), tick(50, 2, 9.95), tick(70, 0, 9.95), ["CLICK", "tok", 90.])
        self.show.assert_called_once()
        self.frame(0, 2, 10.07, 20.07)
        self.accepted(1, "LIMIT")
        self.alert.assert_not_called()

    def test_positive_clearance_never_pushes_follower(self):
        self.g["*ci-margin*"] = 2.
        self.sliders(7.95)
        self.events(tick(30, 0, 8.1), tick(50, 0, 15.), ["CLICK", "tok", 70.])
        self.show.assert_not_called()
        self.boundary.assert_called_once()
        a = self.boundary.call_args.args[3][0][1]
        self.assertTrue(7.999 <= a < 8., a)
        self.frame(0, 0, a, 20.)
        self.accepted(1, "STOP")
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", "36/35", "38/37"))

    def test_wall_shows_one_atomic_partial_step_and_marker(self):
        self.sliders(19.95, 29.95)
        self.events(tick(30, 2, 19.95), tick(50, 2, 19.95), tick(70, 2, 19.95),
                    tick(90, 0, 19.95), ["CLICK", "tok", 110.])
        self.show.assert_not_called()
        b = self.wall_stop(2)
        self.accepted(1, "STOP")
        for key in ("drive", "follow"):
            self.assertAlmostEqual(self.get(self.g["*r8-detail*"], key), b - 29.95)
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "SHOWN")

    def test_existing_wall_limit_only_marks_last_display_without_advancing(self):
        self.sliders(19.9999, 29.9999)
        self.events(tick(30, 2, 19.9999), tick(50, 2, 19.9999), tick(70, 0, 19.9999),
                    ["CLICK", "tok", 90.])
        self.assertEqual(self.draws, [])
        self.alert.assert_called_once()
        self.assertEqual(self.alert.call_args.args[:6], ("tok", 0, 2, "BOUND_HOLD", "38/37", "40"))
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.confirm.assert_called_once_with("tok", 0)

    def test_wall_interruption_retries_same_pose_and_marker_on_fresh_tick(self):
        self.sliders(19.95, 29.95)
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 2, 19.95), tick(50, 2, 19.95), tick(70, 0, 19.95),
                    ["CLICK", "tok", 90.])
        self.show.assert_not_called()
        self.alert.assert_not_called()
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.assertEqual(self.get(self.g["*r8-detail*"], "push-frames"), 1)
        self.accepted(1, "STOP")

    def test_wall_marker_unavailable_keeps_acknowledged_pair(self):
        self.sliders(19.95, 29.95)
        self.replies = [["BOUNDARY_SHOWN", "tok", 1, "UNAVAILABLE"]]
        self.events(tick(30, 0, 20.1), ["CLICK", "tok", 50.])
        self.wall_stop(0)
        self.accepted(1, "STOP")
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "UNAVAILABLE")

    def test_partial_wall_move_requires_exact_pair_receipt(self):
        self.sliders(19.95, 29.95)
        self.replies = [["BOUNDARY_SHOWN", "tok", 0, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 0, 20.1), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.confirm.assert_not_called()

    def test_cancel_during_partial_wall_display_leaves_both_unconfirmed(self):
        self.sliders(19.95, 29.95)
        self.replies = [["CANCEL", "USER_CANCELLED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 20.1), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertEqual(self.get(self.g["*r8-detail*"], "status"), "READY")
        self.assertIsNone(self.g["*ci-accepted*"])
        self.confirm.assert_not_called()

    def test_mouse_wall_overtravel_is_consumed_before_first_reverse_tick(self):
        self.sliders(19.95, 29.95)
        self.events(tick(30, 0, 20.3), tick(50, 0, 22.), tick(70, 0, 25.),
                    tick(90, 0, 24.9), ["CLICK", "tok", 110.])
        self.show.assert_called_once()
        b = self.wall_stop(0)
        self.frame(1, 0, b - 10.1, b)
        self.accepted(2, "FREE")

    def test_escape_after_push_does_not_confirm_or_write_either_part(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 10.1), ["CONFIRM_WAIT", "tok", 50.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 0, 10.1, 20.1)
        self.accepted(1, "PUSH", confirmed=False)

    def test_interrupted_show_retries_both_parts_from_unchanged_source(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 2, 9.95), tick(50, 2, 9.95), tick(70, 0, 9.95), ["CLICK", "tok", 90.])
        self.assertEqual(self.show.call_count, 2)
        first, retry = self.show.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "PUSH")
        self.alert.assert_not_called()

    def test_stale_receipt_for_pair_cannot_advance_or_confirm(self):
        self.sliders()
        self.replies = [["PREVIEW_SHOWN", "tok", 0]]
        with self.assertRaisesRegex(ValueError, "PREVIEW_SHOW|RECEIPT_INVALID"):
            self.events(tick(30, 0, 10.1), ["CLICK", "tok", 50.])
        self.show.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.confirm.assert_not_called()
        self.alert.assert_not_called()
