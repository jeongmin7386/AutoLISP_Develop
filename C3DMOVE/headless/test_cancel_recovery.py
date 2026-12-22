"""R2 preview cancellation uses a fresh, read-only proof against the same START."""
from operator import and_
from unittest import TestCase
from unittest.mock import Mock, call, patch

from lisp import Runtime, Sym, TRUE, cons
from support import orbit_core


def record(**values):
    return [cons(Sym(key), value) for key, value in values.items()]


class CancelRecoveryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vm = orbit_core()

    def field(self, key, data):
        return self.vm.call("c3d-get", Sym(key), data)

    def setUp(self):
        def catch(fn, args):
            try:
                return self.vm.call(fn, *(args or []))
            except ValueError as error:
                return error

        self.backend = Mock()
        self.g = self.vm.globals
        self.enterContext(patch.dict(self.g, {
            "c3d-g6b-io": self.backend, "getvar": {"UNDOCTL": 53}.get, "logand": and_,
            "vl-catch-all-apply": catch, "vl-catch-all-error-message": str,
            "vl-catch-all-error-p": lambda e: TRUE if isinstance(e, Exception) else None,
            "vl-symbol-name": str.upper, "strcase": str.upper, "substr": lambda s,i,n: s[i-1:i-1+n],
            "*sm-frames*": 5, "*sm-g6-ended*": None, "*sm-g6-blocked*": None,
            "*sm-g6-written*": None, "*c3d-pv-active*": TRUE, "*c3d-owned-undo*": None,
        }))
        poses = [["A", *self.vm.call("c3d-g6-world-pose")]]
        origin, axis = [0., 0., 0.], [1., 0., 0.]
        joint = self.vm.call("c3d-g6-joint-create", "J", 1, "SLIDER", "WORLD", "A",
                             poses, origin, axis, origin, axis)
        model = self.vm.call("c3d-g6-assembly-create", 1, poses, None, [self.field("JOINT", joint)], None)
        self.start = record(MODEL=self.field("MODEL", model), BINDING="test", SERIAL=1,
                            POSES=poses, COORDINATES=self.field("COORDINATES", model), OPEN=None)
        self.state = record(START=self.start, LAST=self.start)
        self.g.update({"*sm-g6-state*": self.state, "*c3d-g6b-context*": self.state})
        self.ok = cons(TRUE, self.start)
        self.interrupt = cons(None, "Function cancelled")

    def observe(self, replies, expected_reads):
        self.backend.reset_mock()
        self.backend.side_effect = replies
        result = self.vm.call("c3d-g6u-observe-unwritten", self.start)
        self.assertEqual(self.backend.call_args_list, [call(Sym("read"), None)] * expected_reads)
        return result

    def test_displayed_frames_recover_after_one_interrupted_read(self):
        self.backend.side_effect = [self.interrupt, self.ok]
        self.assertEqual(self.vm.call("c3d-g6u-end", TRUE), [TRUE])
        self.assertTrue(self.g["*sm-g6-ended*"])
        self.assertTrue(self.field("RETRIED", self.g["*c3d-g6u-zero-read*"]))
        self.assertEqual(self.backend.call_args_list, [call(Sym("read"), None)] * 2)
        self.assertEqual(self.g["*sm-g6-state*"], self.state)

    def test_retry_is_bounded_and_zero_frame_path_still_works(self):
        self.assertEqual(self.observe([self.ok], 1), [TRUE])
        self.assertEqual(self.observe([ValueError("Esc"), self.interrupt], 2), self.interrupt)
        self.assertEqual(self.observe([cons(None, "BLOCK_TYPES_READ_FAILED"), self.ok], 2), [TRUE])
        with patch.dict(self.g, {"*sm-frames*": 0, "*c3d-pv-active*": None}):
            self.assertEqual(self.observe([self.interrupt, self.ok], 2), [TRUE])

    def test_changed_source_or_invalid_read_stays_blocked(self):
        changed = cons(TRUE, self.vm.call("c3d-put", Sym("serial"), 2, self.start))
        for reply in (changed, cons(None, "BIND_OBJECT_CHANGED"), cons(None, "BIND_ENV_CHANGED"), None):
            self.assertIsNone(self.vm.call("car", self.observe([reply, self.ok], 1)))
        self.assertEqual(self.observe([self.interrupt, changed], 2), cons(None, "SOURCE_OR_READBACK_CHANGED"))

    def test_never_retry_with_input_undo_write_or_changed_snapshot(self):
        for key in ("*sm-g6-written*", "*sm-g6-blocked*", "*sm-g6-ended*", "*c3d-owned-undo*",
                    "*c3d-jm-token*", "*c3d-jm-pending-close*", "*c3d-pv-confirmed*"):
            with self.subTest(key=key), patch.dict(self.g, {key: TRUE}):
                self.assertEqual(self.observe([self.interrupt, self.ok], 1), self.interrupt)
        for key in ("open", "blocked", "frame", "start", "last"):
            ctx = self.vm.call("c3d-put", Sym(key), TRUE, self.state)
            with self.subTest(key=key), patch.dict(self.g, {"*c3d-g6b-context*": ctx}):
                self.assertEqual(self.observe([self.interrupt, self.ok], 1), self.interrupt)
        with patch.dict(self.g, {"getvar": {"UNDOCTL": 61}.get}):
            self.assertEqual(self.observe([self.interrupt, self.ok], 1), self.interrupt)

    def test_immediate_diagnostics_only_for_blocked_recovery(self):
        for status in ("NO_APPLY", "RECOVERY_BLOCKED"):
            lines = []
            result = record(STATUS=status, REASON="USER_CANCELLED", **{
                "GEOMETRY-RECOVERY": cons(None, "BIND_ENV_CHANGED"), "INPUT-CLEANUP": [TRUE]})
            with patch.dict(self.g, {
                "c3d-g6u-present-p": lambda: TRUE, "c3d-ik-core": lambda: result,
                "c3d-br-diagnostic": lambda: None, "*c3d-br-entry*": None,
                "tblobjname": lambda *_: "doc", "vl-princ-to-string": str,
                "princ": lambda s="": lines.append(s),
            }):
                self.vm.call("c3d-br-run", "CMOVE")
                self.assertEqual(self.field("STATUS", self.g["*c3d-ux-last*"]), status)
            text = "".join(lines)
            self.assertIn(status + " / USER_CANCELLED", text)
            for label in ("GEOMETRY-RECOVERY=", "BIND_ENV_CHANGED", "INPUT-CLEANUP=", "UNDOCTL=53"):
                self.assertEqual(label in text, status == "RECOVERY_BLOCKED")
