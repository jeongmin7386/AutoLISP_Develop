"""Move all three PINs of Example 15 using the R16 Jog and collision loop."""
from math import asin, atan2, cos, degrees, hypot, radians, sin
from unittest import TestCase
from unittest.mock import patch

import support
from lisp import TRUE, cons
from test_collision import record
from test_rotary_loop import RotaryFixture, ZERO

PARTS = A, B, C = ("PART_001", "PART_002", "PART_003")
PATHS = ("34/33", "3B/3A", "42/41", "45")
HANDLES = tuple(path.split("/")[0] for path in PATHS[:3])
ORIGINS = ([0., 0., 0.], [8., 10., 0.], [16., 20., 0.])
HOME = (0., 0., 0.)
AXIS = [0., 0., 1.]


def tip(a):
    return 24.*cos(a)-2.*sin(a), 24.*sin(a)+2.*cos(a)


def follow(a):
    # Invert the signed distance from the lower tip to the upper underside.
    x, y = tip(a)
    x, y = x-8., y-10.
    return max(0., atan2(y, x)+asin(2./hypot(x, y)))


def lead(b):
    return b + asin((10.*cos(b)-8.*sin(b)-2.) / hypot(24., 2.)) - atan2(2., 24.)


def forward(a):
    b = follow(a)
    return a, b, follow(b)


def reverse(c):
    b = lead(c)
    return lead(b), b, c


WALL = reverse(asin(10./hypot(24., 2.))-atan2(2., 24.))


def sample(ms, driver, angle, mask=0):
    x, y, z = ORIGINS[PARTS.index(driver)]
    return ["TICK", "tok", float(ms), [x+24.*cos(angle), y+24.*sin(angle), z], mask]


class LeverFixture(RotaryFixture):
    def setUp(self):
        with patch.object(support, "rotary_core", support.lever_core):
            super().setUp()
        self.g.update({"*r15-group*": None, "*r15-guard*": None,
                       "*r16-group*": None, "*r16-guard*": None})

    def prove_lever(self, path, angle, pivot):
        i = PATHS.index(path)
        if i >= 3 or pivot != ORIGINS[i] or abs(angle-self.original[i]) > 1.e-10:
            return "UNPROVEN"
        return ["PROFILE", [-2., -2., 0.], [24., 2., 10.]]

    def references(self, joints):
        return [self.call("c3d-g6-coordinate-ref", joint, "ANGLE") for joint in joints]

    def assembly(self, values):
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(p, self.call("c3d-g6-pose", o, identity)) for p, o in zip(PARTS, ORIGINS)]
        joints = []
        for i, (part, origin) in enumerate(zip(PARTS, ORIGINS)):
            row = self.call("c3d-g6-joint-create", f"MATE_{i+1:03}", 1, "PIN", "WORLD", part,
                            rest, origin, AXIS, ZERO, AXIS)
            joints.append(self.get(row, "joint"))
        asm = self.call("c3d-g6-assembly-create", 1, rest, None, joints, None)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        for ref, value in zip(self.references(joints), values):
            q = self.call("c3d-g6-coordinate-write", ref, value, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        return record(binding="lever", serial=3, open=None, model=model, poses=poses, coordinates=q)

    def coordinates(self, snapshot):
        q = self.get(snapshot, "coordinates")
        return tuple(self.call("c3d-g6-coordinate-value", ref, q) for ref in self.refs)

    def levers(self, values=HOME, *, driver=A, source=None):
        self.driver = driver
        self.source = source if source is not None else self.assembly(values)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        self.refs = self.references(self.get(self.get(self.source, "model"), "joints"))
        self.original = self.coordinates(self.source)
        poses = self.get(self.source, "poses")
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        # A fresh command sees the WCS extents of the already rotated blocks.
        self.boxes.clear()
        leaves = []
        for path, angle, (x, y, _) in zip(PATHS, self.original, ORIGINS):
            s, c = sin(angle), cos(angle)
            lo = -2.*(s+c)
            leaves.append([path, [x+lo, y+lo, 0.], [x+24.*c+2.*s, y+24.*s+2.*c, 10.]])
            self.boxes[path] = "UNPROVEN" if angle else "BOX"
        self.boxes[PATHS[3]] = "BOX"
        wall = [PATHS[3], [35., 30., 0.], [43., 34., 10.]]
        scene = self.call("c3d-ci22-decode", ["OK", 0, *leaves, wall], list(HANDLES))
        pick = sample(0, driver, self.original[PARTS.index(driver)])[3]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=[24., 0., 0.], origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", "On", 0.],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r16-start")
        self.assertTrue(self.g["*r16-group*"])
        self.assertTrue(self.g["*r16-guard*"])
        self.assertIsNone(self.g["*r15-group*"])
        self.box.assert_any_call(PATHS[3])
        self.assertCountEqual([c.args[0] for c in self.lever.call_args_list], PATHS[:3])

    def frame(self, index, expected, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for row, origin, angle in zip(rows, ORIGINS, expected):
            c, s = cos(angle), sin(angle)
            self.assertEqual(len(row), 13)
            for actual, want in zip(row[1:], [*origin, c, -s, 0., s, c, 0., 0., 0., 1.]):
                self.assertAlmostEqual(actual, want, places=7)
        for gap in self.gaps(rows):
            self.assertGreaterEqual(gap, -1.e-9)

    @staticmethod
    def gaps(rows):
        # Project all four corners from each actual shown matrix onto the next
        # lever's underside normal. This also covers separated or reversed tips.
        result = []
        for low, high in zip(rows, rows[1:]):
            normal = []
            for x in (-2., 24.):
                for y in (-2., 2.):
                    dx = low[1]+low[4]*x+low[5]*y-high[1]
                    dy = low[2]+low[7]*x+low[8]*y-high[2]
                    normal.append(dx*high[5]+dy*high[8])
            result.append(-2.-max(normal))
        result.append(30.-rows[2][2]-24.*rows[2][7]-2.*rows[2][8])
        return result

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses = self.get(snap, "poses")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "LEVER")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(self.detail("input"), "ABC"[PARTS.index(self.driver)])
        self.assertEqual(len(self.detail("values")), 3)
        self.assertEqual(len(self.detail("gaps")), 3)
        self.assertEqual(len(self.detail("contacts")), 3)
        measured = self.gaps(self.draws[seq-1][3])
        for i, (v, q) in enumerate(zip(self.detail("values"), self.coordinates(snap))):
            self.assertAlmostEqual(v, q)
            self.assertAlmostEqual(self.detail("abc"[i]+"-deg"), degrees(q))
            gap = self.detail("gaps")[i]
            self.assertAlmostEqual(gap, measured[i])
            self.assertGreaterEqual(gap, -1.e-9)
            pt = self.detail("contacts")[i]
            if gap > 1.e-6:
                self.assertIsNone(pt)
            elif abs(gap) < 1.e-9:
                x, y, _ = ORIGINS[i]
                tx, ty = tip(q)
                self.assertAlmostEqual(pt[0], x+tx)
                self.assertAlmostEqual(pt[1], y+ty)
                self.assertAlmostEqual(pt[2], 5.)
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class LeverLoopTests(LeverFixture, TestCase):
    def test_right_arrow_engages_c_then_enter_confirms_three_pins(self):
        start = reverse(0.)[0]-.004
        self.levers(forward(start))
        self.events(sample(30, A, start, 2), sample(50, A, start, 2), sample(70, A, start),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        for i in range(2):
            self.frame(i, forward(start+(i+1)*radians(30.)*.020), mask=2)
        self.accepted(2, "PUSH")
        self.assertEqual(self.detail("max-moving"), 3)
        self.assertEqual(self.detail("chain-frames"), 2)
        self.assertEqual(self.detail("push-frames"), 2)

    def test_b_drives_c_forward_then_a_back_without_pulling(self):
        a, b, _ = forward(.46)
        self.levers(forward(a), driver=B)
        self.events(sample(50, B, b+.03), sample(90, B, b-.008), ["CLICK", "tok", 110.])
        c = follow(b+.03)
        self.frame(0, (a, b+.03, c))
        self.frame(1, (lead(b-.008), b-.008, c))
        self.accepted(2, "PUSH")
        self.assertEqual(self.detail("max-moving"), 2)
        self.assertEqual(self.detail("chain-frames"), 0)

    def test_separated_levers_switch_support_to_heel_when_b_turns_past_a(self):
        self.levers((.20, .19, 0.), driver=B)
        self.events(sample(50, B, .22), ["CLICK", "tok", 70.])
        self.frame(0, (.20, .22, 0.))
        self.accepted(1, "FREE")
        self.assertEqual(self.detail("contacts"), [None, None, None])
        self.assertEqual(self.detail("max-moving"), 1)

    def test_ceiling_clips_once_then_releases_a_only(self):
        self.levers(forward(.49))
        self.events(sample(50, A, .525), sample(90, A, .55), sample(130, A, .54), ["CLICK", "tok", 150.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[2], PATHS[3]))
        a, b, c = WALL
        x = 16.+tip(c)[0]
        for actual, want in zip(self.boundary.call_args.args[7:], [x, 30., 0., x, 30., 10.]):
            self.assertAlmostEqual(actual, want)
        self.frame(0, WALL)
        angle = atan2(sin(a)+sin(.54)-sin(.55), cos(a)+cos(.54)-cos(.55))
        self.frame(1, (angle, b, c))
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_interrupted_wall_retry_then_escape_no_write_no_double_count(self):
        self.levers(forward(.49))
        self.replies = [["STOP", "INPUT_CHANGED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(sample(50, A, .525), sample(90, A, .525), ["CONFIRM_WAIT", "tok", 110.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 130.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP", confirmed=False)
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_stale_wall_receipt_cannot_replace_last_acknowledged_three_angles(self):
        self.levers(forward(.47))
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(sample(50, A, .50), sample(90, A, .53), ["CLICK", "tok", 110.])
        self.frame(0, forward(.50))
        self.accepted(1, "PUSH", confirmed=False)
