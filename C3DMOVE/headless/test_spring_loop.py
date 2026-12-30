"""Short CMOVE strokes across the full-turn and follower reversals in R18."""
from math import asin, cos, degrees, hypot, pi, radians, sin, sqrt, tau
from unittest import TestCase
from unittest.mock import patch

import support
from lisp import TRUE
from test_cam_loop import A, B, FLAT, HANDLES, PATHS, PICK, ROLLER, CamFixture, cylinder, slide
from test_collision import record


HOME = {FLAT: 10., ROLLER: 12.}
CEILING = {FLAT: 19., ROLLER: 20.}


def height(kind, a):
    return 5.*sin(a) + (10. if kind == FLAT else sqrt(169.-25.*cos(a)**2))


def spin(angle):
    # Integrate the tangential velocity including the line-of-centres change.
    return (13.*(asin(5.*cos(angle)/13.)-asin(5./13.))-10.*angle)/3.


def turn(ms, angle, mask=0):
    return ["TICK", "tok", float(ms), [15.*cos(angle), 15.*sin(angle), 0.], mask]


class SpringFixture(CamFixture):
    def setUp(self):
        with patch.object(support, "cam_core", support.spring_core):
            super().setUp()
        for method in ("box", "cylinder", "lever", "ramp"):
            name = "c3d_ci22_" + method
            self.g[name + "_10"] = self.g.pop(name + "_9")
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                     "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[name + "_24"] = self.g.pop(name + "_23")
        self.show.side_effect = self.draw_spring

    def draw_spring(self, token, seq, mask, rows, spring):
        self.assertEqual(len(spring), 9)
        tag, x, bottom, top, z, coil, roller, rotation, top_z = spring
        self.assertEqual(tag, "SPRING")
        self.assertAlmostEqual(x, 0.)
        self.assertAlmostEqual(bottom, rows[1][2]+(4. if self.kind == FLAT else 3.))
        self.assertAlmostEqual(top, 23.)
        self.assertAlmostEqual(z, 5.)
        self.assertAlmostEqual(coil, 2. if self.kind == FLAT else 1.2)
        self.assertAlmostEqual(roller, 3. if self.kind == ROLLER else 0.)
        if self.kind == ROLLER:
            self.assertAlmostEqual(top_z, 10.)
        else:
            self.assertEqual(rotation, 0.)
        return self.draw(token, seq, mask, rows)

    def spring(self, kind, angle=0., *, driver=A, source=None):
        self.kind, self.driver = kind, driver
        self.base = [0., HOME[kind], 0.]
        self.source = source if source is not None else self.assembly(angle, height(kind, angle))
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        poses = self.get(self.source, "poses")
        joints = self.get(self.get(self.source, "model"), "joints")
        self.refs = [self.call("c3d-g6-coordinate-ref", j, k)
                     for j, k in zip(joints, ("ANGLE", "LINEAR"))]
        self.original_angle, qy = self.coordinates(self.source)
        y = self.base[1]+qy
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip((A, B), HANDLES)]
        # Only the saved joint retains the revolution count. Geometry is
        # computed from the INSERT matrix, identical after any whole turn.
        matrix = self.get(self.get(bound[0], "pose"), "rotation")
        x, h = 5.*matrix[0][0], 5.*matrix[1][0]
        flat = kind == FLAT
        self.boxes.clear()
        self.boxes.update(zip(PATHS, ("UNPROVEN", "BOX" if flat else "UNPROVEN", "BOX")))
        self.cylinders.update(zip(PATHS, (cylinder(x, h, 10.),
                                          "UNPROVEN" if flat else cylinder(0., y, 3.), "UNPROVEN")))
        lo, hi = ([-8., y, 0.], [8., y+4., 10.]) if flat else ([-3., y-3., 0.], [3., y+3., 10.])
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            [PATHS[0], [x-10., h-10., 0.], [x+10., h+10., 10.]],
            [PATHS[1], lo, hi], [PATHS[2], [-9., 23., 0.], [9., 25., 10.]]], list(HANDLES))
        local = [15., 0., 0.] if driver == A else PICK[kind]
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
        self.proven()

    def frame(self, index, angle, mask=0):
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
        self.assertAlmostEqual(follower[2], height(self.kind, angle))
        self.assertEqual(follower[3:], [0., 1., 0., 0., 0., 1., 0., 0., 0., 1.])
        x, dy = 5.*cam[4], follower[2]-5.*cam[7]
        if self.kind == FLAT:
            self.assertAlmostEqual(dy, 10., delta=1.e-9)
        else:
            self.assertAlmostEqual(hypot(x, dy), 13., delta=1.e-9)
            self.assertAlmostEqual(self.show.call_args_list[index].args[4][7], spin(angle), places=7)
        self.assertLess(follower[2], CEILING[self.kind])

    def metrics(self, report, angle):
        def field(key):
            return self.get(report, key)

        y = height(self.kind, angle)
        self.assertEqual(field("kind"), self.kind)
        self.assertAlmostEqual(field("angle-deg"), degrees(angle))
        self.assertTrue(0. <= field("phase-deg") < 360.)
        self.assertAlmostEqual(field("phase-deg"), degrees(angle) % 360.)
        self.assertAlmostEqual(field("turns"), angle/tau)
        self.assertAlmostEqual(field("follower-y"), y)
        self.assertAlmostEqual(field("lift"), y-HOME[self.kind])
        self.assertAlmostEqual(field("gap"), 0., delta=1.e-9)
        self.assertAlmostEqual(field("stop-gap"), CEILING[self.kind]-y)
        self.assertAlmostEqual(field("spring-length"), CEILING[self.kind]-y)
        self.assertAlmostEqual(field("stroke"), 10.)
        self.assertAlmostEqual(field("compression"), y-height(self.kind, -pi/2.))
        if self.kind == ROLLER:
            self.assertAlmostEqual(field("spin-deg"), degrees(spin(angle)))
        x, h = 5.*cos(angle), 5.*sin(angle)
        nx, ny = (0., 1.) if self.kind == FLAT else (-x/13., (y-h)/13.)
        for key, expected in (("cam-center", [x, h, 5.]), ("normal", [nx, ny, 0.]),
                              ("contact", [x+10.*nx, h+10.*ny, 5.])):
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
        self.assertEqual(self.detail("type"), "SPRING")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(self.detail("input"), "CAM" if self.driver == A else "FOLLOWER")
        a, qy = self.coordinates(snap)
        self.assertEqual(self.g["*r18-ack*"], [seq, [a, HOME[self.kind]+qy]])
        self.assertAlmostEqual(self.detail("angle"), a)
        if self.kind == ROLLER:
            self.assertAlmostEqual(self.detail("spin"), spin(a))
        self.assertAlmostEqual(qy, rows[1][2]-HOME[self.kind])
        self.metrics(self.g["*r8-detail*"], a)
        self.boundary.assert_not_called()
        self.alert.assert_not_called()
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])

    def last(self, seq, angle, status, *, mask=0, confirmed=True):
        self.frame(seq-1, angle, mask)
        self.accepted(seq, status, confirmed=confirmed)
        self.assertAlmostEqual(self.coordinates(self.g["*c3d-pv-last*"])[0], angle)


class SpringLoopTests(SpringFixture, TestCase):
    def test_arrow_crosses_second_turn_and_enter_keeps_unwrapped_angle(self):
        a = 2.*tau-.006
        self.spring(FLAT, a)
        self.events(turn(30, a, 2), turn(50, a, 2), turn(70, a),
                    ["CONFIRM_WAIT", "tok", 90.], ["CLICK", "tok", 110.])
        step = radians(30.)*.020
        self.frame(0, a+step, mask=2)
        self.last(2, a+2.*step, "PUSH", mask=2)

    def test_clockwise_arrow_past_negative_full_turn_returns_roller(self):
        a = -tau+.005
        self.spring(ROLLER, a)
        self.events(turn(30, a, 1), turn(50, a), ["CLICK", "tok", 70.])
        self.last(1, a-radians(30.)*.020, "RETURN", mask=1)

    def test_drag_crosses_negative_pi_and_stays_on_negative_turn(self):
        self.spring(ROLLER, -pi+.012)
        self.events(turn(50, -pi-.015), ["CLICK", "tok", 70.])
        self.last(1, -pi-.015, "PUSH")

    def test_crest_passage_then_reversal_maintains_roller_contact(self):
        crest = pi/2.
        self.spring(ROLLER, crest-.030)
        self.events(turn(50, crest-.002), turn(90, crest+.025), turn(130, crest+.008),
                    ["CLICK", "tok", 150.])
        self.frame(0, crest-.002)
        self.frame(1, crest+.025)
        self.last(3, crest+.008, "PUSH")

    def test_symmetric_step_across_crest_advances_pin_even_at_same_follower_height(self):
        crest = pi/2.
        self.spring(FLAT, crest-.013)
        self.events(turn(50, crest+.013), ["CLICK", "tok", 70.])
        self.last(1, crest+.013, "TRACK")

    def test_drag_beyond_trough_raises_flat_again_in_same_direction(self):
        trough = 1.5*pi
        self.spring(FLAT, trough-.030)
        self.events(turn(50, trough-.003), turn(90, trough+.018), ["CLICK", "tok", 110.])
        self.frame(0, trough-.003)
        self.last(2, trough+.018, "PUSH")

    def test_inverse_follower_clamps_at_top_without_a_collision_alert(self):
        top = pi/2.-2.*tau
        self.spring(FLAT, top+.07, driver=B)
        self.events(slide(50, FLAT, 15.10), ["CLICK", "tok", 70.])
        self.last(1, top, "LIMIT")

    def test_inverse_roller_clamps_at_bottom_of_current_turn(self):
        bottom = 2.*tau+1.5*pi
        self.spring(ROLLER, bottom-.07, driver=B)
        self.events(slide(50, ROLLER, 7.90), ["CLICK", "tok", 70.])
        self.last(1, bottom, "LIMIT")

    def test_stale_presentation_after_seam_cannot_replace_unwrapped_angle(self):
        self.spring(FLAT, tau-.025)
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["PREVIEW_SHOWN", "tok", 1]]
        with self.assertRaisesRegex(ValueError, "PREVIEW_SHOW|RECEIPT_INVALID"):
            self.events(turn(50, tau-.005), turn(90, tau+.015), ["CLICK", "tok", 110.])
        self.last(1, tau-.005, "PUSH", confirmed=False)

    def test_escape_cancels_after_return_through_zero(self):
        self.spring(ROLLER)
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(turn(50, -.025), ["CONFIRM_WAIT", "tok", 70.], ["CANCEL", "USER_CANCELLED"])
        self.last(1, -.025, "RETURN", confirmed=False)
