"""Run R19B from c3d-ik-events through END, fresh STEP and FINISH."""
from math import radians
from unittest import TestCase
from unittest.mock import Mock, patch

import support
import test_profile_commit as commit
import test_profile_perf_regression as tests
from lisp import TRUE
from profile_mock import custom, track
from test_collision import record
from test_profile_loop import ProfileFixture, A, B, FLAT, ROLLER, turn


class ProfileMotionTests(ProfileFixture, TestCase):
    put = commit.ProfileCommitTests.put
    backend = commit.ProfileCommitTests.backend
    key = "TRACK:" + 32*"D"

    def setUp(self):
        with patch.object(support, "profile_core", tests.perf_core):
            super().setUp()
        tests.bind_collision(self)

    def begin(self, kind=FLAT, driver=A, n=360, start=.24):
        self.profile(kind, start, driver=driver, vertices=custom(n), reference_count=2)
        self.before = self.drawing = self.source
        self.ops, self.fault = [], None
        self.read_prism.reset_mock()
        self.track.reset_mock()
        self.prime = Mock(return_value=self.key)
        self.sample = Mock(side_effect=self.fast)
        self.start_input = Mock(return_value=self.start)
        self.close = Mock(return_value=["CLOSED", "tok"])
        self.g.pop("c3d-pv-commit")
        self.g.pop("c3d-g6-motion-transact")
        self.clock = 0
        self.g.update({
            "c3d_ci22_prime_13": self.prime, "c3d_ci22_sampleat_13": self.sample,
            "tblobjname": lambda *_: "modelspace", "vl-symbol-name": str.upper,
            "c3d-ci-begin": lambda: TRUE, "c3d_jog_start_25": self.start_input,
            "c3d_jog_end_25": self.close, "c3d_pv_begin_25": lambda *_: ["PREVIEW_READY", "tok", 0],
            "*c3d-jm-token*": None, "*c3d-jm-pending-close*": None,
            "*sm-g6-ended*": None, "*sm-g6-written*": None, "*sm-g6-blocked*": None,
            "c3d-g6b-io": self.io, "getvar": self.getvar, "*c3d-if-profile*": record(stale=1),
            "*sm-g6-state*": record(schema=1, status="ACTIVE", start=self.before, last=self.before,
                                     driver=self.refs[0 if driver == A else 1]),
        })

    def getvar(self, key):
        if key == "MILLISECS":
            return self.clock
        return "24.1" if key == "ACADVER" else 0

    def io(self, stage, frame):
        self.close.assert_called_once_with("tok")
        self.assertIsNone(self.g["*c3d-jm-token*"])
        self.assertEqual(tests.perf_core()._get("*r19b-io*"), TRUE)
        self.clock += 5
        return self.backend(stage, frame)

    def fast(self, key, angle):
        self.assertEqual(key, self.key)
        self.assertFalse(self.ops)
        self.assertFalse(self.close.called)
        ring, radius, origin = self.prime.call_args.args
        self.assertEqual((len(ring), radius, origin), (len(self.vertices), self.radius, 0.))
        return track(ring, radius, angle)

    def run_drag(self, angles=(.26, .28, .30), cancel=False):
        def ticks():
            yield self.rebase
            for index, angle in enumerate(angles):
                self.permit = 0
                yield turn(50+40*index, angle)
            yield ["CANCEL", "USER_CANCELLED"] if cancel else ["CLICK", "tok", 250.]

        self.poll.side_effect = ticks()
        self.assertEqual(self.call("c3d-ik-events"), [TRUE])
        self.close.assert_called_once_with("tok")
        self.assertEqual(len(self.draws), len(angles))
        for i, angle in enumerate(angles):
            self.frame(i, angle)
        self.assertEqual([self.get(self.g["*ci-check*"], k) for k in ("phase", "status", "method")],
                         ["COMMIT", "PASS", "PROFILE_SUPPORT"])
        self.metrics(self.g["*ci-check*"], angles[-1])
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), self.get(self.before, "serial")+2)
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.prime.assert_called_once()
        self.assertEqual(self.read_prism.call_count, 2)  # START and independent COMMIT
        self.assertIsNone(self.g.get("*r19b-key*"))
        self.assertIsNone(self.g.get("*r19b-io*"))
        return lambda k: self.get(self.g["*c3d-if-profile*"], k)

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
        stat = self.run_drag()
        self.assertEqual(self.sample.call_count, 4)
        self.assertEqual(self.track.call_count, 6)  # two start, four commit
        self.assertEqual([stat(k) for k in ("preview-sampleat", "preview-track", "preview-reuse")],
                         [4, 0, 2])
        step, finish = stat("commit-step-ms"), stat("commit-finish-ms")
        self.assertGreater(step, 0)
        self.assertGreater(finish, 0)
        self.assertEqual(stat("commit-total-ms"), step + finish)
        self.assertEqual(stat("commit-transact-ms"), step - 31)
        self.assertEqual(stat("commit-profile-ms"), 19.)
        self.assertEqual(stat("commit-collision-ms"), 31.)
        for key, count, elapsed in (("scan", 2, 10.), ("prism", 1, 17.), ("track", 4, 4.)):
            row = self.get(stat("commit-io"), key)
            self.assertEqual((self.get(row, "calls"), self.get(row, "ms")), (count, elapsed))
        self.assertEqual(stat("commit-verify-ms"), 0.)
        self.assertNotIn("stale", str(self.g["*c3d-if-profile*"]))

    def test_roller_reverses_without_changing_spin_or_contact(self):
        self.begin(ROLLER)
        stat = self.run_drag((.26, .28, .26, .23))
        self.assertEqual(stat("preview-sampleat"), 5)
        self.assertEqual(stat("preview-reuse"), 3)
        self.assertEqual(self.track.call_count, 6)

    def test_reported_negative_angle_from_r19a(self):
        # Replay the final part of the user's clockwise turn at CAD log precision.
        self.begin(start=radians(-342.))
        self.run_drag((radians(-344.), radians(-346.054)))
        report = self.g["*ci-check*"]
        self.assertAlmostEqual(self.get(report, "follower-y"), 10.0971, places=4)
        self.assertAlmostEqual(self.get(report, "phase-deg"), 13.946, places=3)
        self.assertAlmostEqual(self.get(report, "stop-gap"), 10.9029, places=4)

    def test_stale_key_recomputes_same_frame_then_uses_normal_track(self):
        self.begin(n=90)
        self.sample.side_effect = lambda *args: (self.fast(*args) if self.sample.call_count < 3
                                                else "CI22_ERROR TRACK_STALE")
        stat = self.run_drag()
        self.assertEqual(self.sample.call_count, 3)
        self.assertEqual(stat("preview-sampleat"), 2)
        self.assertEqual(stat("preview-track"), 3)
        self.assertEqual(stat("preview-reuse"), 1)

    def test_follower_stops_before_input_and_has_no_previous_timing(self):
        self.begin(driver=B)
        with self.assertRaisesRegex(ValueError, "PROFILE_DRIVE_CAM_ONLY"):
            self.run_drag()
        self.assertIsNone(self.g["*c3d-if-profile*"])
        self.assertEqual(self.get(self.g["*r8-detail*"], "status"), "HOLD")
        self.prime.assert_not_called()
        self.start_input.assert_not_called()
        self.assertEqual((self.ops, self.draws, self.poll.call_count), ([], [], 0))

    def test_cancel_closes_before_returning_without_write(self):
        self.begin()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.run_drag(cancel=True)
        self.close.assert_called_once_with("tok")
        self.assertIsNone(self.g.get("*r19b-key*"))
        self.assertEqual(self.ops, [])
        self.assertEqual(self.before, self.drawing)
        self.assertIsNone(self.get(self.g["*c3d-if-profile*"], "commit-total-ms"))

    def test_late_geometry_change_is_not_hidden_by_numeric_cache(self):
        self.begin()
        def lose_proof(token):
            self.read_prism.side_effect = lambda _: "UNPROVEN"
            return ["CLOSED", token]
        self.close.side_effect = lose_proof
        with self.assertRaisesRegex(ValueError, "CAM_SOURCE_CHANGED"):
            self.run_drag()
        self.assertTrue(self.close.called)
        self.assertEqual(self.read_prism.call_count, 2)
        self.assertEqual(self.ops, [])
        self.assertEqual(self.before, self.drawing)

    def test_bad_prime_cannot_acquire_input(self):
        self.begin()
        self.prime.return_value = "NOT_A_TRACK"
        with self.assertRaisesRegex(ValueError, "PROFILE_PRIME_INVALID"):
            self.run_drag()
        self.start_input.assert_not_called()
        self.assertEqual(self.ops, [])


class ProfileDemo13Tests(TestCase):
    def test_reference_curve_command_uses_uncached_api(self):
        import test_profile_demo as legacy
        from lisp import Sym
        case = legacy.ProfileDemoTests()
        self.addCleanup(case.doCleanups)
        with patch.object(legacy, "profile_core", tests.perf_core):
            case.setUp()
        for name in list(case.g):
            if name.startswith("c3d_ci22_") and name.endswith("_11"):
                case.g[name[:-2]+"13"] = case.g.pop(name)
        def symbol_type(name):
            self.assertEqual(name, Sym("c3d_ci22_track_13"))
            return Sym("exrxsubr")
        case.g["c3d-jb-symbol-type"] = symbol_type
        case.test_virtual_command_uses_full_reference_geometry_and_real_angles()
