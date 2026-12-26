"""Exercise the R19 prism and follower through the actual Jog presentation loop."""
from math import cos, degrees, hypot, pi, radians, sin, tau
from unittest import TestCase
from unittest.mock import Mock, patch

import support
from lisp import TRUE
from profile_mock import custom, ellipse, prism, track, trilobe
from test_cam_loop import A, B, FLAT, HANDLES, PATHS, PICK, ROLLER, cylinder, slide
from test_collision import record
from test_spring_loop import SpringFixture


def turn(ms, angle, mask=0):
    # The pick is inside the upper face of all three prisms.
    return ["TICK", "tok", float(ms), [8.*cos(angle), 8.*sin(angle), 10.], mask]


class ProfileFixture(SpringFixture):
    def setUp(self):
        with patch.object(support, "spring_core", support.profile_core):
            super().setUp()
        for method in ("box", "cylinder", "lever", "ramp"):
            name = "c3d_ci22_" + method
            self.g[name + "_11"] = self.g.pop(name + "_10")
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                     "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[name + "_25"] = self.g.pop(name + "_24")
        self.prisms = {}
        self.read_prism = Mock(side_effect=self.prisms.__getitem__)
        self.track = Mock(side_effect=track)
        self.g.update({"c3d_ci22_prism_11": self.read_prism, "c3d_ci22_track_11": self.track})

    def profile(self, kind, angle=0., *, vertices=None, driver=A, source=None, reference_count=0):
        self.kind, self.driver = kind, driver
        flat = kind == FLAT
        self.vertices = vertices or (ellipse() if flat else trilobe())
        self.radius = 0. if flat else 3.
        self.top = 21. if flat else 22.
        self.base = [0., self.reference(0.)[1], 0.]
        self.source = source if source is not None else self.assembly(angle, self.reference(angle)[1])
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        joints = self.get(self.get(self.source, "model"), "joints")
        self.refs = [self.call("c3d-g6-coordinate-ref", j, k)
                     for j, k in zip(joints, ("ANGLE", "LINEAR"))]
        self.original_angle, qy = self.coordinates(self.source)
        y = self.base[1]+qy
        poses = self.get(self.source, "poses")
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip((A, B), HANDLES)]

        # Native PRISM sees only the WCS contour from the last saved pose.
        packet = prism(self.vertices, self.original_angle)
        xs, ys, _ = zip(*packet[3:])
        self.prisms.update(zip(PATHS, (packet, "UNPROVEN", "UNPROVEN")))
        self.boxes.clear()
        self.boxes.update(zip(PATHS, ("UNPROVEN", "BOX" if flat else "UNPROVEN", "BOX")))
        self.cylinders.update(zip(PATHS, ("UNPROVEN", "UNPROVEN" if flat else cylinder(0., y, 3.),
                                          "UNPROVEN")))
        lo, hi = ([-16., y, 0.], [16., y+4., 10.]) if flat else ([-3., y-3., 0.], [3., y+3., 10.])
        scene = self.call("c3d-ci22-decode", ["OK", reference_count,
            [PATHS[0], [min(xs), min(ys), 0.], [max(xs), max(ys), 10.]],
            [PATHS[1], lo, hi], [PATHS[2], [-10., 25., 0.], [10., 27., 10.]]], list(HANDLES))
        local = [8., 0., 10.] if driver == A else PICK[kind]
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
        self.assertTrue(self.call("c3d-r19-active"))
        self.proven()

    def proven(self):
        self.read_prism.assert_any_call(PATHS[0])
        (self.box if self.kind == FLAT else self.cylinder).assert_any_call(PATHS[1])
        self.box.assert_any_call(PATHS[2])
        self.track.assert_called()

    def reference(self, angle):
        return track(self.vertices, self.radius, angle)

    def draw_spring(self, token, seq, mask, rows, spring):
        tag, x, bottom, top, z, coil, radius, spin, top_z = spring
        self.assertEqual(tag, "SPRING")
        self.assertAlmostEqual(x, 0.)
        self.assertAlmostEqual(bottom, rows[1][2]+25.-self.top)
        self.assertAlmostEqual(top, 25.)
        self.assertAlmostEqual(z, 5.)
        self.assertTrue(0. < coil < 10.)
        self.assertAlmostEqual(radius, self.radius)
        if self.radius:
            self.assertAlmostEqual(top_z, 10.)
        else:
            self.assertAlmostEqual(spin, 0.)
        return self.draw(token, seq, mask, rows)

    def frame(self, index, angle, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([r[0] for r in rows], list(HANDLES))
        cam, follower = rows
        s, c = sin(angle), cos(angle)
        self.assertEqual(len(cam), 13)
        for actual, want in zip(cam[1:], (0., 0., 0., c, -s, 0., s, c, 0., 0., 0., 1.)):
            self.assertAlmostEqual(actual, want)
        ref = self.reference(angle)
        self.assertAlmostEqual(follower[2], ref[1])
        self.assertAlmostEqual(self.show.call_args_list[index].args[4][7], ref[6])
        self.assertEqual(follower[1], 0.)
        self.assertEqual(follower[3:], [0., 1., 0., 0., 0., 1., 0., 0., 0., 1.])
        self.assertLess(follower[2], self.top)
        # Verify actual displayed separation independently. Project the
        # follower centre onto every finite edge to get the minimum distance.
        pts = [(cam[4]*x+cam[5]*y, cam[7]*x+cam[8]*y) for x, y, _ in self.vertices]
        if self.radius:
            distances = []
            for (x, y), (u, v) in zip(pts, pts[1:]+pts[:1]):
                dx, dy = u-x, v-y
                t = ((follower[2]-y)*dy-x*dx)/(dx*dx+dy*dy)
                t = min(1., max(0., t))
                distances.append(hypot(x+t*dx, y+t*dy-follower[2]))
            self.assertAlmostEqual(min(distances), self.radius, delta=1.e-9)
        else:
            self.assertAlmostEqual(max(y for x, y in pts), follower[2], delta=1.e-9)

    def metrics(self, report, angle):
        def field(key):
            return self.get(report, key)

        _, y, x, h, nx, ny, spin, low, high, _ = self.reference(angle)
        self.assertEqual(field("kind"), self.kind)
        self.assertEqual(field("facets"), len(self.vertices))
        self.assertAlmostEqual(field("angle-deg"), degrees(angle))
        self.assertTrue(0. <= field("phase-deg") < 360.)
        self.assertAlmostEqual(field("phase-deg"), degrees(angle) % 360.)
        self.assertAlmostEqual(field("turns"), angle/tau)
        self.assertAlmostEqual(field("follower-y"), y)
        self.assertAlmostEqual(field("lift"), y-self.base[1])
        self.assertAlmostEqual(field("gap"), 0., delta=1.e-9)
        self.assertAlmostEqual(field("stop-gap"), self.top-y)
        self.assertAlmostEqual(field("spring-length"), self.top-y)
        self.assertAlmostEqual(field("stroke"), high-low)
        self.assertAlmostEqual(field("compression"), y-low)
        if self.radius:
            self.assertAlmostEqual(field("spin-deg"), degrees(spin))
        self.assertEqual(field("pivot")[:2], [0., 0.])
        for key, expected in (("normal", [nx, ny, 0.]), ("contact", [x, h, 5.])):
            self.assertEqual(len(field(key)), 3)
            for actual, want in zip(field(key), expected):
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
        self.assertEqual(self.detail("type"), "PROFILE")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), A)
        self.assertEqual(self.detail("input"), "CAM")
        a, qy = self.coordinates(snap)
        self.assertAlmostEqual(self.detail("angle"), a)
        self.assertAlmostEqual(qy, rows[1][2]-self.base[1])
        self.metrics(self.g["*r8-detail*"], a)
        self.boundary.assert_not_called()
        self.alert.assert_not_called()
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class ProfileLoopTests(ProfileFixture, TestCase):
    def test_arrow_crosses_two_turns_on_polygonal_ellipse(self):
        a = 2.*tau-.004
        self.profile(FLAT, a)
        self.events(turn(30, a, 2), turn(50, a, 2), turn(70, a),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        step = radians(30.)*.020
        self.frame(0, a+step, mask=2)
        self.last(2, a+2.*step, "RETURN", mask=2)

    def test_trilobe_reverses_through_a_vertex_and_keeps_the_roller_tangent(self):
        self.profile(ROLLER, -.024)
        self.events(turn(50, -.002), turn(90, .026), turn(130, .003), ["CLICK", "tok", 150.])
        self.frame(0, -.002)
        self.frame(1, .026)
        self.last(3, .003, "PUSH")

    def test_custom_high_dwell_advances_cam_at_constant_follower_height(self):
        self.profile(FLAT, radians(158.), vertices=custom(180))
        self.events(turn(50, radians(160.)), ["CLICK", "tok", 70.])
        self.last(1, radians(160.), "TRACK")
        self.assertAlmostEqual(self.detail("follower-y"), 14.)

    def test_follower_selection_cannot_choose_an_inverse_branch(self):
        self.profile(ROLLER, driver=B)
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(slide(50, ROLLER, 14.), ["CANCEL", "USER_CANCELLED"])
        self.show.assert_not_called()
        self.assertEqual(self.g["*sm-holds*"], 1)
        self.assertIn("PROFILE_DRIVE_CAM_ONLY", str(self.g["*c3d-jm-notice*"]))
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])

    def test_stale_presentation_cannot_advance_negative_turn_or_spoke(self):
        a = -tau-.05
        self.profile(ROLLER, a)
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["PREVIEW_SHOWN", "tok", 1]]
        with self.assertRaisesRegex(ValueError, "PREVIEW_SHOW|RECEIPT_INVALID"):
            self.events(turn(50, a-.025), turn(90, a-.05), ["CLICK", "tok", 110.])
        self.last(1, a-.025, "PUSH", confirmed=False)

    def test_escape_discards_ellipse_edge_change(self):
        self.profile(FLAT, .07)
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(turn(50, .10), ["CONFIRM_WAIT", "tok", 70.], ["CANCEL", "USER_CANCELLED"])
        self.last(1, .10, "PUSH", confirmed=False)
