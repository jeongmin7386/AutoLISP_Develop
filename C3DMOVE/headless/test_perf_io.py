"""R19B profile-only publication and fresh block traversal in the assembled core."""
from copy import deepcopy
from functools import lru_cache
from operator import and_
from unittest import TestCase
from unittest.mock import Mock, patch

import build_profile_perf as pkg
from lisp import Runtime, Sym, TRUE, cons, ltype
from test_collision import record


@lru_cache(maxsize=1)
def perf_core():
    return Runtime(pkg.render_profile_perf()[pkg.CORE])


class Ename(str):
    """Keep the portable code's ENAME path distinct from the handle string."""


def fail(reason):
    raise ValueError(reason)


class PerfIOTests(TestCase):
    def setUp(self):
        vm = perf_core()
        self.call, self.g = vm.call, vm.globals
        self.enterContext(patch.dict(self.g, {
            "type": lambda value: Sym("ename") if isinstance(value, Ename) else ltype(value),
            "vl-string->list": lambda s: list(map(ord, s)), "chr": chr, "vl-symbol-name": str.upper,
            "vl-string-search": lambda key, s: s.index(key) if key in s else None,
            "logand": and_, "substr": lambda s, i, n=None: s[i-1:][:n],
            "c3d-g6n-fail": fail, "c3d-pd-fail": fail, "*pd-nodes*": 0,
            "*r19b-io*": TRUE, "*c3d-g6b-unpack-cache*": None,
        }))

    def test_equal_ledger_checks_types_lengths_and_nested_rows(self):
        entity = Ename("motion")
        before = [cons(-1, entity), cons(330, "doc"), cons(90, 3), cons(40, 2.),
                  cons(1, "SAT"), cons(10, [1., 2., 3.])]
        probes = [(deepcopy(before), TRUE), (before, TRUE), (before[:-1], None),
                  (before + [cons(90, 2)], None), (None, None)]
        for i, bad in enumerate([cons(-1, Ename("other")), cons(330, "nod"), cons(90, 3.),
                                 cons(40., 2.), cons(1, "sAT"), cons(10, [1., 2, 3.])]):
            probes.append((before[:i] + [bad] + before[i+1:], None))
        for fast in (None, TRUE):
            self.g["*r19b-io*"] = fast
            for value, expected in probes:
                self.assertEqual(self.call("c3d-g6n-flat-equal-p", before, value), expected)
            improper = cons(90, 1)
            self.assertIsNone(self.call("c3d-g6n-flat-equal-p", improper, improper))

    def block(self):
        refs = {"ROOT": Ename("insert"), "INNER": Ename("solid")}
        self.tags = {"insert": [cons(0, "INSERT"), cons(2, "INNER"), cons(5, "22")],
                     "solid": [cons(0, "3DSOLID"), cons(5, "33"), cons(1, "SAT"),
                               cons(350, Ename("pointer"))]}
        self.xdata = [cons(-3, [["APP", cons(1000, "keep")]])]

        def read(entity, apps=None):
            if entity == "pointer":
                return [cons(5, "9A")]
            return [cons(-1, entity), *self.tags[entity],
                    *(self.xdata if apps == ["*"] and entity == "solid" else [])]

        self.read = self.g["entget"] = Mock(side_effect=read)
        self.g.update({"tblsearch": lambda _, name: [cons(2, name), cons(-2, refs[name])],
                       "entnext": lambda _: None})

    def tree(self):
        self.g["*pd-nodes*"] = 0
        return self.call("c3d-pd-block-tree", "ROOT", None)

    def test_nested_solid_reads_once_with_xdata_and_no_stale_definition(self):
        self.block()
        self.g["*r19b-io*"] = None
        legacy = self.tree()
        self.assertEqual(self.read.call_count, 7)  # 3 per entity and 1 soft pointer
        self.read.reset_mock()
        self.g["*r19b-io*"] = TRUE
        self.assertEqual(legacy, self.tree())
        self.assertEqual(self.g["*pd-nodes*"], 2)
        self.assertEqual([row.args for row in self.read.call_args_list],
                         [("insert", ["*"]), ("solid", ["*"]), ("pointer",)])
        self.assertIn("keep", str(legacy))
        self.xdata[0] = cons(-3, [["APP", cons(1000, "different")]])
        self.assertNotEqual(self.tree(), legacy)
        self.tags["insert"][1] = cons(2, "ROOT")
        with self.assertRaises(ValueError):
            self.tree()

    def test_guard_rejects_edited_solid_and_raw_ledger_on_next_capture(self):
        self.block()
        raw = [cons(90, 1)]
        self.g.update({
            "getvar": lambda _: 0, "c3d-g6b-environment": lambda: ["doc"],
            "c3d-g6b-raw": lambda: raw, "c3d-dxf-write-equal-p": lambda *_: TRUE,
            "c3d-g6b-record": lambda _: record(handles=[cons("A", "34")]),
            "c3d-g6b-all-bodies": lambda: [record(id="A", entity="34", definition=self.tree())],
        })
        self.g["*c3d-g6b-context*"] = record(env=["doc"], raw=deepcopy(raw),
                                             bodies=self.call("c3d-g6b-all-bodies"))
        self.assertTrue(self.call("c3d-g6b-guard"))
        self.tags["solid"][2] = cons(1, "other SAT")
        with self.assertRaisesRegex(ValueError, "BIND_OBJECT_CHANGED"):
            self.call("c3d-g6b-guard")
        raw[0] = cons(90, 1.)
        with self.assertRaisesRegex(ValueError, "BIND_LEDGER_CHANGED"):
            self.call("c3d-g6b-guard")

    def ledger(self, count):
        # A compact existing ledger tests the real typed encoder and decoder.
        old = ["C3D_G6_LEGACY_V1", record(serial=1), None, None, 4, None, None,
               ["C3D_G6_MATES_V1", None], ["C3D_G6_DETACH_STACK_V1", [["stack", 17]]],
               ["C3D_G6_SESSION_V1", ["old"]]][:count]
        self.raw = [cons(100, "AcDbXrecord"), cons(280, 1), *self.call("c3d-g6n-pack", old)]
        self.read = Mock(side_effect=lambda: deepcopy(self.raw))
        self.bodies = [record(id="A", handle="34", raw=[cons(8, "CAM")],
                              definition=["3DSOLID", "X"*255], pose=[3., 4., 5.])]
        self.all_bodies = Mock(return_value=self.bodies)
        self.capture = record(**{"all-bodies": self.bodies})
        self.g.update({
            "c3d-g6b-raw": self.read, "c3d-g6b-all-bodies": self.all_bodies,
            "*c3d-g6b-context*": record(raw=deepcopy(self.raw)), "*c3d-session*": record(db=None),
            "getvar": lambda _: 4, "c3d-m6f4-tolerances": lambda: [1.e-7, 1.e-9],
            "c3d-g6q-session": lambda *_: ["current"], "tblobjname": lambda *_: "doc",
            "dictsearch": lambda *_: None, "namedobjdict": lambda: "nod",
        })

    def test_repack_of_all_four_envelopes_matches_and_reduces_reads(self):
        for fields in range(7, 11):
            with self.subTest(fields=fields):
                self.ledger(fields)
                target = record(serial=2, coordinates=[.3, 10.5])
                self.g["*r19b-io*"] = None
                expected = self.call("c3d-g6b-pack", target)
                self.assertEqual((self.all_bodies.call_count, self.read.call_count), (1, 3))
                self.all_bodies.reset_mock()
                self.read.reset_mock()
                self.g["*r19b-io*"] = TRUE
                payload = self.call("c3d-r19b-io-pack", target, self.capture)
                self.assertEqual((self.all_bodies.call_count, self.read.call_count), (0, 1))
                self.assertEqual(payload, expected)
                self.assertEqual(len(self.call("c3d-g6n-unpack", payload)), fields)
                self.raw[-1] = cons(90, -1)
                with self.assertRaisesRegex(ValueError, "BIND_LEDGER_CHANGED"):
                    self.call("c3d-r19b-io-pack", target, self.capture)

    def publisher(self, operation, fast):
        """Keep the real frame capture, guard, envelope, CAS and sync publisher."""
        self.ledger(10)
        self.raw.insert(0, cons(-1, "xrecord"))
        session = record(serial=1, handles=[cons("A", "34")],
                         poses=[cons("A", [3., 4., 5.])], coordinates=[.5, 10.])
        target = record(serial=2, poses=[cons("A", [3., 4., 5.])], coordinates=[.5, 10.],
                        open=TRUE if operation == "STEP" else None)
        self.frame = record(operation=operation, start=session, last=session, next=target)
        self.closed = Mock(return_value=TRUE)

        def replace(entity, codes, values):
            self.assertEqual(entity, "xrecord")
            self.raw[3:] = [cons(code, value) for code, value in zip(codes, values, strict=True)]
            return TRUE

        self.write = Mock(side_effect=replace)
        self.g.update({
            "*r19b-io*": fast, "*c3d-sync*": None,
            "*c3d-g6b-context*": record(raw=deepcopy(self.raw), env=record(sync=None),
                                        bodies=self.bodies, open=TRUE, frame=self.frame,
                                        start=session, last=session),
            "c3d-g6b-environment": lambda: record(sync=self.g["*c3d-sync*"]),
            "c3d-g6b-record": lambda _: session, "c3d-dxf-write-equal-p": lambda *_: TRUE,
            "getvar": {"INSUNITS": 4, "UNDOCTL": 61}.get, "c3d-g6-motion-check": lambda _: TRUE,
            "c3d-g6-motion-snapshot-equal-p": lambda a, b: TRUE if a == b else None,
            "c3d-g6-motion-poses-equal-p": lambda a, b: TRUE if a == b else None,
            "vl-catch-all-apply": lambda fn, args: self.call(fn, *(args or [])),
            "vl-catch-all-error-p": lambda _: None,
            "vlax-vbinteger": 2, "vlax-vbvariant": 12, "vlax-vblong": 3,
            "vlax-vbstring": 8, "vlax-vbdouble": 5, "vlax-make-safearray": lambda *_: [],
            "vlax-safearray-fill": lambda dest, src: dest.extend(src),
            "vlax-make-variant": lambda v, *_: v, "vlax-ename->vla-object": lambda e: e,
            "vlax-variant-type": lambda v: {int: 3, float: 5, str: 8}[type(v)],
            "vla-setxrecorddata": self.write, "vlax-release-object": lambda _: 0,
            "c3d-g6b-staged-sync": lambda *_: ["synced"], "c3d-g6b-close-undo": self.closed,
        })

    def test_step_and_finish_keep_both_compare_and_swaps_and_publish_once(self):
        for operation in ("STEP", "FINISH"):
            outputs = []
            for fast in (None, TRUE):
                with self.subTest(operation=operation, fast=fast):
                    self.publisher(operation, fast)
                    self.assertEqual(self.call("c3d-g6b-publish", self.frame), TRUE)
                    self.write.assert_called_once()
                    self.assertEqual(self.closed.call_count, int(operation == "FINISH"))
                    self.assertEqual(self.g["*c3d-sync*"], ["synced"])
                    self.assertEqual(self.all_bodies.call_count, 4 if fast else 5)
                    self.assertEqual(self.read.call_count, 8 if fast else 10)
                    outputs.append(self.raw)
            self.assertEqual(*outputs)

    def test_late_ledger_change_prevents_step_and_finish_write(self):
        for op in ("STEP", "FINISH"):
            self.publisher(op, TRUE)

            def late_change(name):
                self.raw[-1] = cons(90, 99)
                return name

            self.g["vlax-ename->vla-object"] = late_change
            with self.assertRaisesRegex(ValueError, "STORE_CAS_CHANGED"):
                self.call("c3d-g6b-publish", self.frame)
            self.write.assert_not_called()
            self.closed.assert_not_called()
            self.assertIsNone(self.g["*c3d-sync*"])
