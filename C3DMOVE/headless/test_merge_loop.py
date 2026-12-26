"""Run example 12 through the assembled R13 solver and ABI 23 input loop."""
from math import hypot, radians, sqrt
from unittest import TestCase
from unittest.mock import patch

import support
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_branch_loop import BranchFixture, X, Y
from test_collision import record


PARTS = ("A", "B", "C", "D", "E")
PATHS = ("34/33", "3B/3A", "42/41", "49/48", "50/4F")
HANDLES = tuple(path.split("/")[0] for path in PATHS)
WALL = "53"
SIZES = ((10., 30.), (10., 10.), (10., 10.), (10., 30.), (10., 13.))
AXES = (X, X, X, X, Y)


def positions(a, peak=None):
    # B and C each touch D after six units. D lifts E at half its speed.
    travel = a if peak is None else peak
    bc = max(14., 10.+travel)
    return ([a, 0., 0.], [bc, 20., 0.], [bc, 0., 0.],
            [max(30., 20.+travel), 0., 0.], [42., max(26., 19.+travel*.5), 0.])


class MergeFixture(BranchFixture):
    def setUp(self):
        with patch.object(support, "branch_core", support.merge_core):
            super().setUp()
        self.boxes.clear()
        self.boxes.update(dict.fromkeys(PATHS[:4], "BOX"))
        self.boxes[PATHS[4]] = "UNPROVEN"

    def sliders(self, a=0., *, long_step=True):
        # Choose the longer guide only for single-sample mouse strokes.
        guide = [0., -1990., 0.] if long_step else [0., 0., 0.]
        identity = self.call("c3d-g6-mat3-identity")
        bases, current = positions(0.), positions(a)
        rest = [cons(p, self.call("c3d-g6-pose", xyz, identity)) for p, xyz in zip(PARTS, bases)]
        joints = []
        for part, origin, axis in zip(PARTS, bases, AXES):
            anchor = self.call("c3d-v+", origin, guide)
            reg = self.call("c3d-g6-joint-create", "J" + part, 1, "SLIDER", "WORLD", part,
                            rest, anchor, axis, guide, axis)
            joints.append(self.get(reg, "joint"))
        self.refs = [self.call("c3d-g6-coordinate-ref", joint, "LINEAR") for joint in joints]
        asm = self.call("c3d-g6-assembly-create", 1, rest, None, joints, None)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        for ref, base, xyz, axis in zip(self.refs, bases, current, AXES):
            i = axis.index(1.)
            q = self.call("c3d-g6-coordinate-write", ref, xyz[i] - base[i], q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="merge", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        leaves = [[path, xyz, [xyz[0]+w, xyz[1]+h, 10.]]
                  for path, xyz, (w, h) in zip(PATHS, current, SIZES)]
        wall = [WALL, [42., 42., 0.], [56., 46., 10.]]
        scene = self.call("c3d-ci22-decode", ["OK", 0, *leaves, wall], list(HANDLES))
        n = 1./sqrt(5.)
        self.faces = {PATHS[4]: ["RAMP", [-n, -2.*n, 0.], [42., current[4][1]+5., 0.]]}
        self.ramp.side_effect = self.faces.__getitem__
        self.driver = "A"
        pick = tick(0, 0, a)[3]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part="A", local=[0., 10., 0.], origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*c3d-ci-setting*": ["modelspace", "On", 0.],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r12-start")
        bodies, walls = self.g["*r12-branch*"]
        self.assertEqual([self.get(body, "part") for body in bodies], list(PARTS))
        self.assertEqual([self.get(wall, "id") for wall in walls], [WALL])
        if self.boxes[PATHS[4]] == "BOX":
            self.ramp.assert_not_called()
        else:
            self.ramp.assert_called_once_with(PATHS[4])

    def frame(self, index, a, *, peak=None, mask=0):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for row, xyz in zip(rows, positions(a, peak)):
            for actual, expected in zip(row[1:4], xyz):
                self.assertAlmostEqual(actual, expected, places=6)
        for sibling in (rows[1], rows[2]):
            self.assertLessEqual(rows[0][1]+10., sibling[1]+1.e-8)
            self.assertLessEqual(sibling[1]+10., rows[3][1]+1.e-8)
        self.assertLessEqual(rows[3][1]+10.+2.*30., 42.+2.*(rows[4][2]+5.)+1.e-8)
        self.assertLess(rows[4][2]+13., 42.)

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[seq-1][3])
        self.assertEqual(self.detail("type"), "MERGE")
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), "A")
        self.assertEqual(len(self.detail("positions")), 5)
        for part, ref, base, axis in zip(PARTS, self.refs, positions(0.), AXES):
            xyz = self.get(self.call("c3d-g6-data-pose", part, poses), "position")
            self.assertEqual(self.call("c3d-get", part, self.detail("positions")), xyz)
            i = axis.index(1.)
            self.assertAlmostEqual(xyz[i] - base[i], self.call("c3d-g6-coordinate-value", ref, q))
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class MergeLoopTests(MergeFixture, TestCase):
    def test_parallel_box_only_path_also_merges(self):
        # Treat E as an X-axis box in this variant and stop before it joins.
        self.boxes[PATHS[4]] = "BOX"
        with patch(__name__ + ".AXES", (X, X, X, X, X)):
            self.sliders()
            self.events(tick(30, 0, 11.), ["CLICK", "tok", 50.])
            self.accepted(1, "PUSH")
            self.assertEqual(self.detail("sources"), [None, [0], [0], [1, 2], None])
            self.assertEqual(self.detail("distances"), [11., 7., 7., 1., 0.])
            self.assertEqual(self.detail("max-moving"), 4)
            self.assertEqual(self.detail("merge-frames"), 1)

    def test_single_stroke_drives_common_follower_once_and_enter_confirms(self):
        self.sliders()
        self.events(tick(30, 0, 18.), ["CONFIRM_WAIT", "tok", 50.], ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 18.)
        self.accepted(1, "PUSH")
        self.assertEqual(self.detail("sources"), [None, [0], [0], [1, 2], [3]])
        self.assertEqual(self.detail("parents"), [None, 0, 0, 1, 3])
        self.assertEqual(self.detail("entries"), [0., 4., 4., 10., 14.])
        self.assertEqual(self.detail("distances"), [18., 14., 14., 8., 2.])
        self.assertEqual(self.detail("ratios"), [1., 1., 1., 1., .5])
        self.assertEqual(self.detail("directions"), list(AXES))
        self.assertEqual(self.detail("fanout"), 2)
        self.assertEqual(self.detail("fanin"), 2)
        self.assertEqual(self.detail("merge-frames"), 1)
        self.assertEqual(self.detail("max-moving"), 5)
        self.boundary.assert_not_called()
        self.alert.assert_not_called()

    def test_both_contacts_reach_d_before_d_travels(self):
        self.sliders()
        self.events(tick(30, 0, 10.), ["CLICK", "tok", 50.])
        self.frame(0, 10.)
        self.accepted(1, "PUSH")
        self.assertEqual(self.detail("sources"), [None, [0], [0], [1, 2], None])
        self.assertEqual(self.detail("distances"), [10., 6., 6., 0., 0.])
        self.assertEqual(self.detail("fanin"), 2)
        self.assertEqual(self.detail("merge-frames"), 0)
        self.assertEqual(self.detail("branch-frames"), 1)

    def test_held_arrow_keeps_two_sources_as_e_begins_to_lift(self):
        start = 13.9375
        self.sliders(start, long_step=False)
        self.events(tick(30, 2, start), tick(50, 2, start), tick(70, 2, start),
                    tick(90, 0, start), ["CLICK", "tok", 110.])
        step = hypot(start, 10.) * radians(30) * .020
        for i in range(3):
            self.frame(i, start+(i+1)*step, mask=2)
        self.accepted(3, "PUSH")
        self.assertEqual(self.detail("sources")[3], [1, 2])
        self.assertEqual(self.detail("merge-frames"), 3)
        self.assertEqual(self.g["*sm-holds*"], 0)

    def test_upper_wall_latches_then_retreat_keeps_all_four_followers(self):
        self.sliders()
        self.events(tick(30, 0, 24.), tick(50, 0, 30.), tick(70, 0, 29.9), ["CLICK", "tok", 90.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[4], WALL))
        a = self.draws[0][3][0][1]
        self.assertTrue(19.999 <= a < 20., a)
        self.frame(0, a)
        self.frame(1, a-.1, peak=a)
        self.accepted(2, "FREE")
        self.assertEqual(self.detail("max-fanin"), 2)
        self.assertEqual(self.detail("merge-frames"), 1)

    def test_interrupted_wall_retry_then_escape_does_not_commit_or_double_count(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 24.), tick(50, 0, 24.), ["CONFIRM_WAIT", "tok", 70.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 90.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP", confirmed=False)
        self.assertEqual(self.detail("merge-frames"), 1)
