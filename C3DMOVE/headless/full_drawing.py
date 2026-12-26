"""Complete profile assembly on one drawing double, from C3DPROFILEPREP to CMOVE.

Nothing above the CAD primitives is replaced: registration, the typed Xrecord,
every guard, entity write, sync publication and Undo close are the shipped Lisp.
"""
from collections import Counter
from math import cos, sin
from unittest.mock import Mock

import test_profile_fast_regression as regression
import cells
from lisp import Sym, TRUE, cons
from profile_mock import prism, track, custom
from test_collision import record


class Ename(str):
    """The document entity name must have the ENAME type; it is never text."""


def sat_rows(count, width=88):
    """Unique text rows with the shape of 3DSOLID group 1 data."""
    return [cons(1, (f"{i:06d} " + "plane-surface $-1 -1 " * 12)[:width]) for i in range(count)]


class FullDrawing(regression.FastPreparationTests):
    cam_rows, follower_rows = 40, 12
    pick = [8., 0., 10.]

    def open_drawing(self, light=False, roller=False):
        self.counts = Counter()
        self.load(roller, light)
        self.points = custom(90 if light else 360)
        self.radius = 3. if roller else 0.
        self.height = 13. if roller else 10.
        self.solids = {"33": self.solid("33", sat_rows(self.cam_rows)),
                       "3A": self.solid("3A", sat_rows(self.follower_rows, 60))}
        self.env.entities["owner"] = [cons(0, "BLOCK_RECORD"), cons(2, "*Model_Space")]
        self.host.doc = Ename("doc")
        self.g.update({"type": lambda v: Sym("ename") if isinstance(v, Ename) else cells.ltype(v),
                       "vl-string->list": lambda s: list(map(ord, s)), "chr": chr})
        insert_rows = self.g["entget"]
        self.g["entget"] = lambda entity, *_: (
            self.solids[entity] if entity in self.solids else
            [cons(0, "BLOCK_RECORD"), cons(5, "1E")] if entity == "space" else
            self.dictionary() if entity == "nod" else
            None if entity == "none" else insert_rows(entity))
        self.g["tblsearch"] = lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, Ename(self.children[name]))]
        self.record_rows = lambda: None
        self.actions = self.use_typed_ledger("C3DPROFILEPREP")
        read_entity, read_dict = self.g["entget"], self.g["dictsearch"]
        # dictsearch hands back the one mutable row list of the typed ledger host.
        self.record_rows = lambda: read_dict("nod", "C3D_G6_LEGACY_V1")
        # The ledger keeps the document as a handle, never as a live entity name.
        self.g["c3d-g6q-entity"] = lambda value, decode: (
            (self.host.doc if value == "@1F" else value) if decode else
            ("@1F" if value == self.host.doc else value))
        self.g.pop("c3d-pd-block-tree")
        self.g.update({"*pd-nodes*": 0, "entnext": lambda _: None})

        def dispatch(command, fn):
            self.g["*c3d-ux-last*"] = self.call(fn) + [cons(Sym("command"), command), cons(Sym("doc"), self.host.doc)]

        self.g["c3d-ux-dispatch"] = dispatch
        text = self.invoke("C3DPROFILEPREP")
        self.assertIn("READY / WORLD PIN +Z, SLIDER +Y", text)
        self.assertEqual(self.actions, ["_END", "_BEGIN", "_END"])
        self.writes, self.edited = [], {}

        def entget(entity, apps=None):
            data = self.edited.get(str(entity)) or read_entity(entity)
            self.counts["entget"] += 1
            self.counts["entget-rows"] += len(data or ())
            return list(data) if data else None

        def dictsearch(nod, key):
            data = read_dict(nod, key)
            self.counts["dictsearch"] += 1
            self.counts["dictsearch-rows"] += len(data or ())
            return list(data) if data else None

        def modify(data):
            entity = next(r.cdr for r in data if not isinstance(r, list) and r.car == 5)
            self.assertTrue(self.host.vars["UNDOCTL"] & 8, "entity write outside the owned Undo group")
            self.assertIn(entity, ("34", "3B"))
            self.edited[entity] = list(data)
            self.writes.append(entity)
            return data

        for name in ("c3d-g6b-environment", "c3d-bi-available-p", "c3d-motion-block-reason",
                     "c3d-sync-base-reason", "c3d-sync-scene-reason"):
            self.g.pop(name, None)
        self.names.add(Sym("C3D_JOG_BLOCKTYPES_25"))
        self.g.update({
            "entget": entget, "dictsearch": dictsearch, "entmod": modify, "entupd": lambda e: e,
            "tblobjname": self.doc_name,
            "*c3d-m6f5-generation*": 7, "*c3d-sync-reactor*": "reactor",
            "*c3d-g6b-unpack-cache*": None, "*c3d-g6b-record-cache*": None, "*c3d-g6b-context*": None,
            "*c3d-ik-picked*": None, "*c3d-owned-undo*": None,
            "c3d_jog_blocktypes_25": lambda doc, handles: ["BLOCKTYPES", doc,
                *[x for h in handles for x in (h, "STATIC")]],
        })
        self.g["exit"] = self.abort
        self.native()
        self.g["*c3d-session*"] = cells.deep(self.g["*c3d-session*"])
        base = record(version=1, blocked=None, entries=None, **{"doc-token": self.host.doc})
        self.g["*c3d-sync*"] = self.call("c3d-g6b-staged-sync", self.call("c3d-g6b-all-bodies"), base)

    def abort(self):
        for name in ("*dc-error*", "*g6n-error*", "*pd-error*"):
            for frame in reversed(self.vm.frames):
                if frame.get(Sym(name)):
                    raise ValueError(frame[Sym(name)])
        raise ValueError("quit / exit abort")

    def dictionary(self):
        """The named-object dictionary lists its records; it holds no payload."""
        links = [(key, Ename("record")) for key in ("C3D_G6_LEGACY_V1",) if self.record_rows()]
        return [cons(-1, "nod"), cons(0, "DICTIONARY"), cons(5, "C"), cons(100, "AcDbDictionary"), cons(280, 0),
                *(row for key, name in links for row in (cons(3, key), cons(350, name)))]

    def solid(self, handle, text):
        """A 3DSOLID as ENTGET returns it, with its owner and one null pointer."""
        return [cons(-1, Ename(handle)), cons(0, "3DSOLID"), cons(330, Ename("space")), cons(5, handle),
                cons(100, "AcDbEntity"), cons(8, "0"), cons(100, "AcDbModelerGeometry"), cons(70, 1),
                *text, cons(100, "AcDb3dSolid"), cons(350, Ename("none"))]

    def doc_name(self, _kind, name):
        return self.host.doc

    def insert(self, handle):
        rows = self.g["entget"](handle)
        return (next(r[1:] for r in rows if isinstance(r, list) and r[0] == 10),
                next((r.cdr for r in rows if not isinstance(r, list) and r.car == 50), 0.))
    # -- native replies ---------------------------------------------------
    def pose(self):
        """Angle and follower height taken from the INSERT rows alone."""
        return self.insert("34")[1], self.insert("3B")[0][1]

    def scene(self):
        angle, y = self.pose()
        # The follower definition is drawn at its closed height.
        packet = prism(self.points, angle)
        xs, ys, _ = zip(*packet[3:])
        if self.radius:
            box = ["3B/3A", [-3., y-3., 0.], [3., y+3., 10.]]
        else:
            box = ["3B/3A", [-16., y, 0.], [16., y+4., 10.]]
        return ["OK", 2, box, ["3E", [-10., 25., 0.], [10., 27., 10.]],
                ["34/33", [min(xs), min(ys), 0.], [max(xs), max(ys), 10.]]]

    def native(self):
        self.packets, self.shown, self.closed = [], [], []
        self.g.update({
            "c3d_ci22_prism_13": lambda path: prism(self.points, self.pose()[0]) if path == "34/33" else "UNPROVEN",
            "c3d_ci22_track_13": track, "c3d_ci22_scan_13": self.scene,
            "c3d_ci22_prime_13": lambda ring, radius, origin: "TRACK:" + 32*"D",
            "c3d_ci22_sampleat_13": lambda key, angle: track(self.points, self.radius, angle),
            "c3d_jog_start_25": lambda: ["READY", "tok", 0., self.picked()],
            "c3d_jog_end_25": lambda token: self.closed.append(token) or ["CLOSED", token],
            "c3d_pv_begin_25": lambda token, rows: ["PREVIEW_READY", token, 0],
            "c3d_pv_show_25": lambda token, seq, mask, rows, *_: self.shown.append(rows) or ["PREVIEW_SHOWN", token, seq],
            "c3d_pv_confirm_25": lambda token, seq: ["PREVIEW_CONFIRMED", token, seq],
            "c3d_jog_check_25": lambda *args: ["VALID", "tok"],
            "c3d_ci22_info_13": lambda: ["C3D_COLLISION_13"],
            "c3d-m6c-view": lambda: ["view"], "strcase": lambda s, low=None: s.lower() if low else s.upper(),
        })
        self.install_com()

    def install_com(self):
        """vla-SetXRecordData replaces the complete payload of the one record."""
        def store(_object, codes, values):
            self.assertTrue(self.host.vars["UNDOCTL"] & 8, "ledger write outside the owned Undo group")
            rows = self.g["entget"]("record")
            head = [r for r in rows[:rows.index(cons(100, "AcDbXrecord"))+1]] + [cons(280, 1)]
            self.record_rows()[:] = head + [cons(c, v) for c, v in zip(codes, values, strict=True)]
            self.writes.append("record")

        self.g.update({
            "vlax-vbinteger": 2, "vlax-vbvariant": 12, "vlax-vbstring": 8, "vlax-vbdouble": 5, "vlax-vblong": 3,
            "vlax-make-safearray": lambda *_: [], "vlax-safearray-fill": lambda array, items: array.extend(items),
            "vlax-make-variant": lambda value, *_: value,
            "vlax-variant-type": lambda value: {int: 3, float: 5, str: 8}[type(value)], "vlax-ename->vla-object": lambda e: "vla",
            "vlax-release-object": lambda _: 1, "vla-setxrecorddata": store,
        })

    def picked(self):
        angle, _ = self.pose()
        return [8.*cos(angle), 8.*sin(angle), 10.]

    def drag(self, angles, end="CLICK", part="34"):
        """One CMOVE from selection to the closed Undo group."""
        self.shown.clear(); self.closed.clear(); self.writes.clear()
        start = self.picked()

        def ticks():
            yield ["REBASE", "tok", 10., start, 0]
            for i, angle in enumerate(angles):
                yield ["TICK", "tok", 50.+40.*i, [8.*cos(angle), 8.*sin(angle), 10.], 0]
            yield ["CLICK", "tok", 90.+40.*len(angles)] if end == "CLICK" else ["CANCEL", "USER_CANCELLED"]

        self.g["c3d_jog_poll_25"] = Mock(side_effect=ticks())
        self.g["entsel"] = lambda *_: [part, start]
        self.actions.clear()
        return self.call("c3d-ik-core")
