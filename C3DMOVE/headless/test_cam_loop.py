"""Exercises examples 16 and 16B through the R17 mouse/Jog presentation loop."""
from math import asin, atan2, cos, degrees, hypot, radians, sin, sqrt
from unittest import TestCase
from unittest.mock import Mock, patch

import support
from lisp import TRUE
from test_collision import record
from test_rotary_loop import A, B, HANDLES, PATHS, RotaryFixture


FLAT, ROLLER = "FLAT", "ROLLER"
HOME = {FLAT: 11., ROLLER: 14.}
LIMIT = {FLAT: 13., ROLLER: 16.}
FLOOR = {FLAT: 10., ROLLER: sqrt(153.)}
PICK = {FLAT: [8., 0., 10.], ROLLER: [3., 0., 10.]}


def height(kind, a):
    rise = 10. if kind == FLAT else sqrt(13.**2 - (4.*cos(a))**2)
    return 4.*sin(a) + rise


def angle_at(kind, y):
    # For the roller, eliminate cos²(a) from the squared centre distance.
    return asin((y-10.)/4. if kind == FLAT else (y*y-153.)/(8.*y))


def turn(ms, angle, mask=0):
    return ["TICK", "tok", float(ms), [14.*cos(angle), 14.*sin(angle), 0.], mask]


def slide(ms, kind, y):
    x, _, z = PICK[kind]
    return ["TICK", "tok", float(ms), [x, y, z], 0]


def cylinder(x, y, r):
    return ["CYLINDER", [x, y, 0.], [x, y, 10.], r]


class CamFixture(RotaryFixture):
    def setUp(self):
        # Same WORLD PIN / SLIDER registration as R14, new native ABI.
        with patch.object(support, "rotary_core", support.cam_core):
            super().setUp()
        self.g.pop("c3d_ci22_box_8")
        self.g.pop("c3d_ci22_lever_8")
        self.cylinders = {}
        self.cylinder = Mock(side_effect=self.cylinders.__getitem__)
        self.g.update({
            "*r15-group*": None, "*r15-guard*": None, "*r16-group*": None, "*r16-guard*": None,
            "*r17-pair*": None, "*r17-guard*": None, "*r17-profile*": None,
            "c3d_ci22_box_9": self.box, "c3d_ci22_cylinder_9": self.cylinder,
            "c3d_ci22_lever_9": lambda *_: "UNPROVEN", "c3d_ci22_ramp_9": lambda *_: "UNPROVEN",
        })

    def cam(self, kind, angle=0., y=None, *, driver=A, source=None, loose_bounds=False):
        self.kind, self.driver = kind, driver
        self.base = [0., HOME[kind], 0.]
        if y is None:
            y = self.base[1]
        self.source = source if source is not None else self.assembly(angle, y)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        poses = self.get(self.source, "poses")
        joints = self.get(self.get(self.source, "model"), "joints")
        self.refs = [self.call("c3d-g6-coordinate-ref", j, k)
                     for j, k in zip(joints, ("ANGLE", "LINEAR"))]
        self.original_angle, qy = self.coordinates(self.source)
        y = self.base[1] + qy
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip((A, B), HANDLES)]
        # CAD can report the true WCS envelope or a wider envelope obtained
        # from the transformed local box. The native axis stays identical.
        x, h = 4.*cos(self.original_angle), 4.*sin(self.original_angle)
        radius = 10.*(cos(self.original_angle)+sin(self.original_angle)) if loose_bounds else 10.
        flat = kind == FLAT
        self.boxes.clear()
        self.boxes.update(zip(PATHS, ("UNPROVEN", "BOX" if flat else "UNPROVEN", "BOX")))
        self.cylinders.update(zip(PATHS, (cylinder(x, h, 10.),
                                          "UNPROVEN" if flat else cylinder(0., y, 3.), "UNPROVEN")))
        lo, hi, wall = ([-8., y, 0.], [8., y+4., 10.], 17.) if flat else (
            [-3., y-3., 0.], [3., y+3., 10.], 19.)
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [x-radius, h-radius, 0.], [x+radius, h+radius, 10.]],
            [PATHS[1], lo, hi], [PATHS[2], [-9., wall, 0.], [9., wall+4., 10.]]], list(HANDLES))
        local = [14., 0., 0.] if driver == A else PICK[kind]
        pick = (turn(0, self.original_angle) if driver == A else slide(0, kind, y))[3]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=local, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", "On", 0.],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r17-start")
        self.assertTrue(self.g["*r17-pair*"])
        self.assertTrue(self.g["*r17-guard*"])
        self.assertIsNone(self.g["*r14-pair*"])
        self.proven()

    def proven(self):
        self.cylinder.assert_any_call(PATHS[0])
        (self.box if self.kind == FLAT else self.cylinder).assert_any_call(PATHS[1])
        self.box.assert_any_call(PATHS[2])

    def coordinates(self, snapshot):
        q = self.get(snapshot, "coordinates")
        return tuple(self.call("c3d-g6-coordinate-value", ref, q) for ref in self.refs)

    def frame(self, index, angle, y, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([r[0] for r in rows], list(HANDLES))
        cam, follower = rows
        self.assertEqual(cam[1:4], [0., 0., 0.])
        self.assertEqual(len(cam), 13)
        s, c = sin(angle), cos(angle)
        for actual, want in zip(cam[4:], (c, -s, 0., s, c, 0., 0., 0., 1.)):
            self.assertAlmostEqual(actual, want, places=7)
        self.assertEqual(follower[1], 0.)
        self.assertAlmostEqual(follower[2], y, places=7)
        self.assertEqual(follower[3:], [0., 1., 0., 0., 0., 1., 0., 0., 0., 1.])
        # Check separation from the shown matrices, independently of the solver.
        x, dy = 4.*cam[4], follower[2]-4.*cam[7]
        if self.kind == FLAT:
            self.assertLessEqual(abs(x), 8.)
            self.assertGreaterEqual(dy, 10.-1.e-9)
        else:
            self.assertGreaterEqual(hypot(x, dy), 13.-1.e-9)
        self.assertLessEqual(follower[2], LIMIT[self.kind]+1.e-10)

    def metrics(self, report, angle, y):
        def field(key):
            return self.get(report, key)

        self.assertEqual(field("kind"), self.kind)
        self.assertAlmostEqual(field("angle-deg"), degrees(angle))
        self.assertAlmostEqual(field("follower-y"), y)
        self.assertAlmostEqual(field("stop-gap"), LIMIT[self.kind]-y)
        x, h = 4.*cos(angle), 4.*sin(angle)
        self.assertAlmostEqual(field("cam-center")[0], x)
        self.assertAlmostEqual(field("cam-center")[1], h)
        if self.kind == FLAT:
            gap, nx, ny = y-h-10., 0., 1.
        else:
            separation = hypot(x, y-h)
            gap, nx, ny = separation-13., -x/separation, (y-h)/separation
        self.assertAlmostEqual(field("gap"), gap)
        if gap > 1.e-7:
            self.assertIsNone(field("contact"))
        else:
            self.assertEqual(len(field("normal")), 3)
            self.assertEqual(len(field("contact")), 3)
            for actual, want in zip(field("normal"), [nx, ny, 0.]):
                self.assertAlmostEqual(actual, want)
            for actual, want in zip(field("contact"), [x+10.*nx, h+10.*ny, 5.]):
                self.assertAlmostEqual(actual, want)

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses = self.get(snap, "poses")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        rows = self.call("c3d-pv-rows", poses)
        self.assertEqual(rows, self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "CAM")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(self.detail("follower"), B if self.driver == A else A)
        self.assertEqual(self.detail("input"), "CAM" if self.driver == A else "FOLLOWER")
        a, y = atan2(rows[0][7], rows[0][4]), rows[1][2]
        self.assertAlmostEqual(self.detail("angle"), a)
        self.assertAlmostEqual(self.detail("y"), y)
        qa, qy = self.coordinates(snap)
        self.assertAlmostEqual(qa, a)
        self.assertAlmostEqual(qy, y-self.base[1])
        self.metrics(self.g["*r8-detail*"], a, y)
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class CamLoopTests(CamFixture, TestCase):
    def test_stale_unrotated_center_cannot_arm_saved_rotated_cam(self):
        # Both the stale and current cylinder fit the conservative envelope.
        self.cam(ROLLER, .5, height(ROLLER, .5), loose_bounds=True)
        self.cylinders[PATHS[0]] = cylinder(4., 0., 10.)
        self.call("c3d-r17-start")
        self.assertIsNone(self.g["*r17-pair*"])
        self.assertIsNone(self.g["*r17-guard*"])
        self.assertIsNone(self.g["*r14-pair*"])
        self.write.assert_not_called()

    def test_flat_right_arrow_picks_up_follower_then_enter_confirms(self):
        a = angle_at(FLAT, HOME[FLAT])-.005
        self.cam(FLAT, a)
        self.events(turn(30, a, 2), turn(50, a, 2), turn(70, a),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        for i in range(2):
            angle = a+(i+1)*radians(30.)*.020
            self.frame(i, angle, height(FLAT, angle), mask=2)
        self.accepted(2, "PUSH")
        self.assertEqual(self.detail("push-frames"), 2)

    def test_roller_lifts_then_stays_as_cam_withdraws(self):
        self.cam(ROLLER, .50, height(ROLLER, .50))
        self.events(turn(50, .53), turn(90, .51), ["CLICK", "tok", 110.])
        y = height(ROLLER, .53)
        self.frame(0, .53, y)
        self.frame(1, .51, y)
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("push-frames"), 1)

    def test_descending_roller_closes_gap_before_turning_cam_then_separates(self):
        y = height(ROLLER, .5)
        self.cam(ROLLER, .5, y+.1, driver=B)
        self.events(slide(50, ROLLER, y+.03), slide(90, ROLLER, y-.07),
                    slide(130, ROLLER, y-.02), ["CLICK", "tok", 150.])
        angle = angle_at(ROLLER, y-.07)
        self.frame(0, .5, y+.03)
        self.frame(1, angle, y-.07)
        self.frame(2, angle, y-.02)
        self.accepted(3, "FREE")
        self.assertEqual(self.detail("push-frames"), 1)

    def test_roller_clips_once_and_latches_on_repeated_arrow(self):
        wall = angle_at(ROLLER, LIMIT[ROLLER])
        a = wall-.005
        self.cam(ROLLER, a, height(ROLLER, a))
        self.events(turn(30, a, 2), turn(50, a, 2), turn(70, a), ["CLICK", "tok", 90.])
        self.boundary.assert_called_once()
        self.show.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", *PATHS[1:]))
        for got, want in zip(self.boundary.call_args.args[7:], [0., 19., 0., 0., 19., 10.]):
            self.assertAlmostEqual(got, want)
        self.frame(0, wall, LIMIT[ROLLER], mask=2)
        self.accepted(1, "STOP")
        hit = self.get(self.g["*ci-hold*"], "bisection")
        self.assertEqual(self.get(hit, "method"), "CAM_SUPPORT")
        self.assertEqual(self.get(hit, "unit"), "RAD")
        self.assertAlmostEqual(self.get(hit, "safe"), .005)

    def test_follower_up_to_ceiling_leaves_cam_at_rest(self):
        self.cam(FLAT, y=12.9, driver=B)
        self.events(slide(50, FLAT, 13.2), ["CLICK", "tok", 70.])
        self.frame(0, 0., 13.)
        self.accepted(1, "STOP")
        for got, want in zip(self.boundary.call_args.args[7:], [-8., 17., 0., 8., 17., 10.]):
            self.assertAlmostEqual(got, want)
        hit = self.get(self.g["*ci-hold*"], "bisection")
        self.assertEqual(self.get(hit, "unit"), "MM")
        self.assertAlmostEqual(self.get(hit, "safe"), .1)
        self.assertEqual(self.detail("push-frames"), 0)

    def test_stale_wall_receipt_preserves_last_confirmable_lift(self):
        self.cam(FLAT, .80, height(FLAT, .80))
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(turn(50, .83), turn(90, .86), ["CLICK", "tok", 110.])
        self.frame(0, .83, height(FLAT, .83))
        self.accepted(1, "PUSH", confirmed=False)

    def test_interrupted_roller_retry_then_escape_never_confirms_or_writes(self):
        self.cam(ROLLER, .50, height(ROLLER, .50))
        self.replies = [["STOP", "INPUT_CHANGED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(turn(50, .53), turn(90, .53), ["CONFIRM_WAIT", "tok", 110.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 130.])
        first, retry = self.show.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "PUSH", confirmed=False)
        self.assertEqual(self.detail("push-frames"), 1)
