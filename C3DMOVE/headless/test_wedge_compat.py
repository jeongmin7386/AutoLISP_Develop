"""Exercise the R10 dispatcher, including the two older parallel contact paths."""
from unittest import TestCase
from unittest.mock import Mock, patch

import support
import test_chain_loop
import test_push_loop
from lisp import TRUE, Sym
from test_arrow_loop import tick
from test_wedge_loop import WedgeFixture, PATHS


class ParallelFixture:
    def setUp(self):
        with patch.object(support, "chain_core", support.wedge_core):
            test_chain_loop.ChainFixture.setUp(self)
        for key in ("c3d_jog_poll", "c3d_jog_check", "c3d_pv_show", "c3d_pv_confirm",
                    "c3d_pv_boundary", "c3d_pv_alert"):
            self.g[key + "_20"] = self.g.pop(key + "_19")
        self.ramp = Mock(side_effect=AssertionError("Parallel bodies need no slope probe"))
        self.g.update({"c3d_ci22_box_7": self.g.pop("c3d_ci22_box_6"),
                       "c3d_ci22_ramp_7": self.ramp})

    def dispatch(self):
        self.box.reset_mock()
        self.call("c3d-r10-start")
        self.assertIsNone(self.g["*r10-wedge*"])
        self.ramp.assert_not_called()


class ParallelChain(ParallelFixture, test_chain_loop.ChainFixture, TestCase):
    def test_three_sliders_stop_at_the_original_wall(self):
        self.sliders()
        self.dispatch()
        self.assertEqual(self.box.call_count, 3)
        self.events(tick(30, 0, 38.), ["CLICK", "tok", 50.])
        self.accepted(1, "STOP")
        self.assertEqual(self.detail("max-moving"), 3)
        x = self.draws[0][3][0][1]
        self.assertTrue(29.999 <= x < 30.)
        self.frame(0, 0, [x, x+10., x+20.])
        self.assertEqual(self.boundary.call_args.args[4:7], ("BOUND_HOLD", "40/39", "42"))


class ParallelPair(ParallelFixture, test_chain_loop.ChainFixture, TestCase):
    frame = test_push_loop.PushLoopTests.frame

    def test_two_sliders_use_original_contact_law(self):
        self.box.side_effect = dict.fromkeys(PATHS, "BOX").__getitem__
        test_push_loop.PushLoopTests.sliders(self, 19.95, 29.95)
        self.dispatch()
        self.assertEqual(self.box.call_count, 2)
        self.events(tick(30, 0, 20.1), ["CLICK", "tok", 50.])
        test_push_loop.PushLoopTests.wall_stop(self, 0)
        test_push_loop.PushLoopTests.accepted(self, 1, "STOP")


class ProofScope(WedgeFixture, TestCase):
    def test_proof_bound_to_exact_paths_phase_and_clearance(self):
        self.sliders()
        a, b, walls = self.g["*r10-wedge*"]
        a, b, wall = [self.call("c3d-put", Sym("moving"), TRUE, row) for row in (a, b, walls[0])]
        def check(x, y, margin=0., phase="PREVIEW"):
            return self.call("c3d-r10-verify-pair", x, y, margin, phase)
        self.assertIsNone(check(a, b))
        self.g["*r10-verified*"] = ["PREVIEW", 0., [self.call("c3d-r9-key", row) for row in (a, b)]]
        self.assertTrue(check(a, b))
        self.assertTrue(check(b, a))
        self.assertIsNone(check(a, wall))
        self.assertIsNone(check(self.call("c3d-put", Sym("path"), ["36", "39"], a), b))
        self.assertIsNone(check(a, b, 1.))
        self.assertIsNone(check(a, b, phase="COMMIT"))
        self.assertIsNone(check(a, self.call("c3d-put", Sym("moving"), None, b)))

    def test_exact_contact_does_not_accumulate_artificial_gap(self):
        self.sliders()
        self.events(tick(30, 0, 10.), tick(50, 0, 12.), tick(70, 0, 16.), ["CLICK", "tok", 90.])
        self.assertEqual([(rows[0][1], rows[1][2]) for *_, rows in self.draws],
                         [(10., 10.), (12., 11.), (16., 13.)])
        self.assertIsNone(self.detail("roundoff-backoff"))

    def test_plane_lost_or_reversed_cannot_enable_wedge(self):
        self.sliders()
        for invalid in (None, "UNPROVEN", self.faces[PATHS[0]]):
            self.faces[PATHS[1]] = invalid
            self.call("c3d-r10-start")
            self.assertIsNone(self.g["*r10-wedge*"])
            self.assertEqual(self.detail("status"), "UNSUPPORTED")
