"""Check native geometry against world-space bounds for the complete R16 stroke."""
import unittest
from unittest.mock import patch

import support
from lisp import BUILTINS, Sym
from test_branch_hotfix import strict_nth
from test_lever_geometry import CUSTOM, PROFILE, caps, corners
from test_lever_prep import HANDLES, PATHS


class LeverLayoutTests(unittest.TestCase):
    def setUp(self):
        self.vm = support.lever_core()
        self.call = self.vm.call
        self.make_scene(PROFILE)
        for p in (patch.dict(BUILTINS, {"nth": strict_nth}),
                  patch.dict(self.vm.globals, {
                      "vl-string-search": lambda part, s: s.index(part) if part in s else None,
                      "substr": lambda s, i, n: s[i-1:i-1+n],
                      "c3d_ci22_box_8": lambda path: "BOX" if path == PATHS[3] else None,
                      "c3d_ci22_lever_8": lambda path, a, o: self.profiles.get(path),
                  })):
            p.start()
            self.addCleanup(p.stop)

    def make_scene(self, profile, origin=(0., 0., 0.), at_wall=False):
        self.v = caps(tuple(profile)) if at_wall else [0., 0., 0.]
        self.raw, self.origins, self.profiles = [], [], {}
        x, y, z = origin
        for i in range(3):
            if i:
                x += profile[4+2*i]
                y += profile[5+2*i]
            l, t = profile[2*i:2*i+2]
            self.origins.append([x, y, z])
            self.profiles[PATHS[i]] = ["PROFILE", [-t, -t, 0.], [l, t, 10.]]
            xs, ys = zip(*corners(profile, i, self.v[i]))
            self.raw.append([PATHS[i], [x+min(xs), y+min(ys), z], [x+max(xs), y+max(ys), z+10.]])
        self.raw.append([PATHS[3], [x+l-5., y+profile[10], z], [x+l+3., y+profile[10]+4., z+10.]])

    def layout(self):
        scan = self.call("c3d-ci22-decode", ["OK", 0, *reversed(self.raw)], HANDLES)
        bodies = [self.call("c3d-r14-leaf", handle, scan) for handle in HANDLES + [PATHS[3]]]
        return self.call("c3d-r16-dimensions", bodies, scan, self.origins, self.v)

    def test_unequal_arms_and_moved_pivots_recheck_at_stop(self):
        for at_stop in (False, True):
            self.make_scene(CUSTOM, origin=(-45., 8., 3.), at_wall=at_stop)
            layout = self.layout()
            self.assertIsNotNone(layout)
            self.assertEqual(self.call("c3d-get", Sym("profile"), layout), CUSTOM)
            for actual, wanted in zip(self.call("c3d-get", Sym("upper"), layout), caps(tuple(CUSTOM))):
                self.assertAlmostEqual(actual, wanted, places=11)

    def test_stop_must_cover_tip_for_entire_stroke_and_overlap_in_z(self):
        self.assertIsNotNone(self.layout())
        for side, axis, edge in [(1, 0, 38.), (2, 0, 39.999), (1, 2, 10.)]:
            with self.subTest(side=side, axis=axis):
                self.make_scene(PROFILE)
                self.raw[3][side][axis] = edge
                if axis == 2:
                    self.raw[3][2][2] = 20.
                self.assertIsNone(self.layout())

    def test_tampered_rotated_profile_or_scan_cannot_validate(self):
        self.make_scene(PROFILE, at_wall=True)
        self.assertIsNotNone(self.layout())
        self.raw[1][2][0] += .01
        self.assertIsNone(self.layout())
        self.make_scene(PROFILE)
        self.raw[1][1][0] += .1
        self.profiles[PATHS[1]][1][0] += .1
        self.assertIsNone(self.layout())
        self.make_scene(PROFILE)
        self.profiles[PATHS[2]] = ["PROFILE"]
        self.assertIsNone(self.layout())

    def test_extra_body_and_axial_miss_are_rejected(self):
        self.raw.append(["4A", [70., 15., 0.], [75., 20., 5.]])
        self.assertIsNone(self.layout())
        self.make_scene(PROFILE)
        self.origins[0][2] = 11.
        self.raw[0][1][2], self.raw[0][2][2] = 11., 21.
        self.assertIsNone(self.layout())

    def test_retracted_driver_cannot_move_remote_follower_without_moving_neighbour(self):
        layout = self.layout()
        group = self.call("c3d-put", Sym("layout"), layout, None)
        group = self.call("c3d-put", Sym("idx"), 0, group)
        with patch.dict(self.vm.globals, {"*r16-group*": group}):
            wall = caps(tuple(PROFILE))
            self.assertIsNone(self.call("c3d-r16-segment", wall, [.10, .12, .13]))
            self.assertIsNone(self.call("c3d-r16-segment", [0., 0., 0.], [.2, 0., .1]))
            self.assertTrue(self.call("c3d-r16-segment", wall, [.1, wall[1], wall[2]]))
