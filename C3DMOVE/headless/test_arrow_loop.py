"""Drive the assembled mouse/arrow event loop, planner and preview with ABI 17 samples."""
from math import radians
from unittest import TestCase
from unittest.mock import Mock, patch

from lisp import Sym, TRUE, cons
from support import orbit_core
from test_collision import record


def tick(ms, mask, x=0.):
    return ["TICK", "tok", float(ms), [x, 10., 0.], mask]


class ArrowLoopTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.call, self.g = vm.call, vm.globals
        self.poll = Mock()
        self.check = Mock(return_value=["VALID", "tok"])
        self.show = Mock(side_effect=lambda token, seq, *_: ["PREVIEW_SHOWN", token, seq])
        self.confirm = Mock(side_effect=lambda token, seq: ["PREVIEW_CONFIRMED", token, seq])
        self.write = Mock(side_effect=AssertionError("Polling must never commit or write a pose"))

        def abort():
            raise ValueError(vm._get(Sym("*dc-error*")) or vm._get(Sym("*g6n-error*")))

        def catch(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as error:
                return error

        self.enterContext(patch.dict(self.g, {
            "getvar": lambda key: "24.1" if key == "ACADVER" else 0,
            "exit": abort, "vl-princ-to-string": repr, "trans": lambda p,*_: p,
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "c3d_jog_poll_17": self.poll, "c3d_jog_check_17": self.check,
            "c3d_pv_show_17": self.show, "c3d_pv_confirm_17": self.confirm,
            "c3d-pv-commit": self.write, "c3d-g6-motion-transact": self.write,
            "c3d-pv-environment": lambda: TRUE, "c3d-g6u-verify": lambda: [TRUE],
            "*dc-error*": None, "*c3d-if-topology*": None, "*c3d-jm-token*": "tok",
            "*c3d-jm-diagnostic*": None, "*c3d-pv-active*": TRUE, "*c3d-pv-sequence*": 0,
            "*c3d-pv-confirmed*": None, "*sm-frames*": 0, "*sm-holds*": 0,
            "*ci-mode*": "On", "*ci-margin*": 2., "*ci-check*": None, "*ci-hold*": None,
            "*ci-accepted*": None, "*ci-model-pair*": None,
        }))
        # Pick the upper left of a WORLD slider. The wall is still 10 mm away.
        zero, axis, pick = [0., 0., 0.], [1., 0., 0.], [0., 10., 0.]
        world = self.call("c3d-g6-world-pose")
        poses = [cons("A", world)]
        joint = self.call("c3d-g6-joint-create", "J", 1, "SLIDER", "WORLD", "A",
                          poses, zero, axis, zero, axis)
        assembly = self.call("c3d-g6-assembly-create", 1, poses, None, [self.get(joint, "joint")], None)
        source = record(model=self.get(assembly, "model"), poses=poses,
                        coordinates=self.get(assembly, "coordinates"), serial=1)
        bound = [record(id="A", handle="36", pose=world)]
        scene = record(bodies=[
            record(owner="36", path=["36/35"], moving=TRUE, chain=None, box=[zero, [10., 10., 10.]]),
            record(owner="38", path=["38"], moving=None, chain=None, box=[[20., 0., 0.], [30., 10., 10.]]),
        ])
        self.g.update({
            "*sm-g6-state*": record(last=source), "*c3d-pv-last*": source,
            "*c3d-m6c-start-state*": record(**{"view-normal": [0., 0., 1.]}),
            "*c3d-ik-request*": record(part="A", local=pick, origin=pick),
            "*c3d-g6b-context*": record(bodies=bound),
            "*ci-bodies*": self.call("c3d-ci-bind", scene, bound),
        })
        self.start = ["READY", "tok", 0., pick]
        self.rebase = ["REBASE", "tok", 10., pick, 0]

    def get(self, obj, key):
        return self.call("c3d-get", Sym(key), obj)

    def events(self, *events):
        self.poll.side_effect = [self.rebase, *events]
        self.assertEqual(self.call("c3d-jm-events-run", self.start), [TRUE])
        self.assertEqual(self.poll.call_count, len(events) + 1)
        self.write.assert_not_called()
        self.assertIsNone(self.g["*ci-hold*"])
        return [(args.args[2], args.args[3][0][1]) for args in self.show.call_args_list]

    def test_mouse_to_held_left_release_right_release_and_click(self):
        frames = self.events(
            tick(30, 0, .1), tick(50, 1, .2), tick(70, 1, .3), tick(90, 0, 8.),
            tick(110, 2, 7.), tick(130, 2, 6.), tick(150, 0, -5.), tick(170, 0, -5.),
            ["CLICK", "tok", 190.])
        self.assertEqual(self.g["*sm-holds*"], 0)
        self.assertEqual([mask for mask, _ in frames], [0, 1, 1, 2, 2])
        step = 10. * radians(30) * .020
        for (_, position), n in zip(frames, (0, 1, 2, 1, 0)):
            self.assertAlmostEqual(position, .1 - n * step)
        self.assertEqual(self.get(self.g["*c3d-jm-diagnostic*"], "key-changes"), 4)
        self.confirm.assert_called_once_with("tok", 5)

    def test_release_during_check_holds_only_that_frame(self):
        self.check.side_effect = [["VALID", "tok"], ["STOP", "INPUT_CHANGED"],
                                  ["VALID", "tok"], ["VALID", "tok"]]
        frames = self.events(tick(30, 1), tick(50, 0), tick(70, 2), tick(90, 0),
                             ["CLICK", "tok", 110.])
        self.assertEqual(self.g["*sm-holds*"], 1)
        self.assertEqual([mask for mask, _ in frames], [2])
        self.assertGreater(frames[0][1], 0.)
        self.confirm.assert_called_once_with("tok", 1)

    def test_confirm_wait_does_not_move_or_require_rebase(self):
        frames = self.events(tick(30, 2), tick(50, 0), ["CONFIRM_WAIT", "tok", 70.],
                             ["CONFIRM_WAIT", "tok", 3000.], ["CLICK", "tok", 3020.])
        self.assertEqual([mask for mask, _ in frames], [2])
        self.assertAlmostEqual(frames[0][1], 10. * radians(30) * .020)
        self.assertEqual(self.g["*sm-holds*"], 0)
        self.confirm.assert_called_once_with("tok", 1)

    def test_confirm_wait_rejects_invalid_receipts_and_pending_rebase(self):
        wait = ["CONFIRM_WAIT", "tok", 50.]
        for event in (wait[:2], wait + [0], ["CONFIRM_WAIT", "other", 50.],
                      ["CONFIRM_WAIT", "tok", -1.], ["CONFIRM_WAIT", "tok", "50"]):
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, "JOG_CONFIRM_WAIT_INVALID"):
                self.events(event, ["CLICK", "tok", 70.])
        for reason in ("KEY_PAUSE", "ORBIT"):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, "JOG_REBASE_REQUIRED"):
                self.events(["PAUSE", "tok", 30., reason], wait, ["CLICK", "tok", 70.])
        self.show.assert_not_called()
        self.confirm.assert_not_called()
        self.write.assert_not_called()

    def test_cancel_during_confirm_wait_never_accepts_the_pose(self):
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 2), tick(50, 0), ["CONFIRM_WAIT", "tok", 70.],
                        ["CANCEL", "USER_CANCELLED"], ["CLICK", "tok", 90.])
        self.assertEqual(self.g["*sm-frames*"], 1)
        self.assertIsNone(self.g["*c3d-pv-confirmed*"])
        self.confirm.assert_not_called()
        self.write.assert_not_called()

    def test_opposing_keys_and_modifier_release_are_idle(self):
        frames = self.events(tick(30, 3), tick(50, 5), tick(70, 4), tick(90, 10),
                             tick(110, 0), ["CLICK", "tok", 130.])
        self.assertEqual([mask for mask, _ in frames], [5, 10])
        self.assertAlmostEqual(frames[0][1], -10. * radians(5) * .020)
        self.assertAlmostEqual(frames[1][1] - frames[0][1], 10. * radians(.5) * .020)
        self.assertEqual(self.g["*sm-holds*"], 0)
        self.confirm.assert_called_once_with("tok", 2)

    def test_key_and_drawing_focus_pauses_rebase_without_travel(self):
        frames = self.events(
            tick(30, 1), ["PAUSE", "tok", 50., "KEY_PAUSE"],
            ["PAUSE", "tok", 70., "RELEASE_INPUT"],
            ["REBASE", "tok", 2000., [30., 10., 0.], 0],
            tick(2020, 2, 30.), ["PAUSE", "tok", 2040., "DRAWING_FOCUS_CHANGED"],
            ["REBASE", "tok", 5000., [-30., 10., 0.], 0],
            tick(5020, 2, -30.), tick(5040, 0, -30.), ["CLICK", "tok", 5060.])
        self.assertEqual([mask for mask, _ in frames], [1, 2, 2])
        diag = self.g["*c3d-jm-diagnostic*"]
        self.assertEqual(self.get(diag, "last-input-pause"), "DRAWING_FOCUS_CHANGED")
        self.assertEqual(self.get(diag, "last-arrow-mask"), 2)
        counts = self.get(diag, "pause-counts")
        for reason in ("KEY_PAUSE", "RELEASE_INPUT", "DRAWING_FOCUS_CHANGED"):
            self.assertEqual(self.call("c3d-get", reason, counts), 1)
        step = 10. * radians(30) * .020
        for (_, position), expected in zip(frames, (-step, 0., step)):
            self.assertAlmostEqual(position, expected)
        self.assertEqual(self.g["*sm-holds*"], 0)
        self.confirm.assert_called_once_with("tok", 3)

    def test_pause_counts_are_bounded_and_reset_for_every_move(self):
        self.g["tblobjname"] = lambda *_: "doc"
        self.call("c3d-jm-diag-start")
        reasons = ("KEY_PAUSE", "DRAWING_FOCUS_CHANGED", "DRAWING_REFOCUS", "FOCUS_WAIT",
                   "ORBIT", "NAVIGATION", "OUTSIDE_OR_BUSY", "RELEASE_INPUT", "RELEASE_MOUSE")
        for i, reason in enumerate(reasons * 51):
            self.call("c3d-jm-diag-event", ["PAUSE", "tok", float(i), reason])
        diag = self.g["*c3d-jm-diagnostic*"]
        self.assertEqual(self.call("c3d-get", "PAUSE", self.get(diag, "counts")), 459)
        self.call("c3d-jm-diag-event", ["PAUSE", "tok", 460., "UNKNOWN_INPUT"])
        counts = self.get(self.g["*c3d-jm-diagnostic*"], "pause-counts")
        self.assertEqual(len(counts), len(reasons))
        for reason in reasons:
            self.assertEqual(self.call("c3d-get", reason, counts), 51)
        self.call("c3d-jm-diag-start")
        self.assertIsNone(self.get(self.g["*c3d-jm-diagnostic*"], "pause-counts"))

    def test_click_before_rebase_never_confirms(self):
        with self.assertRaisesRegex(ValueError, "JOG_REBASE_REQUIRED"):
            self.events(tick(30, 1), ["PAUSE", "tok", 50., "KEY_PAUSE"],
                        ["CLICK", "tok", 70.])
        self.confirm.assert_not_called()
        self.write.assert_not_called()

    def test_drawing_refocus_survives_release_and_resumes_arrows(self):
        frames = self.events(
            ["PAUSE", "tok", 30., "FOCUS_WAIT"], ["PAUSE", "tok", 50., "DRAWING_REFOCUS"],
            ["PAUSE", "tok", 70., "RELEASE_INPUT"], ["REBASE", "tok", 90., [0., 10., 0.], 0],
            tick(110, 1), tick(130, 0), ["CLICK", "tok", 150.])
        self.assertEqual([mask for mask, _ in frames], [1])
        self.assertEqual(self.get(self.g["*c3d-jm-diagnostic*"], "last-input-pause"), "DRAWING_REFOCUS")
        self.confirm.assert_called_once_with("tok", 1)

    def test_focus_wait_preserved_on_cancel_without_confirming(self):
        with self.assertRaisesRegex(ValueError, "FOCUS_LOST"):
            self.events(tick(30, 2), ["PAUSE", "tok", 50., "FOCUS_WAIT"],
                        ["CANCEL", "FOCUS_LOST"])
        self.assertEqual(self.get(self.g["*c3d-jm-diagnostic*"], "last-input-pause"), "FOCUS_WAIT")
        self.confirm.assert_not_called()
        self.write.assert_not_called()

    def test_held_arrow_rebase_waits_for_a_fresh_tick(self):
        frames = self.events(
            ["PAUSE", "tok", 30., "DRAWING_REFOCUS"],
            ["REBASE", "tok", 4000., [55., 10., 0.], 1], tick(4020, 1, 55.),
            tick(4040, 0), ["CLICK", "tok", 4060.])
        self.assertEqual([mask for mask, _ in frames], [1])
        self.assertAlmostEqual(frames[0][1], -10. * radians(30) * .020)
        self.assertEqual(self.get(self.g["*c3d-jm-diagnostic*"], "key-changes"), 1)
        self.confirm.assert_called_once_with("tok", 1)

    def test_releasing_after_refocus_never_moves_to_the_cursor(self):
        events = []
        for index, mask in enumerate((1, 2, 5, 6, 9, 10, 13, 14)):
            ms = 100. * (index + 1)
            events.extend((["PAUSE", "tok", ms, "DRAWING_REFOCUS"],
                           ["REBASE", "tok", ms + 20., [5., 10., 0.], mask],
                           tick(ms + 40., 0, 4.)))
        self.assertEqual(self.events(*events, ["CLICK", "tok", 900.]), [])
        self.check.assert_not_called()
        self.confirm.assert_called_once_with("tok", 0)

    def test_held_rebase_requires_immediate_refocus_and_a_single_arrow(self):
        cases = [((), 1), (("ORBIT", "DRAWING_REFOCUS"), 1)]
        cases += [(("DRAWING_REFOCUS", reason), 2) for reason in
                  ("KEY_PAUSE", "DRAWING_FOCUS_CHANGED", "FOCUS_WAIT", "OUTSIDE_OR_BUSY", "RELEASE_INPUT")]
        cases += [(("DRAWING_REFOCUS",), mask) for mask in (1., 3, 4, 7, 8, 11, 12, 15, 16, -1)]
        for reasons, mask in cases:
            with self.subTest(reasons=reasons, mask=mask), self.assertRaisesRegex(
                    ValueError, "JOG_REBASE_EVENT_INVALID"):
                pauses = [["PAUSE", "tok", 30. + i, reason] for i, reason in enumerate(reasons)]
                self.events(*pauses, ["REBASE", "tok", 50., [0., 10., 0.], mask],
                            tick(70, 2), ["CLICK", "tok", 90.])
        self.show.assert_not_called()
        self.confirm.assert_not_called()
        self.write.assert_not_called()

    def test_key_change_during_display_retries_from_last_acknowledged_frame(self):
        self.show.side_effect = [["PREVIEW_SHOWN", "tok", 1], ["STOP", "INPUT_CHANGED"],
                                 ["PREVIEW_SHOWN", "tok", 2]]
        frames = self.events(tick(30, 2), tick(50, 2), tick(70, 1), tick(90, 0),
                             ["CLICK", "tok", 110.])
        self.assertEqual([mask for mask, _ in frames], [2, 2, 1])
        self.assertEqual(self.g["*sm-holds*"], 1)
        self.assertEqual(self.g["*sm-frames*"], 2)
        self.assertAlmostEqual(frames[-1][1], 0.)
        self.confirm.assert_called_once_with("tok", 2)

    def test_cancel_during_held_arrow_never_confirms(self):
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 1), tick(50, 1), ["CANCEL", "USER_CANCELLED"],
                        ["CLICK", "tok", 90.])
        self.assertEqual(self.g["*sm-frames*"], 2)
        self.assertEqual(self.poll.call_count, 4)
        self.confirm.assert_not_called()
        self.write.assert_not_called()
        self.assertIsNone(self.g["*c3d-pv-confirmed*"])

    def test_native_cancel_in_permit_preserves_the_reason(self):
        self.check.return_value = ["CANCEL", "FOCUS_LOST"]
        with self.assertRaisesRegex(ValueError, "FOCUS_LOST"):
            self.events(tick(30, 2), ["CLICK", "tok", 50.])
        self.show.assert_not_called()
        self.confirm.assert_not_called()
        self.write.assert_not_called()


class DynamicInputTests(TestCase):
    def setUp(self):
        vm = orbit_core()
        self.call = vm.call
        self.vars = {"ACADVER": "24.1s", "DYNMODE": 3}
        self.setvar = Mock(side_effect=self.vars.__setitem__)
        self.output, self.observed = [], []
        self.error = Mock()

        def catch(fn, args):
            try:
                return self.call(fn, *(args or []))
            except ValueError as error:
                return error

        def move(command):
            self.assertEqual(command, "C3DMOVE")
            self.call("c3d-ik-pick")
            self.observed.append(self.vars["DYNMODE"])
            return "DONE"

        def select(prompt):
            self.observed.append(self.vars["DYNMODE"])
            return ["A", [0., 0., 0.]]

        self.select = Mock(side_effect=select)
        self.move = Mock(side_effect=move)
        self.enterContext(patch.dict(vm.globals, {
            "getvar": self.vars.__getitem__, "setvar": self.setvar,
            "substr": lambda s, i, n: s[i-1:i-1+n], "princ": lambda s="": self.output.append(s),
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "c3d-error": self.error, "c3d-jm-input-ready": lambda: [TRUE],
            "c3d-jb-check": lambda: record(status="READY"), "c3d-br-public": self.move,
            "entsel": self.select, "c3d-find-part-by-entity": lambda _: record(id="A"),
            "trans": lambda p, *_: p,
        }))

    def test_both_command_aliases_disable_before_pick_and_restore_exact_mode(self):
        for command, initial in (("c:cmove", 3), ("c:c3dmove", 1), ("c:cmove", 2)):
            self.vars["DYNMODE"] = initial
            self.assertEqual(self.call(command), "DONE")
            self.assertEqual(self.observed[-2:], [-initial, -initial])
            self.assertEqual(self.vars["DYNMODE"], initial)
            self.assertEqual([c.args for c in self.setvar.call_args_list[-2:]],
                             [("DYNMODE", -initial), ("DYNMODE", initial)])
        self.assertFalse("".join(self.output))

    def test_existing_off_and_unsupported_hosts_do_not_write(self):
        for version, initial in (("24.1", 0), ("24.1", -2), ("26.0", 3)):
            self.vars.update(ACADVER=version, DYNMODE=initial)
            self.call("c:cmove")
            self.assertEqual(self.observed[-2:], [initial, initial])
        self.setvar.assert_not_called()

    def test_esc_and_unexpected_error_both_restore(self):
        self.select.side_effect = ValueError("USER_CANCELLED")
        self.call("c:cmove")
        self.error.assert_called_with("USER_CANCELLED")
        self.assertEqual(self.vars["DYNMODE"], 3)
        self.move.side_effect = ValueError("COMMAND_FAILURE")
        self.call("c:c3dmove")
        self.error.assert_called_with("COMMAND_FAILURE")
        self.assertEqual(self.vars["DYNMODE"], 3)
        self.assertEqual(self.setvar.call_count, 4)

    def test_failed_disable_warns_and_continues(self):
        self.setvar.side_effect = ValueError("WRITE_FAILED")
        self.assertEqual(self.call("c:cmove"), "DONE")
        self.assertEqual(self.observed, [3, 3])
        self.assertIn("동적 입력", "".join(self.output))
        self.setvar.assert_called_once_with("DYNMODE", -3)

    def test_external_change_is_never_overwritten(self):
        self.move.side_effect = lambda _: self.vars.update(DYNMODE=-1)
        self.call("c:cmove")
        self.setvar.assert_called_once_with("DYNMODE", -3)
        self.assertEqual(self.vars["DYNMODE"], -1)
        self.assertIn("DYNMODE", "".join(self.output))

    def test_restore_failure_warns_without_changing_motion_result(self):
        def write(name, value):
            if value > 0:
                raise ValueError("RESTORE_FAILED")
            self.vars[name] = value
        self.setvar.side_effect = write
        self.assertEqual(self.call("c:cmove"), "DONE")
        self.assertEqual(self.vars["DYNMODE"], -3)
        self.assertIn("DYNMODE", "".join(self.output))
        self.assertIn("3", "".join(self.output))
