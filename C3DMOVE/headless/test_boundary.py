"""R7 end-to-end slider planning, bisection, ABI receipt and fresh commit gates."""
from unittest import TestCase
from unittest.mock import Mock

import test_slider_intent
from lisp import TRUE, Sym, cons
from test_collision import record


class BoundaryTests(TestCase):
    get = test_slider_intent.SliderIntentTests.get
    position = test_slider_intent.SliderIntentTests.position
    tick = test_slider_intent.SliderIntentTests.tick
    mouse = test_slider_intent.SliderIntentTests.mouse
    confirm_and_check = test_slider_intent.SliderIntentTests.confirm_and_check

    def setUp(self):
        test_slider_intent.SliderIntentTests.setUp(self)
        self.start = self.get(self.g["*sm-g6-state*"], "last")
        self.boundary = Mock(side_effect=lambda tok, seq, *_: ["BOUNDARY_SHOWN", tok, seq, "SHOWN"])
        self.g.update({
            "*ci-mode*": "On", "*ci-margin*": 2., "*ci-accepted*": None,
            "*c3d-pv-last*": self.start, "*c3d-pv-sequence*": 0, "*c3d-jm-waits*": 0,
            # A large normalization length allows the real solver to produce a long step.
            "*c3d-cs-scale*": 4000., "c3d_pv_boundary_17": self.boundary,
        })

    def bracket(self):
        return self.get(self.g["*ci-hold*"], "bisection")

    def test_far_endpoint_passes_but_clipped_approach_is_only_commit(self):
        x = self.mouse(34., "PREVIEW_SHOWN")
        self.assertTrue(7.999 <= x < 8.)
        self.assertEqual(self.get(self.bracket(), "status"), "CLIPPED")
        self.assertEqual(self.get(self.bracket(), "iterations"), 16)
        self.assertLessEqual(self.get(self.bracket(), "width"), .001)
        self.assertEqual(self.g["*c3d-pv-sequence*"], 1)
        self.assertEqual(self.g["*ci-accepted*"], [1, self.get(self.g["*c3d-pv-last*"], "poses")])
        self.boundary.assert_called_once()
        self.assertAlmostEqual(self.boundary.call_args.args[3][0][1], x)
        self.show.assert_not_called()
        self.alert.assert_not_called()
        self.preview.assert_not_called()
        self.proof.assert_not_called()
        self.write.assert_not_called()
        self.confirm_and_check(x)

    def test_world_as_second_joint_end_reverses_coordinate(self):
        zero, axis, poses = [0.]*3, [1., 0., 0.], self.get(self.start, "poses")
        reg = self.call("c3d-g6-joint-create", "J", 1, "SLIDER", "A", "WORLD",
                        poses, zero, axis, zero, axis)
        asm = self.call("c3d-g6-assembly-create", 1, poses, None, [self.get(reg, "joint")], None)
        self.start = record(binding="demo", model=self.get(asm, "model"), serial=1, open=None,
                            poses=poses, coordinates=self.get(asm, "coordinates"))
        self.g.update({"*c3d-pv-last*": self.start, "*sm-g6-state*": record(last=self.start)})
        x = self.mouse(32., "PREVIEW_SHOWN")
        self.assertTrue(7.999 <= x < 8.)
        coord = self.get(self.g["*c3d-pv-last*"], "coordinates")
        self.assertAlmostEqual(self.get(coord[0][1:], "linear"), -x)
        self.confirm_and_check(x)

    def test_first_obstacle_even_if_far_wall_at_endpoint_is_proven_interference(self):
        scene = self.call("c3d-ci22-decode", ["OK", 0,
            ["36/50/35", [0., 0., 0.], [10., 10., 10.]],
            ["36/51/35", [0., 50., 0.], [10., 60., 10.]],
            ["39", [40., 0., 0.], [50., 10., 10.]],
            ["38/3A", [20., 50., 0.], [20.01, 60., 10.]]], ["36"])
        self.g["*ci-bodies*"] = self.call("c3d-ci-bind", scene,
            self.get(self.g["*c3d-g6b-context*"], "bodies"))
        self.preview.return_value = "YES_VOLUME"
        x = self.mouse(34., "PREVIEW_SHOWN")
        self.assertTrue(7.999 <= x < 8.)
        self.preview.assert_called_once()
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", "36/51/35", "38/3A"))
        self.assertEqual(self.get(self.g["*ci-hold*"], "request-status"), "INTERFERENCE")
        self.assertEqual(self.get(self.g["*ci-hold*"], "request-pair"), [["36/50/35"], ["39"]])
        self.assertEqual(self.get(self.bracket(), "pair"), [["36/51/35"], ["38/3A"]])

    def test_at_limit_no_new_receipt_or_write(self):
        x = self.mouse(7.9999, "PREVIEW_SHOWN")
        self.mouse(8.0001, "HOLD")
        self.assertEqual(self.get(self.bracket(), "status"), "AT_LIMIT")
        self.assertEqual(self.g["*c3d-pv-sequence*"], 1)
        self.alert.assert_called_once()
        self.boundary.assert_not_called()
        self.confirm_and_check(x)

    def test_ambiguous_model_failure_does_not_generate_new_motion(self):
        self.preview.return_value = "BOUND_MODEL"
        self.mouse(12., "HOLD")
        self.boundary.assert_not_called()
        self.assertIsNone(self.bracket())
        self.assertEqual(self.g["*c3d-pv-sequence*"], 0)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.write.assert_not_called()

    def test_touch_without_margin_only_one_probe(self):
        self.g["*ci-margin*"] = 0.
        x = self.mouse(10., "PREVIEW_SHOWN")
        self.assertTrue(9.999 <= x < 10.)
        self.preview.assert_called_once()
        self.confirm_and_check(x)

    def test_iteration_exhaustion_never_displays_a_partial_solution(self):
        self.g["*c3d-cs-scale*"] = 1.e8
        self.mouse(100000., "HOLD")
        self.assertEqual(self.get(self.bracket(), "status"), "LIMIT")
        self.assertLessEqual(self.get(self.bracket(), "iterations"), 24)
        self.boundary.assert_not_called()
        self.assertIsNone(self.g["*ci-accepted*"])

    def test_live_clock_overrun_fails_closed(self):
        stamp = iter([0, 151])
        self.g["getvar"] = lambda key: next(stamp, 152)
        result = self.call("c3d-r7-bisect", self.g["*ci-bodies*"], "A", self.get(self.start, "poses"),
                           self.get(self.last, "poses"), 2., TRUE)
        self.assertEqual(self.get(result, "status"), "LIMIT")
        self.assertEqual(self.get(result, "iterations"), 0)
        self.boundary.assert_not_called()

    def test_slow_short_step_never_jumps_to_raw_mouse_goal(self):
        self.g["*c3d-cs-scale*"] = 1.
        x = self.mouse(34., "PREVIEW_SHOWN")
        self.assertAlmostEqual(x, .012)
        self.boundary.assert_not_called()
        self.assertIsNone(self.g["*ci-hold*"])
        self.confirm_and_check(x)

    def test_unchecked_mode_does_not_apply_an_invisible_stop(self):
        self.g["*ci-mode*"] = "Off"
        x = self.mouse(34., "PREVIEW_SHOWN")
        self.assertAlmostEqual(x, 34.)
        self.boundary.assert_not_called()
        self.assertIsNone(self.g["*ci-hold*"])
        self.assertIsNone(self.g["*ci-check*"])

    def test_key_change_mid_search_does_not_publish_or_replace_pending_click(self):
        gate = Mock(side_effect=[["VALID", "tok"], ["VALID", "tok"], ["STOP", "INPUT_CHANGED"]])
        self.g["c3d_jog_check_17"] = gate
        self.mouse(32., "HOLD")
        self.assertEqual(gate.call_count, 3)
        self.boundary.assert_not_called()
        self.alert.assert_not_called()
        self.assertIs(self.g["*c3d-pv-last*"], self.start)
        self.assertIsNone(self.g["*ci-accepted*"])
        self.write.assert_not_called()

    def test_optional_marker_failure_preserves_exact_clipped_receipt(self):
        self.boundary.side_effect = lambda t,s,*_: ["BOUNDARY_SHOWN", t, s, "UNAVAILABLE"]
        x = self.mouse(34., "PREVIEW_SHOWN")
        self.assertEqual(self.get(self.g["*ci-hold*"], "alert"), "UNAVAILABLE")
        self.assertTrue(7.999 <= x < 8.)
        self.confirm_and_check(x)

    def test_changed_obstacle_on_commit_blocks_previously_shown_clip(self):
        self.mouse(32., "PREVIEW_SHOWN")
        self.call("c3d-pv-confirm")
        self.g["*c3d-jm-token*"] = None
        self.g["c3d-ci-capture"] = lambda _: record(bodies=None)
        with self.assertRaisesRegex(ValueError, "COLLISION_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.write.assert_not_called()

    def test_diagonal_prefix_can_be_conservative_and_never_grants_rotation(self):
        initial = self.get(self.start, "poses")
        def search(rotation):
            last = [cons("A", self.call("c3d-g6-pose", [34., 100., 0.], rotation))]
            return self.call("c3d-r7-bisect", self.g["*ci-bodies*"], "A", initial, last, 2., None)
        result = search(self.call("c3d-g6-mat3-identity"))
        from math import hypot
        self.assertEqual(self.get(result, "status"), "CLIPPED")
        self.assertTrue(8. - .001 <= 34. * self.get(result, "safe") / hypot(34., 100.) < 8.)
        turn = [[0.,-1.,0.], [1.,0.,0.], [0.,0.,1.]]
        self.assertEqual(self.get(search(turn), "status"), "UNSUPPORTED")

    def test_unsupported_topology_does_not_enter_linear_search(self):
        model = self.get(self.start, "model")
        plan = record(planner="FAST_SLIDER")
        target = self.call("c3d-put", Sym("poses"), [cons("A", self.call(
            "c3d-g6-pose", [34.,0.,0.], self.call("c3d-g6-mat3-identity")))], self.start)
        for key in ("fixed", "relations"):
            source = self.call("c3d-put", Sym("model"),
                               self.call("c3d-put", Sym(key), ["blocked"], model), self.start)
            self.assertIsNone(self.call("c3d-r7-slider", source, target, "A", plan))
        self.assertIsNone(self.call("c3d-r7-slider", self.start, target, "A", record(planner="FAST_PIN")))
