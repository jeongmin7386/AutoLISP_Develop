"""Full drawing observations after the confirming click, R19B against R19C.

Both releases run their shipped c3d-g6b-io, frame capture, publisher and Undo
close. Only the CAD primitives below them are doubles, and every call of
c3d-g6b-guard stands for one complete re-read of ledger, bodies and blocks.
This counts reads; it is not a timing measurement.
"""
from operator import and_
from unittest.mock import patch

import test_profile_fast as fast
import test_profile_perf as perf
from lisp import TRUE, cons
from test_collision import record


class CommitReadCountTests(fast.SinglePublishTests):
    def observations(self):
        self.begin()
        self.g.pop("c3d-g6b-io")
        self.guards, self.bodies_at_close = 0, None
        undo = [False]

        def guard():
            self.guards += 1
            bodies = [record(id=row[0], pose=row[1:]) if isinstance(row, list)
                      else record(id=row.car, pose=row.cdr)
                      for row in self.get(self.drawing, "poses")]
            return record(record=self.drawing, bodies=bodies, **{"all-bodies": bodies})

        def apply(poses):
            guard()
            self.drawing = self.put(self.drawing, "poses", poses)
            return TRUE

        def target(snapshot):
            value = self.drawing
            for key in ("serial", "poses", "coordinates"):
                value = self.put(value, key, self.get(snapshot, key))
            return value

        def store(_before, value):
            self.drawing = self.put(value, "open", TRUE if undo[0] else None)
            return TRUE

        def begin_undo(_):
            undo[0] = True
            self.drawing = self.put(self.drawing, "open", TRUE)
            return cons(TRUE, None)

        def end_undo():
            undo[0] = False
            self.drawing = self.put(self.drawing, "open", None)
            return cons(TRUE, None)

        def getvar(key):
            if key == "MILLISECS":
                return self.clock
            if key == "UNDOCTL":
                return 9 if undo[0] else 1
            return "24.1" if key == "ACADVER" else 0

        def closed(token):
            self.guards = 0
            return ["CLOSED", token]

        self.close.side_effect = closed
        self.g.update({
            "logand": and_, "getvar": getvar, "c3d-g6b-guard": guard,
            "c3d-g6b-apply-poses": apply, "c3d-g6b-ledger-target": target,
            "c3d-g6b-store-write": store, "c3d-g6b-pack": lambda value: value,
            "c3d-r19b-io-pack": lambda value, _: value, "c3d-g6b-staged-sync": lambda *_: ["synced"],
            "c3d-owned-undo-command": begin_undo, "c3d-close-owned-undo": end_undo,
            "c3d-li-permit": lambda: [TRUE], "*c3d-sync*": None,
            "c3d-g6b-environment": lambda: record(sync=self.g["*c3d-sync*"]),
            "*c3d-g6b-context*": record(
                env=record(sync=None), bodies=self.get(self.g["*c3d-g6b-context*"], "bodies"),
                raw=["raw"], start=self.before, last=self.before, open=None, frame=None, blocked=None),
        })

        def ticks():
            yield self.rebase
            for index, angle in enumerate((.26, .28, .30)):
                self.permit = 0
                yield fast.turn(50 + 40*index, angle)
            yield ["CLICK", "tok", 250.]

        self.poll.side_effect = ticks()
        self.assertEqual(self.call("c3d-ik-events"), [TRUE])
        self.assertEqual(self.get(self.drawing, "serial"), self.get(self.before, "serial")+2)
        self.assertIsNone(self.get(self.drawing, "open"))
        self.assertAlmostEqual(self.coordinates(self.drawing)[0], .30)
        return self.guards

    def test_single_publication_reads_the_drawing_fifteen_times(self):
        self.assertEqual(self.observations(), 15)


class PreviousCommitReadCountTests(CommitReadCountTests):
    def setUp(self):
        # Same harness and doubles, with the assembled R19B core underneath.
        self.enterContext(patch.object(fast, "fast_core", perf.tests.perf_core))
        super().setUp()

    def test_step_then_finish_read_the_drawing_twenty_eight_times(self):
        self.assertEqual(self.observations(), 28)


def load_tests(loader, tests, pattern):
    """Only the two counting cases; the inherited drag cases run in their own module."""
    from unittest import TestSuite
    return TestSuite([
        CommitReadCountTests("test_single_publication_reads_the_drawing_fifteen_times"),
        PreviousCommitReadCountTests("test_step_then_finish_read_the_drawing_twenty_eight_times"),
    ])
