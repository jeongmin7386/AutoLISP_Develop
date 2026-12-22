"""Evaluate the release's four-bar branch selection and numerical IK kernels."""
import math
import unittest
from unittest.mock import patch

from lisp import Sym
from support import core


def record(**fields):
    return [core().call("cons", Sym(key), value) for key, value in fields.items()]


def field(key, data):
    return core().call("c3d-get", Sym(key), data)


class FourBarContinuityTests(unittest.TestCase):
    """Parallelogram with two physical solutions; each sample starts at the last pose."""

    def linkage(self, side, horizontal_offset=0.0):
        call = core().call
        z = [0.0, 0.0, 1.0]
        left, right = [horizontal_offset, side, 0.0], [2.0 + horizontal_offset, side, 0.0]
        joints = []
        poses = [[part, *call("c3d-g6-world-pose")] for part in ("A", "B", "C")]
        inputs = [
            ("WORLD", "A", [0.0, 0.0, 0.0]),
            ("A", "B", left),
            ("B", "C", right),
            ("WORLD", "C", [2.0, 0.0, 0.0]),
        ]
        for idx, (a, b, anchor) in enumerate(inputs):
            frame = record(**{"POINT-A": anchor, "AXIS-A": z})
            joints.append(record(ID=str(idx), REV=1, TYPE="PIN", A=a, B=b, FRAME=frame))
        context = record(A="A", B="B", C="C", CHAIN=joints)
        # Pose alone cannot recover how many turns a joint has accumulated.
        coordinates = [[str(idx), *record(ANGLE=4 * math.pi)] for idx in range(4)]
        return record(JOINTS=joints), poses, coordinates, context

    def test_both_branches_remain_closed_through_forward_and_reverse_steps(self):
        call = core().call
        for side in (1.0, -1.0):
            with self.subTest(side=side):
                model, poses, q, context = self.linkage(side)
                theta = 0.0
                for step in (0.015, 0.025, -0.02, -0.02):
                    geometry = call("c3d-if-geometry", context, poses)
                    candidate = call("c3d-if-four-candidate", model, poses, q, context, geometry, step)
                    self.assertTrue(candidate)
                    poses, q = field("POSES", candidate), field("COORDINATES", candidate)
                    theta += step
                    # An ideal parallelogram's coupler translates, and both side links turn together.
                    for part, x, pivot_x in (("A", 0, 0), ("B", 2, 2), ("C", 2, 2)):
                        pose = call("c3d-g6-data-pose", part, poses)
                        point = call("c3d-g6-pose-to-world", pose, [x, side, 0.0])
                        expected = [pivot_x - side * math.sin(theta), side * math.cos(theta), 0.0]
                        self.assertLess(math.dist(point, expected), 1e-9)
                    for idx, sign in enumerate((1, -1, 1, 1)):
                        self.assertAlmostEqual(field("ANGLE", q[idx][1:]), 4 * math.pi + sign * theta)

    def test_ambiguous_toggle_and_excessive_joint_increment(self):
        call = core().call
        model, poses, q, context = self.linkage(1.0)
        geometry = call("c3d-if-geometry", context, poses)
        self.assertFalse(call("c3d-if-four-candidate", model, poses, q, context, geometry, 0.08))
        _, collapsed, _, collapsed_context = self.linkage(0.0, horizontal_offset=1.0)
        self.assertTrue(field("SINGULAR", call("c3d-if-geometry", collapsed_context, collapsed)))

    def test_wrapped_angles_follow_previous_turns_in_both_directions(self):
        call = core().call
        for sign in (1, -1):
            previous = sign * math.radians(895)
            for magnitude in (899, 901, 905, 903, 899):
                principal = math.radians((sign * magnitude + 180) % 360 - 180)
                previous = call("c3d-g6-twist-near", principal, previous)
                self.assertAlmostEqual(previous, sign * math.radians(magnitude))


class InverseKinematicsTests(unittest.TestCase):
    def test_pin_and_slider_planners_validate_and_limit_each_step(self):
        call = core().call
        origin, z_axis = [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]
        local = [1.0, 0.0, 0.0]
        for kind, target in (("PIN", [0.0, 1.0, 0.0]), ("SLIDER", [1.0, 0.0, 2.0])):
            # Start each synthetic session with an empty topology cache.
            with self.subTest(kind=kind), patch.dict(core().globals, {"*c3d-if-topology*": None}):
                poses = [["A", *call("c3d-g6-world-pose")]]
                registration = call("c3d-g6-joint-create", "joint", 1, kind, "WORLD", "A",
                                    poses, origin, z_axis, origin, z_axis)
                self.assertEqual(field("STATUS", registration), "READY")
                joint = field("JOINT", registration)
                assembly = call("c3d-g6-assembly-create", 1, poses, None, [joint], None)
                self.assertEqual(field("STATUS", assembly), "READY")
                model, coordinates = field("MODEL", assembly), field("COORDINATES", assembly)
                q = 0.0
                for _ in range(2):
                    plan = call("c3d-ik-plan-core", model, poses, coordinates, "A", local, target)
                    self.assertEqual(field("PLANNER", plan), "FAST_" + kind)
                    self.assertEqual(field("STATUS", plan), "CANDIDATE")
                    self.assertEqual(field("STATUS", field("CHECK", plan)), "VALID")
                    poses, coordinates = field("POSES", plan), field("COORDINATES", plan)
                    pose = call("c3d-g6-data-pose", "A", poses)
                    world = call("c3d-g6-pose-to-world", pose, local)
                    # Without a drag-session scale cache, slider units track
                    # the handle distance from the registered joint origin.
                    q += 0.04 if kind == "PIN" else 0.04 * math.hypot(1.0, q)
                    expected = [math.cos(q), math.sin(q), 0.0] if kind == "PIN" else [1.0, 0.0, q]
                    self.assertLess(math.dist(world, expected), 1e-9)
                    self.assertAlmostEqual(field("TARGET-ERROR", plan), math.dist(expected, target))
                stationary = call("c3d-ik-plan-core", model, poses, coordinates, "A", local, world)
                self.assertEqual(field("STATUS", stationary), "HOLD")

    def test_duplicate_hard_constraint_leaves_single_allowed_direction(self):
        call = core().call
        basis = call("c3d-ik-basis", [[1.0, 1.0], [3.0, 3.0]])
        self.assertEqual(len(basis), 1)
        step = call("c3d-ik-orthogonal", [1.0, 0.0], basis)
        self.assertLess(math.dist(step, [0.5, -0.5]), 1e-10)

    def test_damped_inverse_step_moves_two_link_endpoint_to_target(self):
        # Known 2R fixture in radians with unit-length links. FK/Jacobian are
        # independent fixture geometry; all inverse steps use the actual core.
        def endpoint(a, b):
            return [math.cos(a) + math.cos(a + b), math.sin(a) + math.sin(a + b)]

        target = endpoint(0.6, 0.9)
        a, b = 0.5, 1.1
        for _ in range(6):
            x, y = endpoint(a, b)
            jacobian = [[-y, -math.sin(a + b)], [x, math.cos(a + b)]]
            dq = core().call("c3d-ik-lsq", jacobian, [x - target[0], y - target[1]], 2, 1e-4)
            a, b = a + dq[0], b + dq[1]
        self.assertLess(math.dist(endpoint(a, b), target), 1e-9)
        self.assertLess(math.dist([a, b], [0.6, 0.9]), 1e-8)

    def test_singular_jacobian_damping_yields_finite_minimum_norm_update(self):
        step = core().call("c3d-ik-lsq", [[1.0, 1.0], [0.0, 0.0]], [-1.0, 3.0], 2, 0.5)
        self.assertLess(math.dist(step, [1.0 / 2.25] * 2), 1e-10)
