"""R10 mouse and key samples through the assembled solver and ABI 20 presenter."""
from math import hypot, radians, sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

import support
import test_push_loop
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_collision import record


X, Y = [1., 0., 0.], [0., 1., 0.]
PARTS, PATHS = ("A", "B"), ("36/35", "38/37")


def vertical(ms, y):
    # Pick B on its sloping face at local (0,4,0).
    return ["TICK", "tok", float(ms), [22., y+4., 0.], 0]


class WedgeFixture:
    get = test_push_loop.PushLoopTests.get
    draw = test_push_loop.PushLoopTests.draw
    mark = test_push_loop.PushLoopTests.mark
    events = test_push_loop.PushLoopTests.events

    def setUp(self):
        # Reuse the host adapters and one native presentation permit per tick.
        with patch.object(test_push_loop, "push_core", support.wedge_core):
            test_push_loop.PushLoopTests.setUp(self)
        for key in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                    "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[key + "_20"] = self.g.pop(key + "_18")
        self.g.pop("c3d-r8-enabled-p")
        self.g.pop("c3d_ci22_box_6")
        self.box.side_effect = dict.fromkeys(PATHS, "UNPROVEN").__getitem__
        self.ramp = Mock()
        self.g.update({
            "tblobjname": lambda *_: "modelspace", "*r9-chain*": None, "*r10-wedge*": None,
            "c3d_ci22_box_7": self.box, "c3d_ci22_ramp_7": self.ramp,
        })
        self.assertEqual(self.call("c3d-r8-enable", TRUE), TRUE)

    def sliders(self, x=0., y=10., *, driver="A", limit=None, long_step=True):
        zero, origin = [0., 0., 0.], [22., 10., 0.]
        rest = [cons("A", self.call("c3d-g6-world-pose")),
                cons("B", self.call("c3d-g6-pose", origin, self.call("c3d-g6-mat3-identity")))]
        # An offset guide lets a single 20 ms mouse sample reach the stop
        # through the standard rate limiter. Key tests use unshifted anchors.
        guide = [0., -1990., 0.] if long_step else zero
        joints = []
        for part, base, axis in zip(PARTS, (zero, origin), (X, Y)):
            anchor = self.call("c3d-v+", base, guide)
            reg = self.call("c3d-g6-joint-create", "J" + part, 1, "SLIDER", "WORLD", part,
                            rest, anchor, axis, guide, axis)
            joints.append(self.get(reg, "joint"))
        self.refs = [self.call("c3d-g6-coordinate-ref", j, "LINEAR") for j in joints]
        relations = None
        if limit is not None:
            # Limit the follower's accumulated coordinate in its driven direction.
            ref, lo, hi = (self.refs[1], None, limit) if driver == "A" else (self.refs[0], -limit, None)
            reg = self.call("c3d-g6-relation-create", "L", 1, "LIMIT", ref, None, None, None,
                            lo, hi, joints)
            relations = [self.get(reg, "relation")]
        asm = self.call("c3d-g6-assembly-create", 1, rest, None, joints, relations)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        for ref, amount in zip(self.refs, (x, y-10.)):
            q = self.call("c3d-g6-coordinate-write", ref, amount, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="wedge", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, ("36", "38"))]
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [x, 0., 0.], [x+32., 20., 10.]],
            [PATHS[1], [22., y, 0.], [30., y+10., 10.]],
            ["40", [22., 25., 0.], [30., 30., 10.]]], ["36", "38"])
        normal = [1./sqrt(5.), 2./sqrt(5.), 0.]
        self.faces = {
            PATHS[0]: ["RAMP", normal, [x, 20., 0.]],
            PATHS[1]: ["RAMP", [-v for v in normal], [22., y+4., 0.]],
        }
        self.ramp.side_effect = self.faces.__getitem__
        self.driver = driver
        local = [0., 10., 0.] if driver == "A" else [0., 4., 0.]
        pick = [x, 10., 0.] if driver == "A" else [22., y+4., 0.]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r10-start")
        a, b, walls = self.g["*r10-wedge*"]
        self.assertEqual([self.get(row, "part") for row in (a, b)],
                         ["A", "B"] if driver == "A" else ["B", "A"])
        self.assertEqual([self.get(w, "id") for w in walls], ["40"])
        self.assertIsNone(self.g["*r8-pair*"])
        self.assertIsNone(self.g["*r9-chain*"])
        self.assertCountEqual([c.args[0] for c in self.ramp.call_args_list], PATHS)

    def detail(self, key):
        return self.get(self.g["*r8-detail*"], key)

    def frame(self, index, x, y, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], ["36", "38"])
        self.assertEqual(rows[0][2:4], [0., 0.])
        self.assertEqual([rows[1][1], rows[1][3]], [22., 0.])
        a, b = rows[0][1], rows[1][2]
        self.assertAlmostEqual(a, x, places=6)
        self.assertAlmostEqual(b, y, places=6)
        # A's upper face has X+2Y=40+a. B's lower face has X+2Y=30+2b.
        self.assertLessEqual(40. + a, 30. + 2.*b + 1.e-8)
        self.assertLess(b + 10., 25.)

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        rows = self.call("c3d-pv-rows", poses)
        self.assertEqual(rows, self.draws[seq-1][3])
        for ref, value in zip(self.refs, (rows[0][1], rows[1][2]-10.)):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), value)
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        for key in ("driver", "follower"):
            pose = self.call("c3d-g6-data-pose", self.detail(key), poses)
            self.assertEqual(self.detail(key + "-pos"), self.get(pose, "position"))
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class WedgeLoopTests(WedgeFixture, TestCase):
    def test_overlapping_boxes_stay_free_until_the_slopes_meet_then_lift(self):
        self.sliders()
        self.events(tick(30, 0, 6.), tick(50, 0, 10.), tick(70, 0, 16.),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        for i, (x, y) in enumerate(((6., 10.), (10., 10.), (16., 13.))):
            self.frame(i, x, y)
        self.accepted(3, "PUSH")
        self.assertAlmostEqual(self.detail("drive"), 6.)
        self.assertAlmostEqual(self.detail("follow"), 3.)
        self.assertAlmostEqual(self.detail("ratio"), .5)
        self.assertEqual(self.detail("driver-dir"), X)
        self.assertEqual(self.detail("follower-dir"), Y)
        self.alert.assert_not_called()
        self.boundary.assert_not_called()

    def test_vertical_driver_moves_down_five_before_pushing_left_at_twice_the_rate(self):
        self.sliders(driver="B")
        self.events(vertical(30, 4.), ["CLICK", "tok", 50.])
        self.frame(0, -2., 4.)
        self.accepted(1, "PUSH")
        self.assertAlmostEqual(self.detail("drive"), 6.)
        self.assertAlmostEqual(self.detail("follow"), 2.)
        self.assertAlmostEqual(self.detail("ratio"), 2.)
        self.assertEqual(self.detail("driver-dir"), [0., -1., 0.])
        self.assertEqual(self.detail("follower-dir"), [-1., 0., 0.])

    def test_retreat_keeps_elevation_until_renewed_contact(self):
        self.sliders()
        self.events(tick(30, 0, 16.), tick(50, 0, 12.), tick(70, 0, 15.),
                    tick(90, 0, 18.), ["CLICK", "tok", 110.])
        for i, (x, y) in enumerate(((16., 13.), (12., 13.), (15., 13.), (18., 14.))):
            self.frame(i, x, y)
        self.accepted(4, "PUSH")
        self.assertAlmostEqual(self.detail("follow"), 1.)
        self.assertEqual(self.detail("push-frames"), 2)

    def test_held_arrow_near_contact_lifts_only_by_half_the_residual(self):
        self.sliders(9.95, long_step=False)
        n = 8
        self.events(*(tick(30 + i*20, 2, 9.95) for i in range(n)),
                    tick(30+n*20, 0, 9.95), ["CLICK", "tok", 50. + n*20])
        step = hypot(9.95, 10.) * radians(30) * .020
        self.assertEqual(self.show.call_count, n)
        for i in range(n):
            x = 9.95 + (i+1)*step
            self.frame(i, x, 10. + (x-10.)*.5, 2)
        self.accepted(n, "PUSH")
        self.assertEqual(self.detail("push-frames"), n)
        self.assertEqual(self.g["*sm-holds*"], 0)

    def test_follower_upper_limit_binds_in_vertical_units(self):
        self.sliders(limit=2.)
        self.events(tick(30, 0, 16.), tick(50, 0, 19.), ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 14., 12.)
        self.accepted(1, "LIMIT")
        self.assertAlmostEqual(self.detail("follow"), 2.)
        self.alert.assert_not_called()

    def test_reverse_push_respects_lower_limit_on_horizontal_follower(self):
        self.sliders(driver="B", limit=1.)
        self.events(vertical(30, 4.), ["CLICK", "tok", 50.])
        self.frame(0, -1., 4.5)
        self.accepted(1, "LIMIT")
        self.assertAlmostEqual(self.detail("drive"), 5.5)
        self.assertAlmostEqual(self.detail("follow"), 1.)

    def test_positive_clearance_stops_at_normal_distance_before_lifting(self):
        self.g["*ci-margin*"] = 2.
        self.sliders()
        self.events(tick(30, 0, 16.), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *PATHS))
        x = self.draws[0][3][0][1]
        threshold = 10. - 2.*sqrt(5.)
        self.assertTrue(threshold - .001 <= x < threshold, x)
        self.frame(0, x, 10.)
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("follow"), 0.)

    def test_wall_clips_both_and_marks_vertical_follower_then_retreats(self):
        self.sliders()
        self.events(tick(30, 0, 24.), tick(50, 0, 30.), tick(70, 0, 40.),
                    tick(90, 0, 39.9), ["CLICK", "tok", 110.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[1], "40"))
        x, y = self.draws[0][3][0][1], self.draws[0][3][1][2]
        self.assertTrue(19.999 <= x < 20., x)
        self.assertTrue(14.999 <= y < 15., y)
        self.frame(0, x, 10. + (x-10.)*.5)
        self.frame(1, x-.1, y)
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("follow"), 0.)

    def test_interrupted_partial_display_retries_same_pair_and_marker(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 0, 24.), tick(50, 0, 24.), ["CLICK", "tok", 70.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("push-frames"), 1)
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "SHOWN")

    def test_stale_wall_receipt_does_not_replace_last_lift(self):
        self.sliders()
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 0, 16.), tick(50, 0, 24.), ["CLICK", "tok", 70.])
        self.frame(0, 16., 13.)
        self.accepted(1, "PUSH", confirmed=False)

    def test_escape_after_lift_does_not_confirm_or_write_either_part(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 16.), ["CONFIRM_WAIT", "tok", 50.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 70.])
        self.accepted(1, "PUSH", confirmed=False)
