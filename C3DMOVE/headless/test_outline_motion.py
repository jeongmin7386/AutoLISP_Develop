"""R10A ABI 21 regression for contact, retreat, user cancellation and confirmation."""
from functools import lru_cache
from unittest import TestCase
from unittest.mock import patch

import support
import test_wedge_loop
import test_wedge_commit
from build_outline import render_outline, CORE
from lisp import Runtime
from test_arrow_loop import tick


@lru_cache(maxsize=1)
def outline_core():
    return Runtime(render_outline()[CORE])


class OutlineMotionTests(test_wedge_loop.WedgeFixture, TestCase):
    def setUp(self):
        with patch.object(support, 'wedge_core', outline_core):
            super().setUp()
        for fn in ('c3d_jog_poll', 'c3d_jog_check', 'c3d_pv_show', 'c3d_pv_confirm',
                   'c3d_pv_boundary', 'c3d_pv_alert'):
            self.g[fn + '_21'] = self.g.pop(fn + '_20')

    def test_lift_then_retreat_and_cancel_restores_both(self):
        self.sliders()
        with self.assertRaisesRegex(ValueError, "USER_CANCELLED"):
            self.events(tick(30, 0, 20.00001), tick(50, 0, 28.), tick(70, 0, 27.95885),
                        tick(90, 0, 27.8766039), ["CANCEL", "USER_CANCELLED"])
        self.accepted(3, "FREE", confirmed=False)
        self.assertEqual(self.detail("ratio"), 0.)
        self.assertEqual(self.detail("follow"), 0.)
        self.assertGreater(self.detail("push-frames"), 0)
        frames = [(rows[0][1], rows[1][2]) for *_, rows in self.draws]
        self.assertTrue(19.999 <= frames[0][0] < 20.)
        self.assertEqual(frames[0][1], frames[-1][1])
        self.assertAlmostEqual(self.detail("drive"), .0822461)
        self.assertEqual(self.get(self.g["*ci-check*"], "pairs"), 2)
        self.assertEqual(self.get(self.g["*ci-check*"], "status"), "PASS")

    test_orange_boundary_and_withdrawal = test_wedge_loop.WedgeLoopTests.test_wall_clips_both_and_marks_vertical_follower_then_retreats
    test_stale_marker_receipt = test_wedge_loop.WedgeLoopTests.test_stale_wall_receipt_does_not_replace_last_lift
    put = test_wedge_commit.WedgeCommitTests.put
    backend = test_wedge_commit.WedgeCommitTests.backend
    finish_input = test_wedge_commit.WedgeCommitTests.finish_input
    test_commit = test_wedge_commit.WedgeCommitTests.test_one_commit_publishes_both_directions_of_travel
    test_rollback = test_wedge_commit.WedgeCommitTests.test_failed_vertical_write_rolls_back_the_horizontal_insert
