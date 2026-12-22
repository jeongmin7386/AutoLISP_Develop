"""Exercise CMOVE's actual WORLD slider planner, preview and confirmation gates."""
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import orbit_core
from test_collision import record


class SliderIntentTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.call, self.g = vm.call, vm.globals
        self.alert = Mock(side_effect=lambda token, seq, *_: ["ALERT_SHOWN", token, seq])
        self.show = Mock(side_effect=lambda token, seq, *_: ["PREVIEW_SHOWN", token, seq])
        self.preview = Mock(return_value="BOUND_TOUCH")
        self.proof = Mock(return_value="YES_VOLUME")
        self.write = Mock(return_value=record(status="APPLIED"))

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")))

        def safe_apply(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(self.g, {
            "getvar": lambda key: "24.1" if key == "ACADVER" else 0,
            "vl-catch-all-apply": safe_apply, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-princ-to-string": repr, "exit": abort, "substr": lambda s, i, n: s[i-1:i-1+n],
            "vl-string-search": lambda token, s: s.index(token) if token in s else None,
            "c3d_ci22_preview_5": self.preview, "c3d_ci22_proof_5": self.proof,
            "c3d_pv_show_17": self.show, "c3d_pv_alert_17": self.alert,
            "c3d_jog_check_17": lambda token, mask: ["VALID", token],
            "c3d_pv_confirm_17": lambda token, seq: ["PREVIEW_CONFIRMED", token, seq],
            "c3d-pv-environment": lambda: TRUE, "c3d-g6u-verify": lambda: TRUE,
            "c3d-jm-pending-p": lambda: None, "c3d-g6-motion-transact": self.write,
            "*c3d-if-topology*": None, "*c3d-jm-token*": "tok", "*c3d-jm-mask*": 0,
            "*c3d-jm-diagnostic*": None, "*c3d-pv-active*": TRUE, "*c3d-pv-sequence*": 833,
            "*ci-mode*": "Frame", "*ci-margin*": 0., "*ci-model-pair*": None,
            "*ci-hold*": None, "*ci-check*": None,
        }))

        # The handle is 1 mm from the axis origin when the drag starts. The
        # session keeps this scale even though the slider has travelled 9.99 mm.
        zero, axis = [0., 0., 0.], [1., 0., 0.]
        self.local = [1., 0., 0.]
        poses = [cons("A", self.call("c3d-g6-world-pose"))]
        reg = self.call("c3d-g6-joint-create", "J", 1, "SLIDER", "WORLD", "A",
                        poses, zero, axis, zero, axis)
        asm = self.call("c3d-g6-assembly-create", 1, poses, None, [self.get(reg, "joint")], None)
        model, q = self.get(asm, "model"), self.get(asm, "coordinates")
        start = record(binding="demo", model=model, serial=1, open=None, poses=poses, coordinates=q)
        safe = self.call("c3d-g6-pose", [9.99, 0., 0.], self.call("c3d-g6-mat3-identity"))
        safe_q = self.call("c3d-put", Sym("linear"), 9.99, q[0][1:])
        self.last = record(binding="demo", model=model, serial=1, open=None,
                           poses=[cons("A", safe)], coordinates=[cons("J", safe_q)])
        self.assertEqual(self.call("c3d-g6-motion-check", self.last), TRUE)
        bound = [record(id="A", handle="36", pose=self.call("c3d-g6-world-pose"))]
        scene = self.call("c3d-ci22-decode", ["OK", 1,
            ["36/35", [0., 0., 0.], [10., 10., 10.]], ["38", [20., 0., 0.], [30., 10., 10.]]], ["36"])
        self.g.update({
            "*c3d-cs-scale*": self.call("c3d-ik-scale", model, poses, "A", self.local),
            "*c3d-g6b-context*": record(bodies=bound), "*sm-g6-state*": record(last=start),
            "*c3d-pv-last*": self.last, "*ci-accepted*": [833, self.get(self.last, "poses")],
            "*ci-source*": scene, "c3d-ci-capture": lambda _: scene,
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.policy = self.call("c3d-jm-policy", None, 0., [10.99, 0., 0.], 0, None)

    def get(self, row, name):
        return self.call("c3d-get", Sym(name), row)

    def position(self, snapshot):
        pose = self.call("c3d-g6-data-pose", "A", self.get(snapshot, "poses"))
        return self.get(pose, "position")[0]

    def mouse(self, x, expected):
        # CMOVE requests the selected point in WCS, not the block insertion point.
        point = [x + self.local[0], 0., 0.]
        return self.tick(point, 0, expected)

    def tick(self, point, mask, expected):
        ms = self.get(self.policy, "ms") + 12.
        self.policy = self.call("c3d-jm-policy", self.policy, ms, point, mask, TRUE)
        self.assertEqual(self.get(self.policy, "mode"), "JOG" if mask else "MOUSE")
        self.g["*c3d-jm-mask*"] = mask
        self.g["*c3d-cs-step*"] = step = self.get(self.policy, "step")
        request = (record(kind="ARROW", direction=self.get(self.policy, "direction"), step=step, seed=None)
                   if mask else record(kind="MOUSE", target=point))
        frame = self.call("c3d-pv-frame", self.g["*sm-g6-state*"], "A", self.local,
                          request, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(self.get(frame, "result"), "status"), expected)
        plan = self.get(frame, "plan")
        self.assertEqual(self.get(plan, "planner"), "FAST_SLIDER")
        return self.position(plan)

    def assert_held(self, marker):
        kind = "BOUND_HOLD" if marker == "BOUND" else "INTERFERENCE"
        verdict = "INTERFERENCE" if marker == "STEP" else "BOUND_HOLD"
        self.assertEqual(len(self.alert.call_args.args), 12)
        self.assertEqual(self.alert.call_args.args[:6], ("tok", 833, 0, kind, "36/35", "38"))
        self.assertEqual(self.get(self.g["*ci-hold*"], "status"), verdict)
        self.assertEqual(self.get(self.g["*ci-hold*"], "marker"), marker)
        self.assertEqual(self.g["*c3d-pv-sequence*"], 833)
        self.assertIs(self.g["*c3d-pv-last*"], self.last)
        self.assertEqual(self.g["*ci-accepted*"], [833, self.get(self.last, "poses")])
        self.show.assert_not_called()
        self.write.assert_not_called()

    def confirm_and_check(self, x):
        self.call("c3d-pv-confirm")
        self.assertEqual(self.g["*c3d-pv-confirmed*"],
                         ["PREVIEW_CONFIRMED", "tok", self.g["*c3d-pv-sequence*"]])
        self.g["*c3d-jm-token*"] = None
        self.call("c3d-pv-commit")
        self.write.assert_called_once()
        self.assertAlmostEqual(self.position(self.write.call_args.args[1]), x)
        self.assertEqual(self.get(self.g["*ci-check*"], "phase"), "COMMIT")
        self.assertEqual(self.get(self.g["*ci-check*"], "status"), "PASS")

    def test_click_at_orange_mouse_contact_commits_without_retreat(self):
        self.assertAlmostEqual(self.mouse(10., "HOLD"), 10.)
        self.assert_held("BOUND")
        self.confirm_and_check(9.99)
        self.alert.assert_called_once()
        self.proof.assert_not_called()
        self.show.assert_not_called()

    def test_mouse_contact_then_deeper_request_and_retreat(self):
        self.assertAlmostEqual(self.mouse(10., "HOLD"), 10.)
        self.assert_held("BOUND")
        self.proof.assert_not_called()

        # Even a large mouse request only advances the solver by 0.012 mm.
        # The separate proof, not the candidate, must see the full requested X.
        self.assertAlmostEqual(self.mouse(11., "HOLD"), 10.002)
        self.assertAlmostEqual(self.preview.call_args.args[1][3], 10.002)
        self.proof.assert_called_once()
        a, move, b, fixed = self.proof.call_args.args
        self.assertEqual((a, b), ("36/35", "38"))
        self.assertAlmostEqual(move[3], 11.)
        self.assertEqual(fixed[3], 0.)
        self.assert_held("TARGET")
        hold = self.g["*ci-hold*"]
        self.assertEqual(self.get(hold, "bound-source"), "BOUND_TOUCH")
        self.assertIsNone(self.get(hold, "volume-bound"))
        self.assertAlmostEqual(self.get(self.get(hold, "region"), "box")[1][0], 20.002)
        self.assertAlmostEqual(self.get(self.get(hold, "marker-region"), "box")[1][0], 21.)
        for actual, want in zip(self.alert.call_args.args[6:], [20., 0., 0., 21., 10., 10.]):
            self.assertAlmostEqual(actual, want, places=5)

        self.assertAlmostEqual(self.mouse(9., "PREVIEW_SHOWN"), 9.978)
        self.show.assert_called_once()
        self.assertEqual(self.g["*c3d-pv-sequence*"], 834)
        self.confirm_and_check(9.978)
        self.proof.assert_called_once()

    def test_cached_model_failure_allows_only_a_projected_marker(self):
        # A second mouse event must not re-enter the failing boolean modeler.
        self.preview.return_value = "BOUND_MODEL"
        self.mouse(10., "HOLD")
        self.assert_held("BOUND")
        self.assertAlmostEqual(self.tick([12., 4., 0.], 0, "HOLD"), 10.002)
        self.preview.assert_called_once()
        self.proof.assert_called_once()
        self.assertEqual(self.proof.call_args.args[1][3:12:4], [11., 0., 0.])
        self.assert_held("TARGET")
        self.assertEqual(self.get(self.g["*ci-hold*"], "bound-source"), "BOUND_MODEL")
        self.confirm_and_check(9.99)
        self.proof.assert_called_once()

    def test_mouse_beyond_wall_does_not_reuse_a_yellow_marker(self):
        self.assertAlmostEqual(self.mouse(11., "HOLD"), 10.002)
        self.assert_held("TARGET")
        self.assertAlmostEqual(self.mouse(33., "HOLD"), 10.002)
        self.assert_held("BOUND")
        self.proof.assert_called_once()

    def test_proven_step_does_not_replace_its_region_with_the_mouse_target(self):
        # A farther pick permits a larger step that itself establishes overlap.
        self.local = [5., 0., 0.]
        start = self.get(self.g["*sm-g6-state*"], "last")
        self.g["*c3d-cs-scale*"] = self.call(
            "c3d-ik-scale", self.get(start, "model"), self.get(start, "poses"), "A", self.local)
        self.preview.return_value = "YES_VOLUME"
        self.assertAlmostEqual(self.mouse(11., "HOLD"), 10.05)
        self.assert_held("STEP")
        self.assertAlmostEqual(self.alert.call_args.args[9], 20.05)
        self.proof.assert_not_called()

    def test_unproven_or_failed_mouse_diagnostic_keeps_original_hold(self):
        self.proof.side_effect = ["UNPROVEN", "YES", ValueError("unavailable")]
        for x in (11., 12., 13.):
            with self.subTest(target=x):
                self.assertAlmostEqual(self.mouse(x, "HOLD"), 10.002)
                self.assert_held("BOUND")
                self.assertEqual(self.get(self.g["*ci-hold*"], "bound-source"), "BOUND_TOUCH")
        self.assertEqual(self.proof.call_count, 3)

    def test_click_at_orange_right_arrow_stop_commits_last_safe_tick(self):
        # At normal speed the first tick travels 0.012 * pi/6 mm.
        point = [10.99, 0., 0.]
        self.assertAlmostEqual(self.tick(point, 2, "PREVIEW_SHOWN"), 9.9962831853)
        safe = self.g["*c3d-pv-last*"]
        self.assertAlmostEqual(self.tick(point, 2, "HOLD"), 10.0025663706)
        self.assertAlmostEqual(self.preview.call_args.args[1][3], 10.0025663706)
        self.assertIs(self.g["*c3d-pv-last*"], safe)
        self.assertEqual(self.g["*ci-accepted*"], [834, self.get(safe, "poses")])
        self.assertEqual(self.alert.call_args.args[:4], ("tok", 834, 2, "BOUND_HOLD"))
        self.write.assert_not_called()
        self.confirm_and_check(9.9962831853)
        self.show.assert_called_once()
        self.proof.assert_not_called()
