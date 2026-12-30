"""Example 13 through the assembled R14 PIN/slider planner and Jog ABI 23."""
from math import asin, atan2, cos, hypot, radians, sin
from unittest import TestCase
from unittest.mock import Mock, patch

import support
from lisp import TRUE, cons
from test_branch_loop import BranchFixture
from test_collision import record


A, B = "PART_001", "PART_002"
PATHS = ("34/33", "3B/3A", "3E")
HANDLES = ("34", "3B")
ZERO = [0., 0., 0.]
BASE = [6., 8., 0.]


def height(angle):
    return 20.*sin(angle) + 2.*cos(angle)


def angle_at(y):
    # Independent inverse on the monotonic working range, in radians.
    return asin(y / hypot(20., 2.)) - atan2(2., 20.)


def tip(ms, angle, mask=0):
    return ["TICK", "tok", float(ms), [20.*cos(angle), 20.*sin(angle), 0.], mask]


def slider(ms, y):
    return ["TICK", "tok", float(ms), [24., y+6., 0.], 0]


class RotaryFixture(BranchFixture):
    pivot = ZERO
    lever_bounds = ([-2., -2., 0.], [20., 2., 10.])
    base = BASE
    size = [18., 6., 10.]
    ceiling = 22.
    stop_height = 4.

    def setUp(self):
        with patch.object(support, "branch_core", support.rotary_core):
            super().setUp()
        self.lever = Mock(side_effect=self.prove_lever)
        self.g.pop("c3d_ci22_box_7")
        self.g.pop("c3d_ci22_ramp_7")
        self.g.update({
            "*r14-pair*": None, "*r14-guard*": None, "*r14-profile*": None,
            "c3d_ci22_box_8": self.box, "c3d_ci22_lever_8": self.lever,
        })

    def prove_lever(self, path, angle, pivot=None):
        # The native proof checks the captured INSERT, even during COMMIT.
        if path != PATHS[0] or abs(angle - self.original_angle) > 1.e-10:
            return "UNPROVEN"
        if pivot is None:
            return "LEVER"
        if pivot != self.pivot:
            return "UNPROVEN"
        return ["PROFILE", *self.lever_bounds]

    def cursor(self, ms, angle):
        radius = self.lever_bounds[1][0]
        x, y, z = self.pivot
        return ["TICK", "tok", float(ms), [x+radius*cos(angle), y+radius*sin(angle), z], 0]

    def assembly(self, angle, y):
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(A, self.call("c3d-g6-pose", self.pivot, identity)),
                cons(B, self.call("c3d-g6-pose", self.base, identity))]
        joints = []
        for name, kind, part, origin, axis in (
                ("MATE_001", "PIN", A, self.pivot, [0., 0., 1.]),
                ("MATE_002", "SLIDER", B, self.base, [0., 1., 0.])):
            row = self.call("c3d-g6-joint-create", name, 1, kind, "WORLD", part,
                            rest, origin, axis, ZERO, axis)
            joints.append(self.get(row, "joint"))
        assembly = self.call("c3d-g6-assembly-create", 1, rest, None, joints, None)
        model, q = self.get(assembly, "model"), self.get(assembly, "coordinates")
        for joint, channel, value in zip(joints, ("ANGLE", "LINEAR"), (angle, y-self.base[1])):
            ref = self.call("c3d-g6-coordinate-ref", joint, channel)
            q = self.call("c3d-g6-coordinate-write", ref, value, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        return record(binding="rotary", serial=3, open=None, model=model, poses=poses, coordinates=q)

    def rotary(self, angle=0., y=None, *, driver=A, source=None, expect_active=True):
        if y is None:
            y = self.base[1]
        self.driver = driver
        self.source = source if source is not None else self.assembly(angle, y)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        poses = self.get(self.source, "poses")
        joints = self.get(self.get(self.source, "model"), "joints")
        self.refs = [self.call("c3d-g6-coordinate-ref", joint, channel)
                     for joint, channel in zip(joints, ("ANGLE", "LINEAR"))]
        angle, linear = [self.call("c3d-g6-coordinate-value", ref, self.get(self.source, "coordinates"))
                         for ref in self.refs]
        self.original_angle, y = angle, linear+self.base[1]
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip((A, B), HANDLES)]
        # A rotated lever no longer fills its WCS bounds. Its local dimensions
        # and the actual angle must be checked by LEVER_8 on every new drag.
        s, c = sin(angle), cos(angle)
        px, py, pz = self.pivot
        x, _, z = self.base
        w, h, depth = self.size
        lo, hi = self.lever_bounds
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [px+lo[0]*c-hi[1]*s, py+lo[0]*s+lo[1]*c, pz+lo[2]],
                       [px+hi[0]*c-lo[1]*s, py+hi[0]*s+hi[1]*c, pz+hi[2]]],
            [PATHS[1], [x, y, z], [x+w, y+h, z+depth]],
            [PATHS[2], [x, self.ceiling, z], [x+w, self.ceiling+self.stop_height, z+depth]]],
            list(HANDLES))
        self.boxes.clear()
        self.boxes.update(zip(PATHS, ("BOX" if angle == 0. else "UNPROVEN", "BOX", "BOX")))
        local = [hi[0], 0., 0.] if driver == A else [w, h, 0.]
        pick = self.cursor(0, angle)[3] if driver == A else [x+w, y+h, z]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", "On", 0.],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r14-start")
        if not expect_active:
            self.assertIsNone(self.g["*r14-pair*"])
            self.assertIsNone(self.g["*r14-guard*"])
            self.write.assert_not_called()
            return
        self.assertTrue(self.g["*r14-pair*"])
        self.assertTrue(self.g["*r14-guard*"])
        self.assertIsNone(self.g["*r12-branch*"])
        self.assertTrue(any(call.args[0] == PATHS[0] for call in self.lever.call_args_list))
        for path in PATHS[1:]:
            self.box.assert_any_call(path)

    def frame(self, index, angle, y, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        lever, block = rows
        self.assertEqual(lever[1:4], self.pivot)
        self.assertEqual(len(lever), 13)
        s, c = sin(angle), cos(angle)
        for actual, want in zip(lever[4:], (c, -s, 0., s, c, 0., 0., 0., 1.)):
            self.assertAlmostEqual(actual, want, places=8)
        self.assertEqual(block[1], self.base[0])
        self.assertAlmostEqual(block[2], y, places=8)
        self.assertEqual(block[3:], [self.base[2], 1., 0., 0., 0., 1., 0., 0., 0., 1.])
        right, top, _ = self.lever_bounds[1]
        self.assertLessEqual(self.pivot[1] + right*lever[7] + top*lever[8], block[2]+1.e-10)
        self.assertLess(block[2], self.ceiling-self.size[1])

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        rows = self.call("c3d-pv-rows", poses)
        self.assertEqual(rows, self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "ROTARY")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(self.detail("follower"), B if self.driver == A else A)
        self.assertEqual(self.detail("input"), "LEVER" if self.driver == A else "SLIDER")
        angle = atan2(rows[0][7], rows[0][4])
        self.assertAlmostEqual(self.detail("angle"), angle)
        self.assertAlmostEqual(self.detail("y"), rows[1][2])
        for ref, value in zip(self.refs, (angle, rows[1][2]-self.base[1])):
            self.assertAlmostEqual(self.call("c3d-g6-coordinate-value", ref, q), value)
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class RotaryLoopTests(RotaryFixture, TestCase):
    def test_rotated_extents_cannot_substitute_for_missing_local_shape_proof(self):
        self.rotary(.5, height(.5))
        self.lever.side_effect = lambda *_: "UNPROVEN"
        self.call("c3d-r14-start")
        for key in ("*r14-pair*", "*r14-guard*", "*r12-branch*", "*r10-wedge*", "*r8-pair*"):
            self.assertIsNone(self.g[key])
        self.write.assert_not_called()

    def test_mouse_turn_from_home_rotates_only_the_pin(self):
        self.rotary()
        self.events(tip(50, .03), ["CLICK", "tok", 70.])
        self.frame(0, .03, 8.)
        self.accepted(1, "FREE")
        self.assertEqual(self.detail("push-frames"), 0)

    def test_right_arrow_crosses_contact_and_enter_confirms_both_poses(self):
        start = angle_at(8.) - .005
        self.rotary(start)
        self.events(tip(30, start, 2), tip(50, start, 2), tip(70, start),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        for index in range(2):
            angle = start + (index+1)*radians(30.)*.020
            self.frame(index, angle, height(angle), mask=2)
        self.accepted(2, "PUSH")
        self.assertEqual(self.detail("push-frames"), 2)

    def test_withdrawal_lowers_the_lever_without_pulling_the_slider(self):
        self.rotary(.5, height(.5))
        self.events(tip(50, .53), tip(90, .51), ["CLICK", "tok", 110.])
        self.frame(0, .53, height(.53))
        self.frame(1, .51, height(.53))
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("push-frames"), 1)

    def test_repeated_arrow_at_wall_has_one_clipped_angular_receipt(self):
        start = angle_at(16.) - .005
        self.rotary(start, height(start))
        self.events(tip(30, start, 2), tip(50, start, 2), tip(70, start), ["CLICK", "tok", 90.])
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *PATHS[1:]))
        self.show.assert_not_called()
        self.frame(0, angle_at(16.), 16., mask=2)
        self.accepted(1, "STOP")
        bracket = self.get(self.g["*ci-hold*"], "bisection")
        self.assertEqual(self.get(bracket, "method"), "ROTARY_SUPPORT")
        self.assertEqual(self.get(bracket, "unit"), "RAD")
        self.assertLess(self.get(bracket, "safe-y"), 16.)
        self.assertGreaterEqual(self.get(bracket, "blocked-y"), 16.)

    def test_slider_driven_down_to_floor_returns_pin_to_zero(self):
        self.rotary(angle_at(2.2), 2.2, driver=B)
        self.events(slider(50, 1.9), ["CLICK", "tok", 70.])
        self.frame(0, 0., 2.)
        self.accepted(1, "LIMIT")

    def test_slider_up_to_wall_uses_linear_bracket_and_leaves_pin_at_rest(self):
        self.rotary(0., 15.9, driver=B)
        self.events(slider(50, 16.25), ["CLICK", "tok", 70.])
        self.frame(0, 0., 16.)
        self.accepted(1, "STOP")
        self.boundary.assert_called_once()
        bracket = self.get(self.g["*ci-hold*"], "bisection")
        self.assertEqual(self.get(bracket, "unit"), "MM")
        self.assertAlmostEqual(self.get(bracket, "safe"), .1)
        self.assertEqual(self.detail("push-frames"), 0)

    def test_overtravel_is_consumed_then_first_tangential_retreat_releases_pin(self):
        self.rotary(.8, height(.8))
        self.events(tip(50, .83), tip(90, .86), tip(130, .85), ["CLICK", "tok", 150.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        stop = angle_at(16.)
        self.frame(0, stop, 16.)
        # After latching, only the cursor delta between .86 and .85 applies.
        angle = atan2(sin(stop) + sin(.85) - sin(.86), cos(stop) + cos(.85) - cos(.86))
        self.frame(1, angle, 16.)
        self.accepted(2, "FREE")

    def test_stale_clipped_receipt_does_not_replace_prior_angular_pose(self):
        self.rotary(.78, height(.78))
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tip(50, .8), tip(90, .83), ["CLICK", "tok", 110.])
        self.frame(0, .8, height(.8))
        self.accepted(1, "PUSH", confirmed=False)

    def test_interrupted_lift_retry_and_escape_never_confirm_or_write(self):
        self.rotary(.5, height(.5))
        self.replies = [["STOP", "INPUT_CHANGED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tip(50, .53), tip(90, .53), ["CONFIRM_WAIT", "tok", 110.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 130.])
        first, retry = self.show.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "PUSH", confirmed=False)
        self.assertEqual(self.detail("push-frames"), 1)


class RotaryProfileTests(RotaryFixture, TestCase):
    pivot = [10., 5., 0.]
    lever_bounds = ([-3., -3., 0.], [30., 3., 10.])
    base = [16., 17., 0.]
    size = [30., 9., 10.]
    ceiling = 38.
    stop_height = 6.

    def test_translated_larger_lever_lifts_plate_using_actual_support(self):
        self.rotary(.30)
        self.assertEqual(self.lever.call_args.args[2], self.pivot)
        self.assertEqual(self.g["*r14-profile*"], [30., 3., 5., 29.])
        self.events(self.cursor(50, .33), ["CLICK", "tok", 70.])
        y = 5. + 30.*sin(.33) + 3.*cos(.33)
        self.frame(0, .33, y)
        self.accepted(1, "PUSH")
        self.assertAlmostEqual(self.detail("contact")[0], 10. + 30.*cos(.33) - 3.*sin(.33))
        self.assertAlmostEqual(self.detail("contact")[1], y)

    def test_wall_uses_actual_slider_thickness_and_stop_height(self):
        self.rotary(.8, 5. + 30.*sin(.8) + 3.*cos(.8))
        self.events(self.cursor(50, .83), ["CLICK", "tok", 70.])
        self.frame(0, asin((29.-5.) / hypot(30., 3.)) - atan2(3., 30.), 29.)
        self.accepted(1, "STOP")
        self.boundary.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *PATHS[1:]))
        self.assertAlmostEqual(self.detail("stop-gap"), 0.)

    def test_disjoint_extrusions_cannot_transmit_force(self):
        # Keep both INSERTs on the same plane. It is the local solid itself
        # that misses the slider's Z interval by one millimetre.
        self.lever_bounds = ([-3., -3., 11.], [30., 3., 21.])
        self.rotary(expect_active=False)

    def test_plate_covers_initial_tip_but_misses_sixty_degree_endpoint(self):
        self.base = [23., 17., 0.]
        self.size = [23., 9., 10.]
        self.rotary(expect_active=False)

    def test_native_profile_disagrees_with_world_bounds(self):
        self.lever.side_effect = lambda *_: ["PROFILE", [-3., -3., 0.], [29., 3., 10.]]
        self.rotary(expect_active=False)

    def test_wrapped_profile_and_reverse_input_use_translated_floor(self):
        self.lever.side_effect = lambda *args: [self.prove_lever(*args)]
        angle = asin((8.2-5.) / hypot(30., 3.)) - atan2(3., 30.)
        self.rotary(angle, 8.2, driver=B)
        self.events(["TICK", "tok", 50., [46., 7.9+9., 0.], 0], ["CLICK", "tok", 70.])
        self.frame(0, 0., 8.)
        self.accepted(1, "LIMIT")
