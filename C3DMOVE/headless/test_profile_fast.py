"""R19C input, independent commit checks and single publication on a mock drawing."""
from functools import lru_cache
from math import radians
from unittest.mock import patch

import test_profile_perf as perf
import build_profile_fast as release
from lisp import Runtime, Sym, TRUE, cons
from profile_mock import track
from test_profile_loop import A, FLAT, turn


@lru_cache(maxsize=1)
def fast_core():
    return Runtime(release.render_profile_fast()[release.CORE])


class SinglePublishTests(perf.ProfileMotionTests):
    # Run the R19B roller, stale token, 90-corner, negative-angle, bad PRIME,
    # follower, cancellation and changed prism cases on the new event loop.
    def setUp(self):
        self.enterContext(patch.object(perf.tests, "perf_core", fast_core))
        super().setUp()

    def begin(self, kind=FLAT, driver=A, n=360, start=.24, serial=None):
        super().begin(kind, driver, n, start)
        if serial is not None:
            self.before = self.drawing = self.source = self.put(self.before, "serial", serial)
            self.g["*c3d-pv-last*"] = self.before
        self.g.update({"*r19b-io*": None, "*r19b-verify-ms*": None})
        self.g["c3d-m6c-view"] = lambda: self.get(self.g["*c3d-m6c-start-state*"], "view")
        self.g.pop("c3d-g6u-verify")
        self.commit_reads = []
        self.partial = None
        # Use the real motion-start and verify routines. The drawing double
        # supplies a valid, closed snapshot of the existing PIN/SLIDER pair.
        model = self.get(self.before, "model")
        result = self.call("c3d-g6-motion-start", model, self.get(model, "rev"),
                           self.get(self.before, "binding"), self.refs[0 if driver == A else 1],
                           Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "READY")
        state = self.g["*sm-g6-state*"] = self.get(result, "state")
        self.assertEqual(self.call("c3d-g6-motion-state-p", state), TRUE)
        self.assertEqual(self.get(state, "start"), self.before)
        self.assertFalse(self.ops)

    def io(self, stage, frame):
        if stage == "read" and fast_core()._get("*r19b-verify-ms*") is None:
            # Opening and unwritten-source observation happen outside the
            # publication timer. Neither may start a transaction.
            self.assertIsNone(frame)
            return self.backend(stage, frame)
        if stage == "read":
            self.commit_reads.append(self.drawing)
        else:
            self.assertEqual(self.get(frame, "operation"), "PROFILE_COMMIT")
            self.assertEqual(self.get(frame, "start"), self.before)
            self.assertEqual(self.get(frame, "last"), self.before)
            target = self.get(frame, "next")
            self.assertIsNone(self.get(target, "open"))
            self.assertEqual(self.get(target, "serial"), self.get(self.before, "serial")+2)
            if stage == "publish":
                self.assertTrue(self.get(self.drawing, "open"))
                self.assertEqual(self.get(self.drawing, "poses"), self.get(target, "poses"))
                self.assertEqual(self.get(self.drawing, "coordinates"), self.get(self.before, "coordinates"))
        result = super().io(stage, frame)
        if stage == "apply" and self.fault == "second":
            self.partial = self.drawing
        return result

    def backend(self, stage, frame):
        """Add publication, rollback and BLOCK faults to the drawing double."""
        refused = {"publish": {"publish": "PROFILE_OPEN_READBACK_MISMATCH"},
                   "rollback": {"publish": "NATIVE_UNDO_END_FAILED",
                                "rollback": "PROFILE_ROLLBACK_AFTER_CLOSE"}}
        reason = refused.get(self.fault, {}).get(stage)
        if reason:
            self.ops.append((self.get(frame, "operation"), stage))
            return cons(None, reason)
        if stage == "block":
            self.ops.append((self.get(frame, "operation"), stage))
            return [TRUE]
        return super().backend(stage, frame)

    def run_drag(self, angles=(.26, .28, .30), cancel=False):
        def ticks():
            yield self.rebase
            for i, angle in enumerate(angles):
                self.permit = 0
                yield turn(50 + 40*i, angle)
            yield ["CANCEL", "USER_CANCELLED"] if cancel else ["CLICK", "tok", 250.]

        self.poll.side_effect = ticks()
        self.assertEqual(self.call("c3d-ik-events"), [TRUE])
        self.close.assert_called_once_with("tok")
        self.confirm.assert_called_once_with("tok", len(angles))
        self.assertEqual(len(self.draws), len(angles))
        for i, angle in enumerate(angles):
            self.frame(i, angle)
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method")],
                         ["COMMIT", "PASS", "PROFILE_SUPPORT"])
        self.metrics(report, angles[-1])
        self.assertEqual(self.ops, [("PROFILE_COMMIT", stage) for stage in ("begin", "apply", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), self.get(self.before, "serial")+2)
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.call("c3d-g6-motion-check", self.drawing), TRUE)
        state = self.g["*sm-g6-state*"]
        self.assertEqual(self.get(state, "status"), "CLOSED")
        self.assertEqual(self.get(state, "last"), self.drawing)
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.assertTrue(self.g["*sm-g6-written*"])
        self.assertIsNone(self.g["*sm-g6-blocked*"])
        self.assertEqual(self.commit_reads[-1], self.drawing)
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[-1][3])
        a, y = self.coordinates(self.drawing)
        self.assertAlmostEqual(a, angles[-1])
        self.assertAlmostEqual(y, self.reference(a)[1]-self.base[1])
        self.prime.assert_called_once()
        self.assertEqual(self.read_prism.call_count, 2)
        self.assertIsNone(self.g.get("*r19b-key*"))
        self.assertIsNone(self.g.get("*r19b-io*"))

        def stat(name):
            return self.get(self.g["*c3d-if-profile*"], name)
        self.assertEqual(stat("commit-path"), "PROFILE_SINGLE_PUBLISH")
        self.assertEqual(stat("commit-finish-ms"), 0.)
        self.assertGreater(stat("commit-transact-ms"), 0.)
        self.assertEqual(stat("commit-total-ms"), stat("commit-verify-ms") +
                         stat("commit-collision-ms") + stat("commit-transact-ms"))
        self.assertTrue(stat("commit-io"))
        return stat

    def test_fresh_proof_and_exact_phase_timing(self):
        self.begin()

        def timed(fn, cost):
            def call(*args):
                self.clock += cost
                return fn(*args)
            return call

        self.read_prism.side_effect = timed(self.read_prism.side_effect, 17)
        self.track.side_effect = timed(track, 1)
        self.g["c3d-ci-capture"] = timed(self.g["c3d-ci-capture"], 5)
        self.g["c3d_pv_show_25"] = timed(self.g["c3d_pv_show_25"], 3)
        stat = self.run_drag()
        self.assertEqual([stat(k) for k in ("preview-sampleat", "preview-track", "preview-reuse")],
                         [4, 0, 2])
        self.assertEqual(self.sample.call_count, 4)
        self.assertEqual(self.track.call_count, 6)  # Two at START, four independent at commit.
        self.assertEqual(stat("commit-verify-ms"), 5.)
        self.assertEqual(stat("commit-profile-ms"), 19.)
        # Same phase boundaries as R19B, so the numbers stay comparable: the
        # collision phase includes c3d-ci-commit's closing source re-read.
        self.assertEqual(stat("commit-collision-ms"), 36.)
        # Initial verify and ci-commit's verify are outside the transaction.
        self.assertEqual(stat("commit-transact-ms"), (len(self.commit_reads)-2+len(self.ops))*5)
        # One publication: CHECK, BEGIN, APPLY, VERIFY, PUBLISH and after close.
        self.assertEqual(len(self.commit_reads), 8)
        for name, calls, ms in (("scan", 2, 10.), ("prism", 1, 17.), ("track", 4, 4.)):
            row = self.get(stat("commit-io"), name)
            self.assertEqual((self.get(row, "calls"), self.get(row, "ms")), (calls, ms))
        self.assertNotIn("stale", str(self.g["*c3d-if-profile*"]))
        # Drive start and per-stage preview means, plus the model identity.
        self.assertEqual([stat(k) for k in ("kind", "facets")], ["FLAT", 360])
        for name in ("drive-start-ms", "mean-plan-ms", "mean-input-check-ms",
                     "mean-final-check-ms", "mean-display-ms", "mean-show-ms"):
            self.assertIsNotNone(stat(name), name)
            self.assertGreaterEqual(stat(name), 0, name)
        self.assertEqual(stat("mean-show-ms"), 3.)  # Native show on all three frames.

    def check_recovery(self):
        # Mirror c3d-g6u-run's error exit. This must not open another Undo
        # group or attempt a separate CANCEL after a complete restoration.
        ops = self.ops.copy()
        self.assertEqual(self.call("c3d-jm-close-active"), [TRUE])
        self.assertEqual(self.call("c3d-g6u-end", TRUE), [TRUE])
        self.close.assert_called_once_with("tok")
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.assertIsNone(self.g["*sm-g6-blocked*"])
        self.assertEqual(self.ops, ops)
        self.assertEqual(self.drawing, self.before)
        self.assertIsNone(self.get(self.drawing, "open"))

    def test_cancel_closes_before_returning_without_write(self):
        super().test_cancel_closes_before_returning_without_write()
        self.check_recovery()

    def test_second_block_write_restores_closed_start_without_another_cancel(self):
        self.begin()
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.run_drag()
        self.assertEqual(self.ops, [("PROFILE_COMMIT", stage) for stage in ("begin", "apply", "rollback")])
        old = self.get(self.before, "poses")
        partial = self.get(self.partial, "poses")
        self.assertNotEqual(old[0], partial[0])
        self.assertEqual(old[1], partial[1])
        self.assertEqual(self.commit_reads[-1], self.before)
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.assertEqual(self.get(self.g["*sm-g6-state*"], "last"), self.before)
        self.check_recovery()

    def test_changed_snapshot_after_end_fails_before_begin(self):
        self.begin()

        def changed(token):
            self.drawing = self.put(self.before, "serial", self.get(self.before, "serial")+1)
            return ["CLOSED", token]

        self.close.side_effect = changed
        with self.assertRaisesRegex(ValueError, "SOURCE_OR_READBACK_CHANGED"):
            self.run_drag()
        self.assertEqual(self.ops, [])
        self.assertEqual(self.read_prism.call_count, 1)
        self.assertNotEqual(self.before, self.drawing)

    def test_reported_turn_beyond_one_lap_keeps_unwrapped_angle(self):
        self.begin(start=radians(446.))
        self.run_drag((radians(448.), radians(449.993)))
        report = self.g["*ci-check*"]
        self.assertAlmostEqual(self.get(report, "follower-y"), 12.867484334)
        self.assertAlmostEqual(self.get(report, "phase-deg"), 89.993)
        self.assertAlmostEqual(self.get(report, "stop-gap"), 8.132515666)

    def test_commit_needs_two_available_serial_numbers(self):
        self.begin(serial=2147483645)
        with self.assertRaisesRegex(ValueError, "SERIAL_EXHAUSTED"):
            self.run_drag()
        self.assertEqual(self.ops, [])
        self.check_recovery()

    def test_refused_publication_restores_the_closed_start(self):
        self.begin()
        self.fault = "publish"
        with self.assertRaisesRegex(ValueError, "PROFILE_OPEN_READBACK_MISMATCH"):
            self.run_drag()
        self.assertEqual(self.ops, [("PROFILE_COMMIT", stage)
                                    for stage in ("begin", "apply", "publish", "rollback")])
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.check_recovery()

    def test_unconfirmed_rollback_is_reported_blocked_not_successful(self):
        self.begin()
        self.fault = "rollback"
        with self.assertRaisesRegex(ValueError, "NATIVE_UNDO_END_FAILED"):
            self.run_drag()
        self.assertEqual(self.ops, [("PROFILE_COMMIT", stage)
                                    for stage in ("begin", "apply", "publish", "rollback", "block")])
        self.assertTrue(self.g["*sm-g6-blocked*"])
        self.assertIsNone(self.g["*sm-g6-ended*"])
        self.assertEqual(self.call("c3d-jm-close-active"), [TRUE])
        self.assertEqual(self.call("c3d-g6u-end", TRUE).cdr, "G6_RECOVERY_UNCONFIRMED")
        end = self.g["*c3d-br-last-end*"]
        self.assertEqual(self.get(self.get(end, "final"), "status"), "RECOVERY_BLOCKED")

    def test_unmoved_click_verifies_again_and_writes_nothing(self):
        self.begin()
        start = self.coordinates(self.before)[0]
        self.poll.side_effect = [self.rebase, turn(50, start), ["CLICK", "tok", 90.]]
        self.check_unmoved()

    def test_click_without_any_movement_writes_nothing(self):
        self.begin()
        self.poll.side_effect = [self.rebase, ["CLICK", "tok", 90.]]
        self.check_unmoved()

    def check_unmoved(self):
        self.assertEqual(self.call("c3d-ik-events"), [TRUE])
        self.assertEqual(self.ops, [])
        self.assertEqual(self.drawing, self.before)
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.assertIsNone(self.g["*sm-g6-written*"])
        stat = self.g["*c3d-if-profile*"]
        self.assertEqual(self.get(stat, "commit-path"), "PROFILE_NO_CHANGE")
        self.assertEqual(self.get(stat, "commit-transact-ms"), 0.)
