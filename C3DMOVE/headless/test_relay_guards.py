"""R11 path proof, step guard, and dispatch to compatible contact models."""
from unittest import TestCase
from unittest.mock import patch

import support
import test_wedge_compat
from lisp import TRUE, Sym
from test_arrow_loop import tick
from test_relay_loop import RelayFixture, X, Y
from test_wedge_loop import WedgeFixture


class RelayProof(RelayFixture, TestCase):
    def test_exception_is_for_one_specific_moving_pair_and_phase(self):
        self.sliders()
        bodies, walls = self.g["*r11-relay*"]
        a, b, c, wall = [self.call("c3d-put", Sym("moving"), TRUE, row)
                         for row in bodies + walls]

        def check(first, second, margin=0., phase="PREVIEW"):
            return self.call("c3d-r11-verify-pair", first, second, margin, phase)

        self.assertIsNone(check(a, b))
        self.g["*r11-verified*"] = ["PREVIEW", 0., [[self.call("c3d-r9-key", s) for s in (a, b)]]]
        self.assertTrue(check(a, b))
        self.assertTrue(check(b, a))
        for other in (c, wall):
            self.assertIsNone(check(a, other))
            self.assertIsNone(check(other, b))
        for key, value in (("path", ["F7/FA"]), ("owner", "FA"), ("part", "C"), ("moving", None)):
            self.assertIsNone(check(self.call("c3d-put", Sym(key), value, a), b), key)
        self.assertIsNone(check(a, b, margin=1.))
        self.assertIsNone(check(a, b, phase="COMMIT"))

    def test_clear_endpoints_do_not_prove_the_path_between_contacts(self):
        self.sliders()
        bodies, _ = self.g["*r11-relay*"]
        start = self.get(self.source, "poses")
        end = self.get(self.call("c3d-r11-advance", bodies, [X, Y, X], [20., 5., 2.]), "poses")

        def proof(entries):
            return self.call("c3d-r11-proof", bodies, start, end, entries, 20., 0.)

        passed, pairs = proof([0., 10., 16.])
        self.assertTrue(passed)
        self.assertCountEqual([sorted(row[0] for row in pair) for pair in pairs],
                              [["A", "B"], ["B", "C"]])
        # Delay each follower in turn. The same endpoints still fit, but an
        # earlier body penetrates this follower at the intermediate instant.
        self.assertIsNone(proof([0., 12., 16.]))
        self.assertIsNone(proof([0., 10., 18.]))

    def test_pose_guard_rejects_unordered_unbounded_and_off_axis_motion(self):
        self.sliders()
        bodies, walls = self.g["*r11-relay*"]
        poses = self.get(self.source, "poses")
        slides = [self.call("c3d-r11-slide", s, poses) for s in bodies]
        limits = [[None, None] for s in bodies]
        axes = [X, Y, X]
        step = self.call("c3d-r11-solve", slides, walls, axes, X, 20., 0., limits, None)

        def valid(s):
            return self.call("c3d-r11-valid-step", s, axes, X, 20., limits)

        self.assertTrue(valid(step))
        for key, value in (("order", [0, 1, 1]), ("order", [0, 2, 1]), ("order", [0, 1]),
                           ("distances", [20., 6., 2.]), ("drive", 25.),
                           ("directions", [X, X, X]), ("ratios", [1., .5, -.5]),
                           ("entries", [0., -1., 16.])):
            self.assertIsNone(valid(self.call("c3d-put", Sym(key), value, step)), (key, value))
        limits[2][0] = 1.
        self.assertIsNone(valid(step))
        limits[2][0] = None
        self.g["*ci-margin*"] = 1.
        self.assertIsNone(valid(step))

    def test_fractional_contacts_keep_every_frame_separated(self):
        self.sliders()
        xs = (9.9876, 10.0123, 11.329, 15.8889, 16.15, 16.41, 16.5553, 18.1984, 19.43, 20.99, 21.23)
        self.events(*(tick(30 + 20*i, 0, x) for i, x in enumerate(xs)), ["CLICK", "tok", 270.])
        self.assertEqual(len(self.draws), len(xs))
        for i, x in enumerate(xs):
            self.frame(i, x, 12.+max(0., x-10.)*.5, 24.+max(0., x-16.)*.5)
        self.accepted(len(xs), "PUSH")


class R11Host:
    def setUp(self):
        with patch.object(support, "wedge_core", support.relay_core):
            super().setUp()
        for key in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                    "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[key + "_22"] = self.g.pop(key + "_20")

    def dispatch(self):
        self.box.reset_mock()
        self.call("c3d-r11-start")
        self.assertIsNone(self.g["*r11-relay*"])
        self.assertIsNone(self.g["*r10-wedge*"])
        self.ramp.assert_not_called()


class ParallelPair(R11Host, test_wedge_compat.ParallelPair):
    pass


class ParallelChain(R11Host, test_wedge_compat.ParallelChain):
    pass


class WedgePair(R11Host, WedgeFixture, TestCase):
    def test_two_axes_still_drive_the_single_ramp_pair(self):
        self.sliders()
        self.call("c3d-r11-start")
        self.assertIsNone(self.g["*r11-relay*"])
        self.assertTrue(self.g["*r10-wedge*"])
        self.events(tick(30, 0, 16.), ["CLICK", "tok", 50.])
        self.frame(0, 16., 13.)
        self.accepted(1, "PUSH")
