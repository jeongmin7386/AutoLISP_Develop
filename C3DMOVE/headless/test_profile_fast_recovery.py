"""R19C publication, rollback, BLOCK and recovery guards in the assembled core.

The drawing is a double. The publisher, frame capture, guard, envelope CAS,
open-group readback, rollback, BLOCK and capsule code are the shipped Lisp.
The inherited R19B publisher tests also run against the R19C core.
"""
from unittest.mock import Mock, patch

import test_perf_io as io
from lisp import Sym, TRUE
from test_collision import record
from test_profile_fast import fast_core


class FastPublishTests(io.PerfIOTests):
    def setUp(self):
        with patch.object(io, "perf_core", fast_core):
            super().setUp()

    def single(self, *, serial=3, opened=None, operation="PROFILE_COMMIT"):
        """Turn the FINISH publisher double into one closed PROFILE frame."""
        self.publisher("FINISH", TRUE)
        context = dict((key, value) for key, value in (self.pair(row) for row in self.g["*c3d-g6b-context*"]))
        source = context["start"]
        self.source = source
        self.target = record(serial=serial, poses=[io.cons("A", [3., 4., 5.])],
                             coordinates=[.7, 11.], open=opened)
        self.frame = record(operation=operation, start=source, last=source, next=self.target)
        self.events = []
        replace = self.write.side_effect

        def write(*args):
            self.events.append("write")
            return replace(*args)

        def close():
            self.events.append(("close", self.g.get("*r19c-closing*")))
            return TRUE

        self.write.side_effect = write
        self.closed.side_effect = close
        # The record decodes to NEXT once the ledger has been replaced.
        self.saved = self.ledger_value(serial=serial)
        self.ledger_record = Mock(side_effect=lambda _: self.saved if self.write.called else source)
        self.g.update({
            "c3d-g6b-record": self.ledger_record, "c3d-r19-active": lambda: TRUE,
            "*r19c-single*": TRUE, "*r19c-closing*": None,
            "*c3d-g6b-context*": record(**{**context, "frame": self.frame}),
        })
        # The double supplies the source model/binding of the snapshot builder.
        self.g["c3d-g6n-snapshot"] = lambda rec, poses, opened_: record(
            serial=self.get(rec, "serial"), poses=poses,
            coordinates=self.get(rec, "coordinates"), open=opened_)

    @staticmethod
    def ledger_value(*, serial=3, coordinates=None):
        return record(serial=serial, handles=[io.cons("A", "34")],
                      poses=[io.cons("A", [3., 4., 5.])], coordinates=coordinates or [.7, 11.])

    @staticmethod
    def pair(row):
        return (str(row.car).lower(), row.cdr) if hasattr(row, "car") else (str(row[0]).lower(), row[1:] or None)

    def get(self, value, key):
        return self.call("c3d-get", Sym(key), value)

    def publish(self):
        return self.call("c3d-g6b-publish", self.frame)

    def test_single_publication_is_proven_while_open_and_then_closed(self):
        self.single()
        self.assertEqual(self.publish(), TRUE)
        self.assertEqual(self.events, ["write", ("close", TRUE)])
        self.write.assert_called_once()
        self.closed.assert_called_once()
        # The open-group proof reuses SYNC's final guard: no extra CAD read.
        self.assertEqual((self.all_bodies.call_count, self.read.call_count), (4, 8))
        self.assertEqual(self.get(self.g["*c3d-g6b-context*"], "last"), self.target)

    def test_open_readback_mismatch_never_closes_as_success(self):
        for field, value in (("serial", 1), ("coordinates", [.7, 11.5])):
            with self.subTest(field=field):
                self.single()
                self.saved = self.ledger_value(**{field: value})
                with self.assertRaisesRegex(ValueError, "PROFILE_OPEN_READBACK_MISMATCH"):
                    self.publish()
                self.closed.assert_not_called()
                self.assertIsNone(self.g["*r19c-closing*"])
        self.single()
        replace = self.write.side_effect

        def moved(*args):
            result = replace(*args)
            self.bodies[0] = record(id="A", handle="34", raw=[io.cons(8, "CAM")],
                                    definition=["3DSOLID", "X"*255], pose=[3., 4., 6.])
            return result

        self.write.side_effect = moved
        with self.assertRaisesRegex(ValueError, "PROFILE_OPEN_READBACK_MISMATCH"):
            self.publish()
        self.closed.assert_not_called()

    def test_capture_admits_only_the_bound_closed_frame(self):
        for label, change in (
                ("unbound", lambda: self.g.update({"*r19c-single*": None})),
                ("circle", lambda: self.g.update({"c3d-r19-active": lambda: None}))):
            with self.subTest(label=label):
                self.single()
                change()
                with self.assertRaisesRegex(ValueError, "NATIVE_FRAME_CHANGED"):
                    self.publish()
                self.write.assert_not_called()
        for label, options in (("one-serial", dict(serial=2)), ("open-next", dict(opened=TRUE)),
                               ("unknown", dict(operation="PROFILE_OTHER"))):
            with self.subTest(label=label):
                self.single(**options)
                with self.assertRaisesRegex(ValueError, "NATIVE_FRAME_CHANGED"):
                    self.publish()
                self.write.assert_not_called()

    def rollback(self, *, opened, read=None, closing=None, operation="PROFILE_COMMIT"):
        source = record(serial=1, open=None, coordinates=[.5, 10.], poses=["source"])
        frame = record(operation=operation, start=source, last=source,
                       next=record(serial=3, open=None))
        self.apply, self.store, self.sync = (Mock(return_value=TRUE) for _ in range(3))
        self.close = Mock(side_effect=lambda: self.closing_seen.append(self.g.get("*r19c-closing*")) or TRUE)
        self.closing_seen = []
        self.g.update({
            "c3d-g6b-guard": lambda: TRUE, "c3d-g6b-apply-poses": self.apply,
            "c3d-g6b-ledger-target": lambda s: s, "c3d-g6b-pack": lambda r: ["payload"],
            "c3d-g6b-store-write": self.store, "c3d-g6b-sync-publish": self.sync,
            "c3d-g6b-close-undo": self.close,
            "c3d-g6b-read-core": lambda: source if read is None else read,
            "c3d-g6-motion-snapshot-equal-p": lambda a, b: TRUE if a == b else None,
            "*r19c-closing*": closing,
            "*c3d-g6b-context*": record(raw=["raw"], start=source, frame=frame,
                                        last=source, open=opened),
        })
        return lambda: self.call("c3d-g6b-rollback", frame)

    def writes(self):
        return [mock.call_count for mock in (self.apply, self.store, self.sync, self.close)]

    def test_rollback_restores_only_inside_the_owned_open_group(self):
        self.assertEqual(self.rollback(opened=TRUE)(), TRUE)
        self.assertEqual(self.writes(), [1, 1, 1, 1])
        # Set before the close call: a failed close must not allow more writes.
        self.assertEqual(self.closing_seen, [TRUE])

    def test_rollback_before_begin_writes_nothing_after_fresh_read(self):
        self.assertEqual(self.rollback(opened=None)(), TRUE)
        self.assertEqual(self.writes(), [0, 0, 0, 0])
        self.assertIsNone(self.get(self.g["*c3d-g6b-context*"], "frame"))

    def test_lost_group_with_changed_drawing_is_not_written(self):
        changed = record(serial=3, open=None, coordinates=[.7, 11.], poses=["next"])
        with self.assertRaisesRegex(ValueError, "NATIVE_ROLLBACK_GROUP_LOST"):
            self.rollback(opened=None, read=changed)()
        self.assertEqual(self.writes(), [0, 0, 0, 0])

    def test_no_rollback_after_a_close_attempt(self):
        with self.assertRaisesRegex(ValueError, "PROFILE_ROLLBACK_AFTER_CLOSE"):
            self.rollback(opened=TRUE, closing=TRUE)()
        self.assertEqual(self.writes(), [0, 0, 0, 0])

    def block_marker(self, *, opened=TRUE, undoctl=13, single=TRUE, closing=None):
        store = Mock(return_value=TRUE)
        self.g.update({
            "getvar": lambda _: undoctl, "*r19c-single*": single, "*r19c-closing*": closing,
            "c3d-g6b-environment": lambda: ["doc"], "c3d-g6b-raw": lambda: ["raw"],
            "c3d-g6b-record": lambda _: record(serial=1), "c3d-g6b-pack": lambda r: ["payload"],
            "c3d-g6b-store-write": store,
            "*c3d-g6b-context*": record(env=["doc"], raw=["raw"], open=opened, blocked=None),
        })
        self.assertEqual(self.call("c3d-g6b-block"), TRUE)
        self.assertEqual(self.get(self.g["*c3d-g6b-context*"], "blocked"), TRUE)
        return store.call_count

    def test_block_marker_is_persisted_only_inside_the_owned_group(self):
        self.assertEqual(self.block_marker(), 1)
        self.assertEqual(self.block_marker(opened=None), 0)
        self.assertEqual(self.block_marker(undoctl=5), 0)
        self.assertEqual(self.block_marker(closing=TRUE), 0)
        # STEP, FINISH and CANCEL keep the earlier persistent marker behavior.
        self.assertEqual(self.block_marker(opened=None, single=None), 1)

    def capsule(self, operation, *, serial, opened):
        start = record(model="m", binding="b", serial=4, open=None)
        target = record(model="m", binding="b", serial=serial, open=opened)
        frame = record(start=start, last=start, next=target, operation=operation)
        self.g.update({
            "*c3d-brr-active*": TRUE, "*c3d-brr-frame*": frame,
            "*c3d-g6b-context*": record(blocked=TRUE, frame=frame, start=start, last=start, recovery=None),
            "c3d-g6-motion-check": lambda _: TRUE, "c3d-g6-motion-state-p": lambda _: TRUE,
            "c3d-g6-motion-snapshot-equal-p": lambda a, b: TRUE if a == b else None,
            "c3d-g6af-refs": lambda _: ["driver"],
        })
        return self.call("c3d-brr-capsule")

    def test_explicit_recovery_accepts_the_two_owned_shapes_only(self):
        for operation, serial, opened in (("PROFILE_COMMIT", 6, None), ("STEP", 5, TRUE)):
            final = self.capsule(operation, serial=serial, opened=opened)
            self.assertEqual((self.get(final, "serial"), self.get(final, "open")), (serial, None))
        for operation, serial, opened in (("PROFILE_COMMIT", 5, None), ("PROFILE_COMMIT", 6, TRUE),
                                          ("STEP", 6, TRUE), ("STEP", 5, None), ("FINISH", 5, None)):
            with self.subTest(operation=operation, serial=serial, opened=opened):
                with self.assertRaisesRegex(ValueError, "BIND_BLOCKED_RECOVERY_CAPSULE"):
                    self.capsule(operation, serial=serial, opened=opened)

    def test_preview_means_add_only_measured_attempts(self):
        self.g.update({"*r19c-tally*": [0, 0., 0., 0., 0.], "*r19c-show-ms*": 0.})
        self.assertIsNone(self.call("c3d-r19c-means"))
        for plan, show in ((10., 4.), (20., None)):
            self.call("c3d-r19c-tally", record(**{
                "plan-ms": plan, "input-check-ms": 1., "final-check-ms": 2., "display-ms": show}))
        self.g["*r19c-show-ms*"] = 6.
        means = self.call("c3d-r19c-means")
        self.assertEqual([self.get(means, key) for key in (
            "mean-plan-ms", "mean-input-check-ms", "mean-final-check-ms",
            "mean-display-ms", "mean-show-ms")], [15., 1., 2., 2., 3.])
