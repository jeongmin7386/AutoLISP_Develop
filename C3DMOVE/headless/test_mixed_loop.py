"""Example 14 through the assembled R15 PIN/slider/PIN/slider preview."""
from math import asin, atan2, cos, hypot, radians, sin, tan
from unittest import TestCase
from unittest.mock import patch

import support
from lisp import TRUE, cons
from test_collision import record
from test_rotary_loop import RotaryFixture, ZERO


PARTS = A, B, C, D = ("PART_001", "PART_002", "PART_003", "PART_004")
PATHS = ("34/33", "3B/3A", "42/41", "49/48", "4C")
HANDLES = tuple(path.split("/")[0] for path in PATHS[:4])
ORIGINS = ([0., 0., 0.], [16., 5., 0.], [10., 14., 0.], [28., 21., 0.])
WIDTHS = (22., 8., 26., 11.)
HOME = (0., 5., 0., 21.)


def ha(a):
    return 22.*sin(a) + 2.*cos(a)


def bc(c):
    return 9. + 6.*tan(c) - 2./cos(c)


def hc(c):
    return 14. + 26.*sin(c) + 2.*cos(c)


def angle_a(b):
    return asin(b/hypot(22., 2.)) - atan2(2., 22.)


def angle_c(b):
    # Invert (b-9) cos(c) = 6 sin(c) - 2 without using the Lisp solver.
    return atan2(b-9., 6.) + asin(2./hypot(6., b-9.))


def forward(a):
    b = max(5., ha(a))
    c = max(0., angle_c(b))
    return a, b, c, max(21., hc(c))


def coupled(d):
    c = max(0., asin((d-14.)/hypot(26., 2.)) - atan2(2., 26.))
    b = bc(c)
    return angle_a(b), b, c, d


def sample(ms, part, value, mask=0):
    i = PARTS.index(part)
    x, y, z = ORIGINS[i]
    w = WIDTHS[i]
    point = ([x+w*cos(value), y+w*sin(value), z] if part in (A, C)
             else [x+w, value+5., z])
    return ["TICK", "tok", float(ms), point, mask]


class MixedFixture(RotaryFixture):
    def setUp(self):
        # Jog 23 and CI8 retain the same presenter and read-only host contract.
        with patch.object(support, "rotary_core", support.mixed_core):
            super().setUp()
        self.g.update({"*r15-group*": None, "*r15-guard*": None})

    def prove_lever(self, path, angle, pivot):
        i = PATHS.index(path)
        if i not in (0, 2) or pivot != ORIGINS[i] or abs(angle-self.original[i]) > 1.e-10:
            return "UNPROVEN"
        return ["PROFILE", [-2., -2., 0.], [WIDTHS[i], 2., 10.]]

    def assembly(self, values):
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(part, self.call("c3d-g6-pose", origin, identity))
                for part, origin in zip(PARTS, ORIGINS)]
        joints = []
        for i, (part, origin) in enumerate(zip(PARTS, ORIGINS)):
            kind, axis = ("PIN", [0., 0., 1.]) if part in (A, C) else ("SLIDER", [0., 1., 0.])
            row = self.call("c3d-g6-joint-create", f"MATE_{i+1:03}", 1, kind, "WORLD", part,
                            rest, origin, axis, ZERO, axis)
            joints.append(self.get(row, "joint"))
        assembly = self.call("c3d-g6-assembly-create", 1, rest, None, joints, None)
        model, q = self.get(assembly, "model"), self.get(assembly, "coordinates")
        for ref, value, base in zip(self.references(joints), values, HOME):
            q = self.call("c3d-g6-coordinate-write", ref, value-base, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        return record(binding="mixed", serial=3, open=None, model=model, poses=poses, coordinates=q)

    def references(self, joints):
        return [self.call("c3d-g6-coordinate-ref", joint, channel)
                for joint, channel in zip(joints, ("ANGLE", "LINEAR", "ANGLE", "LINEAR"))]

    def coordinates(self, snapshot):
        q = self.get(snapshot, "coordinates")
        return tuple(self.call("c3d-g6-coordinate-value", ref, q)+base
                     for ref, base in zip(self.refs, HOME))

    def mixed(self, values=HOME, *, driver=A, source=None):
        self.driver = driver
        self.source = source if source is not None else self.assembly(values)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        poses = self.get(self.source, "poses")
        self.refs = self.references(self.get(self.get(self.source, "model"), "joints"))
        self.original = self.coordinates(self.source)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        # Recompute the four WCS envelopes on every fresh command. The proof
        # for either rotated lever must come from its actual local shape.
        self.boxes.clear()
        leaves = []
        for part, path, v, origin, w in zip(PARTS, PATHS, self.original, ORIGINS, WIDTHS):
            x, y, _ = origin
            self.boxes[path] = "BOX"
            if part in (A, C):
                s, c = sin(v), cos(v)
                lo = -2.*(s+c)
                leaves.append([path, [x+lo, y+lo, 0.], [x+w*c+2.*s, y+w*s+2.*c, 10.]])
                if v != 0.:
                    self.boxes[path] = "UNPROVEN"
            else:
                leaves.append([path, [x, v, 0.], [x+w, v+5., 10.]])
        wall = [PATHS[4], [28., 34., 0.], [39., 38., 10.]]
        self.boxes[PATHS[4]] = "BOX"
        scene = self.call("c3d-ci22-decode", ["OK", 0, *leaves, wall], list(HANDLES))
        i = PARTS.index(driver)
        local = [WIDTHS[i], 0. if driver in (A, C) else 5., 0.]
        pick = sample(0, driver, self.original[i])[3]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", "On", 0.],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r15-start")
        self.assertTrue(self.g["*r15-group*"])
        self.assertTrue(self.g["*r15-guard*"])
        self.assertIsNone(self.g["*r14-pair*"])
        for path in (PATHS[1], PATHS[3], PATHS[4]):
            self.box.assert_any_call(path)
        self.assertCountEqual([c.args[0] for c in self.lever.call_args_list], [PATHS[0], PATHS[2]])

    def frame(self, index, expected, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for part, row, origin, v in zip(PARTS, rows, ORIGINS, expected):
            x, y, z = origin
            angle = v if part in (A, C) else 0.
            s, c = sin(angle), cos(angle)
            xyz = [x, y if part in (A, C) else v, z]
            self.assertEqual(len(row), 13)
            for actual, want in zip(row[1:], [*xyz, c, -s, 0., s, c, 0., 0., 0., 1.]):
                self.assertAlmostEqual(actual, want, places=7)
        a, b, c, d = self.values(rows)
        self.assertLessEqual(ha(a), b+1.e-9)
        self.assertLessEqual(b, bc(c)+1.e-9)
        self.assertLessEqual(hc(c), d+1.e-9)
        self.assertLessEqual(d, 29.)

    @staticmethod
    def values(rows):
        return (atan2(rows[0][7], rows[0][4]), rows[1][2],
                atan2(rows[2][7], rows[2][4]), rows[3][2])

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses = self.get(snap, "poses")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        rows = self.call("c3d-pv-rows", poses)
        self.assertEqual(rows, self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "MIXED")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(self.detail("input"), "ABCD"[PARTS.index(self.driver)])
        self.assertEqual(len(self.detail("values")), 4)
        for actual, reported, coordinate in zip(self.values(rows), self.detail("values"), self.coordinates(snap)):
            self.assertAlmostEqual(actual, reported)
            self.assertAlmostEqual(actual, coordinate)
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class MixedLoopTests(MixedFixture, TestCase):
    def test_right_arrow_picks_up_last_slider_then_enter_confirms_all_four(self):
        start = coupled(21.)[0] - .004
        self.mixed(forward(start))
        self.events(sample(30, A, start, 2), sample(50, A, start, 2), sample(70, A, start),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        for i in range(2):
            self.frame(i, forward(start+(i+1)*radians(30.)*.020), mask=2)
        self.accepted(2, "PUSH")
        self.assertEqual(self.detail("max-moving"), 4)
        self.assertEqual(self.detail("chain-frames"), 2)
        self.assertEqual(self.detail("push-frames"), 2)

    def test_b_lifts_c_and_d_without_pulling_a(self):
        a, b, _, _ = coupled(25.)
        self.mixed(coupled(25.), driver=B)
        self.events(sample(50, B, b+.2), ["CLICK", "tok", 70.])
        c = angle_c(b+.2)
        self.frame(0, (a, b+.2, c, hc(c)))
        self.accepted(1, "PUSH")
        self.assertEqual(self.detail("max-moving"), 3)

    def test_c_turns_clockwise_and_drives_b_then_a_without_lowering_d(self):
        self.mixed(coupled(25.), driver=C)
        c = self.original[2] - .025
        self.events(sample(50, C, c), ["CLICK", "tok", 70.])
        self.frame(0, (angle_a(bc(c)), bc(c), c, 25.))
        self.accepted(1, "PUSH")
        self.assertEqual(self.detail("max-moving"), 3)

    def test_ceiling_clips_once_then_tangential_retreat_releases_only_a(self):
        self.mixed(forward(.375))
        self.events(sample(50, A, .408), sample(90, A, .43), sample(130, A, .42), ["CLICK", "tok", 150.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[3], PATHS[4]))
        a, b, c, d = coupled(29.)
        self.frame(0, (a, b, c, d))
        angle = atan2(sin(a)+sin(.42)-sin(.43), cos(a)+cos(.42)-cos(.43))
        self.frame(1, (angle, b, c, d))
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_interrupted_wall_retry_then_escape_does_not_write_or_double_count(self):
        self.mixed(forward(.375))
        self.replies = [["STOP", "INPUT_CHANGED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(sample(50, A, .408), sample(90, A, .408), ["CONFIRM_WAIT", "tok", 110.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 130.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP", confirmed=False)
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_stale_receipt_keeps_last_acknowledged_link_positions(self):
        self.mixed(forward(.35))
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(sample(50, A, .38), sample(90, A, .41), ["CLICK", "tok", 110.])
        self.frame(0, forward(.38))
        self.accepted(1, "PUSH", confirmed=False)
