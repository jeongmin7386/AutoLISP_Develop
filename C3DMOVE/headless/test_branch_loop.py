"""Example 11 through the R12 motion loop, branch solver and ABI 23 preview."""
from math import hypot, radians, sqrt
from unittest import TestCase
from unittest.mock import patch

import support
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_collision import record
from test_relay_loop import HANDLES, PARTS, PATHS, X, Y, RelayFixture


DOWN = [0., -1., 0.]
ORIGINS = ([0., 0., 0.], [16., 6., 0.], [16., -9., 0.])


def vertical(ms, part, y):
    # Pick the left endpoint of either sloped face.
    return ["TICK", "tok", float(ms), [16., y + (7. if part == "B" else 6.), 0.], 0]


class BranchFixture(RelayFixture):
    def setUp(self):
        # Keep R11's one-per-tick presentation permits and read-only CI7 host.
        with patch.object(support, "relay_core", support.branch_core):
            super().setUp()
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                     "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[name + "_23"] = self.g.pop(name + "_22")
        self.boxes.update(zip(PATHS, ("BOX", "UNPROVEN", "UNPROVEN")))
        self.g["*r12-branch*"] = None

    def sliders(self, a=0., b=6., c=-9., *, driver="A", limit=None, long_step=True):
        # The offset guide permits a full mouse stroke in one 20 ms sample.
        guide = [0., -1990., 0.] if long_step else [0., 0., 0.]
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(part, self.call("c3d-g6-pose", origin, identity))
                for part, origin in zip(PARTS, ORIGINS)]
        joints = []
        for part, origin, axis in zip(PARTS, ORIGINS, (X, Y, Y)):
            anchor = self.call("c3d-v+", origin, guide)
            reg = self.call("c3d-g6-joint-create", "J" + part, 1, "SLIDER", "WORLD", part,
                            rest, anchor, axis, guide, axis)
            joints.append(self.get(reg, "joint"))
        self.refs = [self.call("c3d-g6-coordinate-ref", joint, "LINEAR") for joint in joints]
        relations = None
        if limit is not None:
            part, lo, hi = limit
            reg = self.call("c3d-g6-relation-create", "L", 1, "LIMIT", self.refs[PARTS.index(part)],
                            None, None, None, lo, hi, joints)
            relations = [self.get(reg, "relation")]
        asm = self.call("c3d-g6-assembly-create", 1, rest, None, joints, relations)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        for ref, delta in zip(self.refs, (a, b-6., c+9.)):
            q = self.call("c3d-g6-coordinate-write", ref, delta, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="branch", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [a, 0., 0.], [a+12., 10., 10.]],
            [PATHS[1], [16., b, 0.], [30., b+13., 10.]],
            [PATHS[2], [16., c, 0.], [30., c+13., 10.]],
            ["42", [16., 22., 0.], [30., 26., 10.]]], list(HANDLES))
        n = 1./sqrt(5.)
        self.faces = {
            PATHS[0]: "UNPROVEN",
            PATHS[1]: ["RAMP", [-n, -2.*n, 0.], [16., b+7., 0.]],
            PATHS[2]: ["RAMP", [-n, 2.*n, 0.], [16., c+6., 0.]],
        }
        self.ramp.side_effect = self.faces.__getitem__
        self.driver = driver
        pick = {"A": tick(0, 0, a), "B": vertical(0, "B", b), "C": vertical(0, "C", c)}[driver][3]
        local = [0., {"A": 10., "B": 7., "C": 6.}[driver], 0.]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", self.g["*ci-mode*"], self.g["*ci-margin*"]],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r12-start")
        bodies, walls = self.g["*r12-branch*"]
        self.assertEqual([self.get(body, "part") for body in bodies],
                         [driver] + [p for p in PARTS if p != driver])
        self.assertEqual([self.get(wall, "id") for wall in walls], ["42"])
        self.assertCountEqual([c.args[0] for c in self.ramp.call_args_list], PATHS[1:])

    def frame(self, index, a, b, c, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for row, expected in zip(rows, ((a, 0., 0.), (16., b, 0.), (16., c, 0.))):
            for actual, want in zip(row[1:4], expected):
                self.assertAlmostEqual(actual, want, places=6)
        # A's top-right and bottom-right corners must respect both planes.
        x, top, bottom = rows[0][1], rows[1][2], rows[2][2]
        self.assertLessEqual(x + 12. + 20., 16. + 2.*(top+7.) + 1.e-8)
        self.assertLessEqual(x + 12., 16. - 2.*(bottom+6.) + 1.e-8)
        self.assertLess(bottom + 13., top)
        self.assertLess(top + 13., 22.)

    def accepted(self, seq, status, kind="BRANCH", *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), kind)
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(len(self.detail("positions")), 3)
        for part, ref, base, axis in zip(PARTS, self.refs, ORIGINS, (0, 1, 1)):
            xyz = self.get(self.call("c3d-g6-data-pose", part, poses), "position")
            self.assertEqual(self.call("c3d-get", part, self.detail("positions")), xyz)
            self.assertAlmostEqual(xyz[axis] - base[axis], self.call("c3d-g6-coordinate-value", ref, q))
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class BranchLoopTests(BranchFixture, TestCase):
    def test_one_stroke_opens_both_slopes_then_enter_confirms_all_three(self):
        self.sliders()
        self.events(tick(30, 0, 14.), ["CONFIRM_WAIT", "tok", 50.], ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 14., 8., -11.)
        self.accepted(1, "PUSH")
        self.distances(14., 2., 2.)
        self.assertEqual(self.detail("order")[0], 0)
        self.assertCountEqual(self.detail("order")[1:], [1, 2])
        self.assertEqual(self.detail("parents"), [None, 0, 0])
        self.assertEqual(self.detail("entries"), [0., 10., 10.])
        self.assertEqual(self.detail("directions"), [X, Y, DOWN])
        self.assertEqual(self.detail("ratios"), [1., .5, .5])
        self.assertEqual(self.detail("fanout"), 2)
        self.assertEqual(self.detail("max-fanout"), 2)
        self.assertEqual(self.detail("branch-frames"), 1)
        self.assertEqual(self.detail("max-moving"), 3)
        self.alert.assert_not_called()
        self.boundary.assert_not_called()

    def test_staggered_engagement_follows_contact_time_not_model_order(self):
        self.sliders(b=7.)
        self.events(tick(30, 0, 14.), ["CLICK", "tok", 50.])
        self.frame(0, 14., 8., -11.)
        self.accepted(1, "PUSH")
        self.distances(14., 1., 2.)
        self.assertEqual(self.detail("order"), [0, 2, 1])
        self.assertEqual(self.detail("entries"), [0., 12., 10.])
        self.assertEqual(self.detail("parents"), [None, 0, 0])
        self.assertEqual(self.detail("branch-frames"), 1)

    def test_exact_contact_alone_does_not_count_as_moving_two_children(self):
        self.sliders()
        self.events(tick(30, 0, 10.), ["CLICK", "tok", 50.])
        self.frame(0, 10., 6., -9.)
        self.accepted(1, "CONTACT")
        self.distances(10., 0., 0.)
        self.assertEqual(self.detail("parents"), [None, 0, 0])
        self.assertEqual(self.detail("fanout"), 2)
        self.assertEqual(self.detail("max-fanout"), 2)
        self.assertEqual(self.detail("branch-frames"), 0)
        self.assertEqual(self.detail("push-frames"), 0)

    def test_one_follower_then_split_then_retreat_keeps_session_statistics(self):
        self.sliders(b=7.)
        states = [(8., 7., -9.), (11., 7., -9.5), (14., 8., -11.), (10., 8., -11.)]
        self.events(*(tick(30+20*i, 0, state[0]) for i, state in enumerate(states)),
                    ["CLICK", "tok", 110.])
        for i, state in enumerate(states):
            self.frame(i, *state)
        self.accepted(4, "FREE")
        self.distances(4., 0., 0.)
        self.assertEqual(self.detail("parents"), [None, None, None])
        self.assertEqual(self.detail("fanout"), 0)
        self.assertEqual(self.detail("max-fanout"), 2)
        self.assertEqual(self.detail("branch-frames"), 1)
        self.assertEqual(self.detail("push-frames"), 2)

    def test_repeated_arrow_steps_move_siblings_in_opposite_directions(self):
        self.sliders(a=9.95, long_step=False)
        n = 8
        self.events(*(tick(30+i*20, 2, 9.95) for i in range(n)),
                    tick(30+n*20, 0, 9.95), ["CLICK", "tok", 50.+n*20])
        step = hypot(9.95, 10.) * radians(30) * .020
        self.assertEqual(self.show.call_count, n)
        for i in range(n):
            x = 9.95 + (i+1)*step
            self.frame(i, x, 1.+x*.5, -4.-x*.5, mask=2)
        self.accepted(n, "PUSH")
        self.distances(step, step*.5, step*.5)
        self.assertEqual(self.detail("branch-frames"), n)
        self.assertEqual(self.g["*sm-holds*"], 0)

    def test_driving_upper_ramp_backwards_releases_lower_sibling(self):
        self.sliders(14., 8., -11., driver="B")
        self.events(vertical(30, "B", 7.), ["CLICK", "tok", 50.])
        self.frame(0, 12., 7., -11.)
        self.accepted(1, "PUSH", "RELAY")
        self.distances(1., 2., 0.)
        self.assertEqual(self.detail("parents"), [None, 0, None])
        self.assertEqual(self.detail("fanout"), 1)
        self.assertEqual(self.detail("branch-frames"), 0)

    def test_negative_coordinate_limit_on_lower_sibling_stops_whole_group(self):
        self.sliders(limit=("C", -1.5, None))
        self.events(tick(30, 0, 15.), tick(50, 0, 19.), ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 13., 7.5, -10.5)
        self.accepted(1, "LIMIT")
        self.distances(13., 1.5, 1.5)
        self.alert.assert_not_called()
        self.boundary.assert_not_called()

    def test_positive_clearance_stops_before_both_support_planes(self):
        self.g["*ci-margin*"] = 1.
        self.sliders()
        self.events(tick(30, 0, 14.), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:6], ("BOUND_HOLD", PATHS[0]))
        self.assertIn(self.boundary.call_args.args[6], PATHS[1:])
        a = self.draws[0][3][0][1]
        threshold = 10. - sqrt(5.)
        self.assertTrue(threshold - .001 <= a < threshold, a)
        self.frame(0, a, 6., -9.)
        self.accepted(1, "STOP", "RELAY")
        self.distances(a, 0., 0.)
        self.assertEqual(self.detail("branch-frames"), 0)

    def test_wall_before_late_contact_excludes_unreached_child(self):
        self.sliders(c=-12.5)
        self.events(tick(30, 0, 20.), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        a = self.draws[0][3][0][1]
        self.assertTrue(15.999 <= a < 16., a)
        self.frame(0, a, 1.+a*.5, -12.5)
        self.accepted(1, "STOP", "RELAY")
        self.assertEqual(self.detail("parents"), [None, 0, None])
        self.assertEqual(self.detail("order"), [0, 1])
        self.assertEqual(self.detail("max-fanout"), 1)
        self.assertEqual(self.detail("branch-frames"), 0)

    def test_upper_wall_clips_both_once_then_reversal_moves_only_driver(self):
        self.sliders()
        self.events(tick(30, 0, 20.), tick(50, 0, 25.), tick(70, 0, 30.),
                    tick(90, 0, 29.9), ["CLICK", "tok", 110.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[1], "42"))
        a = self.draws[0][3][0][1]
        self.assertTrue(15.999 <= a < 16., a)
        self.frame(0, a, 1.+a*.5, -4.-a*.5)
        self.frame(1, a-.1, 1.+a*.5, -4.-a*.5)
        self.accepted(2, "FREE")
        self.distances(.1, 0., 0.)
        self.assertEqual(self.detail("branch-frames"), 1)

    def test_held_arrow_at_upper_wall_presents_only_one_partial_branch(self):
        a = 15.9375
        self.sliders(a, 1.+a*.5, -4.-a*.5, long_step=False)
        self.events(tick(30, 2, a), tick(50, 2, a), tick(70, 2, a),
                    tick(90, 0, a), ["CLICK", "tok", 110.])
        self.show.assert_not_called()
        self.boundary.assert_called_once()
        clipped = self.draws[0][3][0][1]
        self.assertTrue(15.999 <= clipped < 16., clipped)
        self.frame(0, clipped, 1.+clipped*.5, -4.-clipped*.5, mask=2)
        self.accepted(1, "STOP")
        self.distances(clipped-a, (clipped-a)*.5, (clipped-a)*.5)
        self.assertEqual(self.detail("branch-frames"), 1)

    def test_interrupted_wall_presentation_retries_without_counting_twice(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 0, 20.), tick(50, 0, 20.), ["CLICK", "tok", 70.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("branch-frames"), 1)
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "SHOWN")

    def test_stale_split_receipt_preserves_single_follower_and_counters(self):
        self.sliders(b=7.)
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 0, 11.), tick(50, 0, 20.), ["CLICK", "tok", 70.])
        self.frame(0, 11., 7., -9.5)
        self.accepted(1, "PUSH", "RELAY", confirmed=False)
        self.assertEqual(self.detail("parents"), [None, None, 0])
        self.assertEqual(self.detail("branch-frames"), 0)

    def test_escape_after_split_rejects_pending_enter_without_any_write(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 14.), ["CONFIRM_WAIT", "tok", 50.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 70.])
        self.accepted(1, "PUSH", confirmed=False)
