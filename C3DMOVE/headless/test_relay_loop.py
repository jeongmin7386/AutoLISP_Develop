"""Example 10 through the assembled R11 motion loop and ABI 22 presenter."""
from math import hypot, radians, sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

import support
import test_chain_loop
import test_push_loop
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_collision import record


PARTS, HANDLES, PATHS = test_chain_loop.PARTS, test_chain_loop.HANDLES, test_chain_loop.PATHS
X, Y = [1., 0., 0.], [0., 1., 0.]
ORIGINS = ([0., 0., 0.], [26., 12., 0.], [24., 24., 0.])


def middle(ms, y):
    return ["TICK", "tok", float(ms), [26., y+10., 0.], 0]


def upper(ms, x):
    # C's leftmost vertex is at local (0, 21), not the box's lower corner.
    return ["TICK", "tok", float(ms), [x, 45., 0.], 0]


class RelayFixture:
    get = test_push_loop.PushLoopTests.get
    draw = test_push_loop.PushLoopTests.draw
    mark = test_push_loop.PushLoopTests.mark
    events = test_push_loop.PushLoopTests.events
    detail = test_chain_loop.ChainFixture.detail
    distances = test_chain_loop.ChainFixture.distances

    def setUp(self):
        with patch.object(test_push_loop, "push_core", support.relay_core):
            test_push_loop.PushLoopTests.setUp(self)
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                     "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[name + "_22"] = self.g.pop(name + "_18")
        self.g.pop("c3d-r8-enabled-p")
        self.g.pop("c3d_ci22_box_6")
        self.boxes = dict(zip(PATHS, ("UNPROVEN", "BOX", "UNPROVEN")))
        self.box.side_effect = self.boxes.__getitem__
        self.ramp = Mock()
        self.g.update({
            "tblobjname": lambda *_: "modelspace",
            "*r9-chain*": None, "*r10-wedge*": None, "*r11-relay*": None,
            "c3d_ci22_box_7": self.box, "c3d_ci22_ramp_7": self.ramp,
        })
        self.assertEqual(self.call("c3d-r8-enable", TRUE), TRUE)

    def sliders(self, a=0., b=12., c=24., *, driver="A", limit=None, long_step=True):
        # Offset parallel guides let one real 20 ms mouse budget span both gaps.
        guide = [0., -1990., 0.] if long_step else [0., 0., 0.]
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(part, self.call("c3d-g6-pose", base, identity))
                for part, base in zip(PARTS, ORIGINS)]
        joints = []
        for part, base, axis in zip(PARTS, ORIGINS, (X, Y, X)):
            anchor = self.call("c3d-v+", base, guide)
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
        for ref, delta in zip(self.refs, (a, b-12., c-24.)):
            q = self.call("c3d-g6-coordinate-write", ref, delta, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="relay", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [a, 0., 0.], [a+32., 20., 10.]],
            [PATHS[1], [26., b, 0.], [34., b+20., 10.]],
            [PATHS[2], [c, 24., 0.], [c+21., 48., 10.]],
            ["42", [48., 26., 0.], [53., 48., 10.]]], list(HANDLES))
        self.faces = {
            PATHS[0]: ["RAMP", [1./sqrt(5.), 2./sqrt(5.), 0.], [a, 20., 0.]],
            PATHS[1]: "UNPROVEN",
            PATHS[2]: ["RAMP", [-1./sqrt(2.), -1./sqrt(2.), 0.], [c, 45., 0.]],
        }
        self.ramp.side_effect = self.faces.__getitem__
        self.driver = driver
        local = [0., 21. if driver == "C" else 10., 0.]
        pick = {"A": tick(0, 0, a), "B": middle(0, b), "C": upper(0, c)}[driver][3]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r11-start")
        bodies, walls = self.g["*r11-relay*"]
        self.assertEqual([self.get(body, "part") for body in bodies],
                         [driver] + [p for p in PARTS if p != driver])
        self.assertEqual([self.get(wall, "id") for wall in walls], ["42"])
        for other in ("*r8-pair*", "*r9-chain*", "*r10-wedge*"):
            self.assertIsNone(self.g[other])
        self.assertCountEqual([c.args[0] for c in self.ramp.call_args_list], [PATHS[0], PATHS[2]])

    def frame(self, index, a, b, c, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for row, expected in zip(rows, ((a, 0., 0.), (26., b, 0.), (c, 24., 0.))):
            for actual, want in zip(row[1:4], expected):
                self.assertAlmostEqual(actual, want, places=6)
        # Compare B's support corners directly with the two translated planes.
        x, y, z = rows[0][1], rows[1][2], rows[2][1]
        self.assertLessEqual(40. + x, 26. + 2.*y + 1.e-8)
        self.assertLessEqual(34. + y + 20., z + 45. + 1.e-8)
        self.assertLess(z + 21., 48.)

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "RELAY")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(len(self.detail("positions")), 3)
        for part, ref, base, axis in zip(PARTS, self.refs, ORIGINS, (0, 1, 0)):
            xyz = self.get(self.call("c3d-g6-data-pose", part, poses), "position")
            self.assertEqual(self.call("c3d-get", part, self.detail("positions")), xyz)
            self.assertAlmostEqual(xyz[axis] - base[axis], self.call("c3d-g6-coordinate-value", ref, q))
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class RelayLoopTests(RelayFixture, TestCase):
    def test_single_mouse_step_couples_both_slopes_then_enter_confirms(self):
        self.sliders()
        self.events(tick(30, 0, 20.), ["CONFIRM_WAIT", "tok", 50.], ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 20., 17., 26.)
        self.accepted(1, "PUSH")
        self.distances(20., 5., 2.)
        self.assertEqual(self.detail("order"), [0, 1, 2])
        self.assertEqual(self.detail("directions"), [X, Y, X])
        self.assertEqual(self.detail("ratios"), [1., .5, .5])
        self.assertEqual(self.detail("entries"), [0., 10., 16.])
        self.assertEqual(self.detail("chain-frames"), 1)
        self.assertEqual(self.detail("max-moving"), 3)
        self.alert.assert_not_called()
        self.boundary.assert_not_called()

    def test_individually_repositioned_sliders_recompute_both_contact_distances(self):
        self.sliders(a=6., b=13., c=25.)
        self.events(tick(30, 0, 20.), ["CLICK", "tok", 50.])
        self.frame(0, 20., 17., 26.)
        self.accepted(1, "PUSH")
        self.distances(14., 4., 1.)
        self.assertEqual(self.detail("entries"), [0., 6., 12.])

    def test_two_contacts_withdrawal_and_recontact_never_pull_followers(self):
        self.sliders()
        positions = [(8., 12., 24.), (10., 12., 24.), (14., 14., 24.), (16., 15., 24.),
                     (18., 16., 25.), (13., 16., 25.), (17., 16., 25.), (20., 17., 26.)]
        self.events(*(tick(30+20*i, 0, p[0]) for i, p in enumerate(positions)),
                    ["CLICK", "tok", 190.])
        for i, p in enumerate(positions):
            self.frame(i, *p)
        self.accepted(len(positions), "PUSH")
        self.distances(3., 1., 1.)
        self.assertEqual(self.detail("chain-frames"), 2)

    def test_repeated_arrow_steps_cross_two_small_gaps_without_drift(self):
        self.sliders(15.95, 14.99, 24., long_step=False)
        n = 10
        self.events(*(tick(30+i*20, 2, 15.95) for i in range(n)),
                    tick(30+n*20, 0, 15.95), ["CLICK", "tok", 50.+n*20])
        step = hypot(15.95, 10.) * radians(30) * .020
        self.assertEqual(self.show.call_count, n)
        for i in range(n):
            x = 15.95 + (i+1)*step
            self.frame(i, x, 7.+x*.5, 16.+x*.5, mask=2)
        self.accepted(n, "PUSH")
        self.distances(step, step*.5, step*.5)
        self.assertEqual(self.detail("chain-frames"), n)
        self.assertEqual(self.g["*sm-holds*"], 0)

    def test_upper_wedge_reverses_propagation_and_doubles_last_follower_rate(self):
        self.sliders(driver="C")
        self.events(upper(30, 15.), ["CLICK", "tok", 50.])
        self.frame(0, -2., 6., 15.)
        self.accepted(1, "PUSH")
        self.distances(9., 2., 6.)
        self.assertEqual(self.detail("order"), [0, 2, 1])
        self.assertEqual(self.detail("directions"), [[-1., 0., 0.], [-1., 0., 0.], [0., -1., 0.]])
        self.assertEqual(self.detail("ratios"), [1., 2., 1.])
        self.assertEqual(self.detail("entries"), [0., 8., 3.])

    def test_vertical_driver_can_push_either_end_without_dragging_the_other(self):
        self.sliders(driver="B")
        self.events(middle(30, 17.), middle(50, 6.), ["CLICK", "tok", 70.])
        self.frame(0, 0., 17., 26.)
        self.frame(1, -2., 6., 26.)
        self.accepted(2, "PUSH")
        self.distances(11., 2., 0.)
        self.assertEqual(self.detail("chain-frames"), 0)
        self.assertEqual(self.detail("max-moving"), 2)

    def test_upper_wedge_limit_is_converted_to_driver_units(self):
        self.sliders(limit=("C", None, 1.))
        self.events(tick(30, 0, 20.), tick(50, 0, 25.), ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 18., 16., 25.)
        self.accepted(1, "LIMIT")
        self.distances(18., 4., 1.)
        self.alert.assert_not_called()

    def test_reversed_relay_honors_lower_limit_on_last_slider(self):
        self.sliders(driver="C", limit=("A", -1., None))
        self.events(upper(30, 15.), ["CLICK", "tok", 50.])
        self.frame(0, -1., 6.5, 15.5)
        self.accepted(1, "LIMIT")
        self.distances(8.5, 1., 5.5)

    def test_reverse_stops_at_the_ends_of_both_slopes_without_joint_limits(self):
        self.sliders(driver="C")
        self.events(upper(30, 9.), ["CLICK", "tok", 50.])
        # Both support corners of B reach the tips of their respective wedges.
        self.frame(0, -6., 4., 13.)
        self.accepted(1, "LIMIT")
        self.distances(11., 6., 8.)
        self.assertEqual(self.detail("face-limit"), TRUE)
        self.boundary.assert_not_called()

    def test_positive_clearance_stops_at_first_slope_normal_distance(self):
        self.g["*ci-margin*"] = 2.
        self.sliders()
        self.events(tick(30, 0, 20.), ["CLICK", "tok", 50.])
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *PATHS[:2]))
        a = self.draws[0][3][0][1]
        threshold = 10. - 2.*sqrt(5.)
        self.assertTrue(threshold - .001 <= a < threshold, a)
        self.frame(0, a, 12., 24.)
        self.accepted(1, "STOP")
        self.distances(a, 0., 0.)

    def test_wall_stops_whole_relay_once_then_reversal_releases_driver(self):
        self.sliders()
        self.events(tick(30, 0, 30.), tick(50, 0, 35.), tick(70, 0, 40.),
                    tick(90, 0, 39.9), ["CLICK", "tok", 110.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[2], "42"))
        a = self.draws[0][3][0][1]
        self.assertTrue(21.999 <= a < 22., a)
        self.frame(0, a, 7.+a*.5, 16.+a*.5)
        self.frame(1, a-.1, 7.+a*.5, 16.+a*.5)
        self.accepted(2, "FREE")
        self.distances(.1, 0., 0.)

    def test_interrupted_wall_presentation_retries_one_set_of_rows(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 0, 30.), tick(50, 0, 30.), ["CLICK", "tok", 70.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("chain-frames"), 1)
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "SHOWN")

    def test_stale_receipt_keeps_previous_valid_relay_state_unconfirmed(self):
        self.sliders()
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 0, 20.), tick(50, 0, 30.), ["CLICK", "tok", 70.])
        self.frame(0, 20., 17., 26.)
        self.accepted(1, "PUSH", confirmed=False)

    def test_focus_loss_during_display_keeps_source_and_no_receipt(self):
        self.sliders()
        self.replies = [["CANCEL", "FOCUS_LOST"]]
        with self.assertRaisesRegex(ValueError, "FOCUS_LOST"):
            self.events(tick(30, 0, 20.), ["CLICK", "tok", 50.])
        self.show.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.confirm.assert_not_called()

    def test_escape_before_enter_release_never_confirms_the_relay(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 20.), ["CONFIRM_WAIT", "tok", 50.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 70.])
        self.accepted(1, "PUSH", confirmed=False)
