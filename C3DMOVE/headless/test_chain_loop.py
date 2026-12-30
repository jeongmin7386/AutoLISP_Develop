"""Drive the assembled R9 planner, contact chain and ABI 19 event loop."""
from math import hypot, radians
from unittest import TestCase
from unittest.mock import patch

import support
import test_push_loop
from lisp import TRUE, cons
from test_arrow_loop import tick
from test_collision import record


PARTS = ("A", "B", "C")
ORIGINS = (0., 20., 40.)
HANDLES = ("36", "38", "40")
PATHS = ("36/35", "38/37", "40/39")


class ChainFixture:
    # Reuse the host doubles, including one presentation permit per TICK.
    get = test_push_loop.PushLoopTests.get
    draw = test_push_loop.PushLoopTests.draw
    mark = test_push_loop.PushLoopTests.mark
    events = test_push_loop.PushLoopTests.events

    def setUp(self):
        with patch.object(test_push_loop, "push_core", support.chain_core):
            test_push_loop.PushLoopTests.setUp(self)
        for name in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                     "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[name + "_19"] = self.g.pop(name + "_18")
        self.box.side_effect = dict.fromkeys(PATHS, "BOX").__getitem__
        self.g.pop("c3d-r8-enabled-p")
        self.g.update({"tblobjname": lambda *_: "modelspace", "*r9-chain*": None})
        self.assertEqual(self.call("c3d-r8-enable", TRUE), TRUE)

    def sliders(self, start=ORIGINS, driver="A", *, long_step=True, limit=None):
        # A distant parallel guide gives a 2000-unit normalization length.
        # The real 20 ms mouse budget can then span both initial gaps at once.
        guide_y = -1990. if long_step else 0.
        axis = [1., 0., 0.]
        identity = self.call("c3d-g6-mat3-identity")
        rest = [cons(part, self.call("c3d-g6-pose", [x, 0., 0.], identity))
                for part, x in zip(PARTS, ORIGINS)]
        joints = []
        for part, x in zip(PARTS, ORIGINS):
            reg = self.call("c3d-g6-joint-create", "J" + part, 1, "SLIDER", "WORLD", part,
                            rest, [x, guide_y, 0.], axis, [0., guide_y, 0.], axis)
            joints.append(self.get(reg, "joint"))
        self.refs = [self.call("c3d-g6-coordinate-ref", joint, "LINEAR") for joint in joints]
        relations = None
        if limit is not None:
            reg = self.call("c3d-g6-relation-create", "L", 1, "LIMIT", self.refs[2],
                            None, None, None, None, limit, joints)
            relations = [self.get(reg, "relation")]
        asm = self.call("c3d-g6-assembly-create", 1, rest, None, joints, relations)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        for ref, x, origin in zip(self.refs, start, ORIGINS):
            q = self.call("c3d-g6-coordinate-write", ref, x - origin, q)
        order = self.get(self.call("c3d-g6af-span", model), "order")
        poses = self.get(self.call("c3d-g6-forest-poses", model, rest, q, order), "poses")
        self.source = record(binding="chain", serial=3, open=None, model=model, poses=poses, coordinates=q)
        self.assertEqual(self.call("c3d-g6-motion-check", self.source), TRUE)
        bound = [record(id=p, handle=h, pose=self.call("c3d-g6-data-pose", p, poses))
                 for p, h in zip(PARTS, HANDLES)]
        blocks = [[path, [x, 0., 0.], [x+10., 10., 10.]] for path, x in zip(PATHS, start)]
        wall = ["42", [60., 0., 0.], [70., 10., 10.]]
        scene = self.call("c3d-ci22-decode", ["OK", 0, *blocks, wall], list(HANDLES))
        self.driver = driver
        pick = [start[PARTS.index(driver)], 10., 0.]
        self.start[3] = self.rebase[3] = pick
        self.g.update({
            "*sm-g6-state*": record(last=self.source), "*c3d-pv-last*": self.source,
            "*c3d-ik-request*": record(part=driver, local=[0., 10., 0.], origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.call("c3d-r9-start")
        bodies, walls = self.g["*r9-chain*"]
        self.assertEqual([self.get(body, "part") for body in bodies],
                         [driver] + [p for p in PARTS if p != driver])
        self.assertEqual([self.get(body, "id") for body in walls], ["42"])
        self.assertIsNone(self.g["*r8-pair*"])
        self.assertCountEqual([call.args[0] for call in self.box.call_args_list], PATHS)

    def detail(self, key):
        return self.get(self.g["*r8-detail*"], key)

    def distances(self, *expected):
        values = self.detail("distances")
        self.assertEqual(len(values), 3)
        self.assertAlmostEqual(self.detail("drive"), values[0])
        for actual, want in zip(values, expected):
            self.assertAlmostEqual(actual, want, places=6)

    def frame(self, index, mask, expected):
        tok, seq, actual_mask, rows = self.draws[index]
        self.assertEqual((tok, seq, actual_mask), ("tok", index+1, mask))
        self.assertEqual([row[0] for row in rows], list(HANDLES))
        for row, x in zip(rows, expected):
            self.assertAlmostEqual(row[1], x, places=6)
            self.assertEqual(row[2:4], [0., 0.])
        a, b, c = [row[1] for row in rows]
        self.assertLessEqual(a + 10., b + 1.e-9)
        self.assertLessEqual(b + 10., c + 1.e-9)
        self.assertLess(c + 10., 60.)

    def accepted(self, seq, status, *, confirmed=True):
        self.assertEqual(self.g["*c3d-pv-sequence*"], seq)
        self.assertEqual(self.g["*sm-frames*"], seq)
        snap = self.g["*c3d-pv-last*"]
        poses, q = self.get(snap, "poses"), self.get(snap, "coordinates")
        self.assertEqual(self.call("c3d-g6-motion-check", snap), TRUE)
        self.assertEqual(self.g["*ci-accepted*"], [seq, poses])
        self.assertEqual(self.call("c3d-pv-rows", poses), self.draws[seq-1][3])
        self.assertEqual(self.detail("status"), status)
        self.assertEqual(self.detail("driver"), self.driver)
        self.assertEqual(len(self.detail("positions")), 3)
        for part, ref, base in zip(PARTS, self.refs, ORIGINS):
            xyz = self.get(self.call("c3d-g6-data-pose", part, poses), "position")
            self.assertEqual(self.call("c3d-get", part, self.detail("positions")), xyz)
            self.assertAlmostEqual(xyz[0], base + self.call("c3d-g6-coordinate-value", ref, q))
        if confirmed:
            self.confirm.assert_called_once_with("tok", seq)
            self.assertEqual(self.g["*c3d-pv-confirmed*"], ["PREVIEW_CONFIRMED", "tok", seq])
        else:
            self.confirm.assert_not_called()
            self.assertIsNone(self.g["*c3d-pv-confirmed*"])


class ChainLoopTests(ChainFixture, TestCase):
    def test_one_mouse_tick_crosses_both_gaps_then_enter_confirms_whole_chain(self):
        self.sliders()
        self.events(tick(30, 0, 26.), ["CONFIRM_WAIT", "tok", 50.], ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 0, (26., 36., 46.))
        self.accepted(1, "PUSH")
        self.distances(26., 16., 6.)
        self.assertEqual(self.detail("entries"), [0., 10., 20.])
        self.assertEqual(self.detail("push-frames"), 1)
        self.assertEqual(self.detail("chain-frames"), 1)
        self.assertEqual(self.detail("max-moving"), 3)
        self.alert.assert_not_called()
        self.boundary.assert_not_called()

    def test_small_arrow_steps_keep_contact_order_and_signed_coordinates(self):
        self.sliders((19.95, 29.96, 40.), long_step=False)
        n = 12
        self.events(*(tick(30 + 20*i, 2, 19.95) for i in range(n)),
                    tick(30 + 20*n, 0, 19.95), ["CLICK", "tok", 50. + 20*n])
        step = hypot(19.95, 10.) * radians(30) * .020
        self.assertEqual(self.show.call_count, n)
        for i in range(n):
            a = 19.95 + (i+1)*step
            self.frame(i, 2, (a, a + 10., a + 20.))
        self.accepted(n, "PUSH")
        self.distances(step, step, step)
        self.assertEqual(self.detail("chain-frames"), n)
        self.assertEqual(self.detail("push-frames"), n)
        self.assertEqual(self.g["*sm-holds*"], 0)

    def test_middle_part_drives_only_the_part_in_front(self):
        self.sliders(driver="B")
        self.events(tick(30, 0, 33.), ["CLICK", "tok", 50.])
        self.frame(0, 0, (0., 33., 43.))
        self.accepted(1, "PUSH")
        self.distances(13., 0., 3.)
        self.assertEqual(self.detail("chain-frames"), 0)
        self.assertEqual(self.detail("max-moving"), 2)

    def test_rightmost_part_drives_chain_left_in_reverse_model_order(self):
        self.sliders(driver="C")
        self.events(tick(30, 0, 14.), ["CLICK", "tok", 50.])
        self.frame(0, 0, (-6., 4., 14.))
        self.accepted(1, "PUSH")
        self.distances(26., 6., 16.)
        self.assertEqual(self.detail("entries"), [0., 20., 10.])

    def test_limit_on_last_follower_stops_all_three(self):
        self.sliders(limit=3.)
        self.events(tick(30, 0, 26.), tick(50, 0, 35.), ["CLICK", "tok", 70.])
        self.show.assert_called_once()
        self.frame(0, 0, (23., 33., 43.))
        self.accepted(1, "LIMIT")
        self.distances(23., 13., 3.)
        self.alert.assert_not_called()

    def test_wall_clips_and_marks_last_follower_then_reversal_only_moves_driver(self):
        self.sliders()
        self.events(tick(30, 0, 38.), tick(50, 0, 50.), tick(70, 0, 65.),
                    tick(90, 0, 64.9), ["CLICK", "tok", 110.])
        self.boundary.assert_called_once()
        self.show.assert_called_once()
        self.alert.assert_not_called()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", PATHS[2], "42"))
        a = self.draws[0][3][0][1]
        self.assertTrue(29.999 <= a < 30., a)
        self.frame(0, 0, (a, a+10., a+20.))
        self.frame(1, 0, (a-.1, a+10., a+20.))
        self.accepted(2, "FREE")
        self.distances(.1, 0., 0.)
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_stopped_presentation_retries_same_three_rows_and_marker_once(self):
        self.sliders()
        self.replies = [["STOP", "INPUT_CHANGED"]]
        self.events(tick(30, 0, 38.), tick(50, 0, 38.), ["CLICK", "tok", 70.])
        first, retry = self.boundary.call_args_list
        self.assertEqual(first, retry)
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("push-frames"), 1)
        self.assertEqual(self.detail("chain-frames"), 1)
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "SHOWN")

    def test_stale_wall_receipt_keeps_previous_three_rows_unconfirmed(self):
        self.sliders()
        self.replies = [["PREVIEW_SHOWN", "tok", 1], ["BOUNDARY_SHOWN", "tok", 1, "SHOWN"]]
        with self.assertRaisesRegex(ValueError, "BOUNDARY_RECEIPT_INVALID"):
            self.events(tick(30, 0, 26.), tick(50, 0, 38.), ["CLICK", "tok", 70.])
        self.frame(0, 0, (26., 36., 46.))
        self.accepted(1, "PUSH", confirmed=False)
        self.assertEqual(self.detail("chain-frames"), 1)

    def test_cancel_during_chain_display_is_never_confirmed(self):
        self.sliders()
        self.replies = [["CANCEL", "FOCUS_LOST"]]
        with self.assertRaisesRegex(ValueError, "FOCUS_LOST"):
            self.events(tick(30, 0, 26.), ["CLICK", "tok", 50.])
        self.show.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-last*"], self.source)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.confirm.assert_not_called()

    def test_escape_after_complete_chain_preview_does_not_apply_it(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 26.), ["CONFIRM_WAIT", "tok", 50.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 70.])
        self.accepted(1, "PUSH", confirmed=False)
