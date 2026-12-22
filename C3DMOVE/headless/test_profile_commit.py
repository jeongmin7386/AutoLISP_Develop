"""R19 profile rediscovery, checked publication and two-entity rollback."""
from math import tau
from unittest import TestCase

import test_rotary_commit
from lisp import Sym, TRUE
from profile_mock import track
from test_profile_loop import FLAT, PATHS, ROLLER, ProfileFixture, turn


class ProfileCommitTests(ProfileFixture, TestCase):
    put = test_rotary_commit.RotaryCommitTests.put
    backend = test_rotary_commit.RotaryCommitTests.backend
    finish_input = test_rotary_commit.RotaryCommitTests.finish_input

    def publish(self, expected):
        self.read_prism.reset_mock()
        self.cylinder.reset_mock()
        self.box.reset_mock()
        self.track.reset_mock()
        self.assertEqual(self.call("c3d-pv-commit"), [TRUE])
        self.proven()
        report = self.g["*ci-check*"]
        self.assertEqual([self.get(report, k) for k in ("phase", "status", "method", "pairs")],
                         ["COMMIT", "PASS", "PROFILE_SUPPORT", 3])
        self.metrics(report, expected)
        self.assertTrue(self.get(self.drawing, "open"))
        result = self.call("c3d-g6-motion-end", self.g["*sm-g6-state*"], None, Sym("c3d-g6b-io"))
        self.assertEqual(self.get(result, "status"), "COMMITTED")
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "publish"),
                                    ("FINISH", "apply"), ("FINISH", "publish")])
        self.assertEqual(self.get(self.drawing, "serial"), self.get(self.before, "serial")+2)
        for field in ("poses", "coordinates"):
            self.assertEqual(self.get(self.drawing, field), self.get(self.proposed, field))
        self.assertEqual(self.call("c3d-pv-rows", self.get(self.drawing, "poses")), self.draws[-1][3])
        angle, qy = self.coordinates(self.drawing)
        self.assertAlmostEqual(angle, expected)
        self.assertAlmostEqual(qy, self.reference(expected)[1]-self.base[1])

    def test_save_after_two_turns_then_reopen_rotated_prism_and_reverse_roller(self):
        start, peak, back = 2.*tau+.06, 2.*tau+.09, 2.*tau+.063
        self.profile(ROLLER, start)
        self.finish_input([turn(50, peak)], "PUSH")
        self.frame(0, peak)
        self.publish(peak)

        # A new face traversal can start at any vertex of the same CCW ring.
        # It must preserve the motion, revolution count and rolling reference.
        fresh = ProfileCommitTests()
        self.addCleanup(fresh.doCleanups)
        fresh.setUp()
        fresh.profile(ROLLER, source=self.drawing, vertices=self.vertices[7:]+self.vertices[:7])
        self.assertAlmostEqual(fresh.original_angle, peak)
        fresh.finish_input([turn(50, back)], "RETURN")
        fresh.frame(0, back)
        self.assertAlmostEqual(fresh.detail("spin"), self.reference(back)[6])
        fresh.publish(back)

    def finish_lift(self):
        self.profile(FLAT, .24)
        self.finish_input([turn(50, .268)], "PUSH")
        self.frame(0, .268)

    def test_one_prism_vertex_changed_with_identical_extents_stops_commit(self):
        self.finish_lift()
        original = self.prisms[PATHS[0]]
        changed = original.copy()
        changed[5] = [v*.9999 for v in original[5]]
        for i in (0, 1):
            for bound in (min, max):
                self.assertEqual(bound(p[i] for p in original[3:]), bound(p[i] for p in changed[3:]))
        self.prisms[PATHS[0]] = changed
        with self.assertRaisesRegex(ValueError, "CAM_SOURCE_CHANGED"):
            self.call("c3d-pv-commit")
        self.read_prism.assert_called_with(PATHS[0])
        self.assertEqual(self.ops, [])

    def test_commit_rejects_changed_contact_normal_after_successful_preview(self):
        self.finish_lift()

        def invalid_normal(*args):
            row = track(*args)
            row[5] = 0.
            return row

        self.track.reset_mock()
        self.track.side_effect = invalid_normal
        with self.assertRaisesRegex(ValueError, "CAM_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.track.assert_called()
        self.assertEqual(self.ops, [])

    def test_identical_display_cannot_authorize_an_extra_turn(self):
        self.finish_lift()
        angle, _ = self.coordinates(self.proposed)
        q = self.call("c3d-g6-coordinate-write", self.refs[0], angle+tau, self.get(self.proposed, "coordinates"))
        bad = self.put(self.proposed, "coordinates", q)
        self.assertEqual(self.call("c3d-g6-motion-check", bad), TRUE)
        self.assertEqual(self.get(bad, "poses"), self.g["*ci-accepted*"][1])
        self.g["*c3d-pv-last*"] = bad
        with self.assertRaisesRegex(ValueError, "CAM_COMMIT_MISMATCH"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [])

    def test_second_entity_write_failure_rolls_back_both_coordinates(self):
        self.finish_lift()
        self.fault = "second"
        with self.assertRaisesRegex(ValueError, "SECOND_BLOCK_WRITE"):
            self.call("c3d-pv-commit")
        self.assertEqual(self.ops, [("STEP", "begin"), ("STEP", "apply"), ("STEP", "rollback")])
        self.assertEqual(self.drawing, self.before)
