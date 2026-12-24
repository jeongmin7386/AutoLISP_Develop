"""Complete drawings of the other mechanisms, from C3D...PREP to the CMOVE command.

As in full_drawing.py nothing above the CAD primitives is replaced. Handles and
start positions are those of the saved example DXF files. Every shape reply is
computed from the INSERT rows, so each read sees what was written before it.
"""
from collections import Counter
from math import cos, hypot, sin, sqrt
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import build_profile_cancel
import build_profile_every
import build_spring
import cells
import test_branch_prep
import test_cam_prep
import test_chain_prep
import test_lever_prep
import test_merge_prep
import test_mixed_prep
import test_push_prep
import test_relay_prep
import test_rotary_prep
import test_spring_prep
import test_wedge_prep
from full_drawing import Ename, FullDrawing, sat_rows
from lisp import Sym, TRUE, cons
from oncancel import cancel_core
from onevery import every_core
from test_collision import record
from test_profile_quick import exact

OLD = SimpleNamespace(release=build_profile_cancel, core=staticmethod(cancel_core))
NEW = SimpleNamespace(release=build_profile_every, core=staticmethod(every_core))
HOST = ("PRODUCT", "JOG_FUNCTIONS", "COLLISION_FUNCTIONS")


class Box:
    """An upright block between two corners, given from its insertion point."""
    kind = "BOX"

    def __init__(self, width, height, face=None):
        self.width, self.height, self.face = width, height, face
        if face:
            self.kind = "RAMP"

    def bounds(self, at, _angle):
        return [list(at), [at[0]+self.width, at[1]+self.height, 10.]]

    def ramp(self, at):
        normal, x, y = self.face
        return ["RAMP", normal, [at[0]+x, at[1]+y, 0.]]


class Arm:
    """A lever from 2 mm behind its PIN to its tip, 4 mm wide."""
    kind = "ARM"

    def __init__(self, tip):
        self.tip = tip

    def bounds(self, at, angle):
        c, s = cos(angle), sin(angle)
        xs, ys = zip(*((x*c-y*s, x*s+y*c) for x in (-2., self.tip) for y in (-2., 2.)))
        return [[at[0]+min(xs), at[1]+min(ys), 0.], [at[0]+max(xs), at[1]+max(ys), 10.]]


class Mechanism(TestCase):
    """Mix with the registration case of one example. PLAY runs under shared cells."""
    generation = NEW
    command, ready = None, "READY /"
    shapes, walls = {}, {}
    driver, grip, axis = "34", (0., 100.), (1., 0.)     # A distant grip allows long strokes per sample.
    steps = ()                                          # Travels or angles of one confirmed drag.
    text_rows = 4
    play = None
    solid, dictionary, abort = FullDrawing.solid, FullDrawing.dictionary, FullDrawing.abort
    doc_name, insert, install_com = FullDrawing.doc_name, FullDrawing.insert, FullDrawing.install_com

    def setUp(self):
        example = next(base for base in type(self).__mro__ if base.__module__.endswith("_prep"))
        module, core = __import__(example.__module__), self.generation.core
        core()      # Assembled before any name of a release changes.
        names = {name: getattr(self.generation.release, name) for name in HOST}
        self.vm = core()
        self.loaded = {k: v for k, v in self.vm.globals.items() if self.variable(k)}
        with patch.multiple(module, **{k: core for k in vars(module) if k.endswith("_core")},
                            **{k: v for k, v in names.items() if hasattr(module, k)}), \
                patch.multiple(test_push_prep, **names), \
                patch.object(test_spring_prep, "release", SimpleNamespace(
                    **names, JOG_INFO=self.generation.release.JOG_INFO,
                    EXAMPLE=build_spring.EXAMPLE, ROLLER=build_spring.ROLLER)):
            example.setUp(self)
        for key in [k for k in self.g if isinstance(k, str) and k.startswith(("c3d_ci22_", "c3d_jog_", "c3d_pv_"))]:
            name = key.rpartition("_")[0] + ("_13" if key.startswith("c3d_ci22_") else "_25")
            if name != key:
                self.g[name] = self.g.pop(key)
        self.host.info.return_value = list(self.generation.release.JOG_INFO)
        exports = {Sym(x) for x in self.generation.release.JOG_FUNCTIONS | self.generation.release.COLLISION_FUNCTIONS}
        self.g["c3d-jb-symbol-type"] = lambda name: Sym("exrxsubr") if name in exports else None

    def runTest(self):
        with cells.shared():
            self.output = self.play(self)

    # -- the drawing ------------------------------------------------------
    def load_model(self):
        """Fixtures that read their DXF in setUp have the children already."""

    def prepare(self):
        self.call("c:" + self.command.lower())
        self.assertIn(self.ready, "".join(self.host.output))

    def open_drawing(self):
        self.counts = Counter()
        self.load_model()
        entities = getattr(self, "env", self).entities
        self.blocks = [path.split("/")[0] for path in self.shapes]
        self.solids = {h: self.solid(h, sat_rows(self.text_rows+3*i)) for i, h in enumerate(self.children.values())}
        entities["owner"] = [cons(0, "BLOCK_RECORD"), cons(2, "*Model_Space")]
        self.host.doc = Ename("doc")
        self.g.update({"type": lambda v: Sym("ename") if isinstance(v, Ename) else cells.ltype(v),
                       "vl-string->list": lambda s: list(map(ord, s)), "chr": chr})
        inserts = self.g["entget"]
        self.g["entget"] = lambda entity, *_: (
            self.solids[entity] if entity in self.solids else
            [cons(0, "BLOCK_RECORD"), cons(5, "1E")] if entity == "space" else
            self.dictionary() if entity == "nod" else
            None if entity == "none" else inserts(entity))
        self.g["tblsearch"] = lambda _, name: [cons(10, [0., 0., 0.]), cons(-2, Ename(self.children[name]))]
        self.record_rows = lambda: None
        self.actions = test_rotary_prep.RotaryPrepTests.use_typed_ledger(self, self.command)
        read_entity, read_dict = self.g["entget"], self.g["dictsearch"]
        self.record_rows = lambda: read_dict("nod", "C3D_G6_LEGACY_V1")
        self.g["c3d-g6q-entity"] = lambda value, decode: (
            (self.host.doc if value == "@1F" else value) if decode else
            ("@1F" if value == self.host.doc else value))
        self.g.pop("c3d-pd-block-tree")

        def dispatch(command, fn):
            self.g["*c3d-ux-last*"] = self.call(fn) + [cons(Sym("command"), command), cons(Sym("doc"), self.host.doc)]

        self.g.update({"*pd-nodes*": 0, "entnext": lambda _: None, "c3d-ux-dispatch": dispatch})
        self.host.output.clear()
        self.prepare()
        self.writes, self.edited, self.shown, self.closed, self.seen = [], {}, [], [], []
        self.edit = self.after = self.changed = None

        def entget(entity, apps=None):
            data = self.edited.get(str(entity)) or read_entity(entity)
            return self.view(str(entity), list(data)) if data else None

        def dictsearch(nod, key):
            data = read_dict(nod, key)
            return self.view("record", list(data)) if data else None

        def modify(data):
            entity = next(r.cdr for r in data if not isinstance(r, list) and r.car == 5)
            self.assertTrue(self.host.vars["UNDOCTL"] & 8, "entity write outside the owned Undo group")
            self.assertIn(entity, self.blocks)
            self.edited[entity] = list(data)
            self.writes.append(entity)
            return data

        for name in ("c3d-g6b-environment", "c3d-bi-available-p", "c3d-motion-block-reason",
                     "c3d-sync-base-reason", "c3d-sync-scene-reason"):
            self.g.pop(name, None)
        self.g.update({
            "entget": entget, "dictsearch": dictsearch, "entmod": modify, "entupd": lambda e: e,
            "tblobjname": self.doc_name, "exit": self.abort,
            "*c3d-m6f5-generation*": 7, "*c3d-sync-reactor*": "reactor",
        })
        self.forget()
        self.native()
        self.install_com()
        for name, label in (("command-s", lambda command, option: "undo " + option.strip("_").lower()),
                            ("entmod", lambda data: "entmod"), ("vla-setxrecorddata", lambda *_: "store"),
                            ("c3d_ci22_scan_13", lambda: "scan"), ("c3d_jog_blocktypes_25", lambda *_: "blocktypes")):
            self.hook(name, label)
        self.g["*c3d-session*"] = cells.deep(self.g["*c3d-session*"])
        base = record(version=1, blocked=None, entries=None, **{"doc-token": self.host.doc})
        self.g["*c3d-sync*"] = self.call("c3d-g6b-staged-sync", self.call("c3d-g6b-all-bodies"), base)

    @staticmethod
    def variable(name):
        return isinstance(name, str) and name.startswith("*") and name.endswith("*")

    def reopen(self):
        """The saved drawing opened again: all variables of C3D stand as after APPLOAD."""
        self.g.update({name: self.loaded.get(name) for name in self.g if self.variable(name)})

    def forget(self):
        """What one CMOVE keeps for the next one."""
        self.g.update(dict.fromkeys(("*c3d-g6b-unpack-cache*", "*c3d-g6b-record-cache*", "*c3d-g6b-context*",
                                     "*c3d-ik-picked*", "*c3d-owned-undo*")))

    # -- native replies, from the INSERT rows alone -------------------------
    def scan(self):
        moving = [[path, *shape.bounds(*self.insert(path.split("/")[0]))] for path, shape in self.shapes.items()]
        return ["OK", 0, *reversed(moving), *[[h, *map(list, corners)] for h, corners in self.walls.items()]]

    def prove(self, kind):
        def reply(path, angle=None, pivot=None):
            shape = self.shapes.get(path)
            at, now = self.insert(path.split("/")[0]) if shape else (None, None)
            if kind == "BOX":
                upright = path in self.walls or shape and (shape.kind == "BOX" or shape.kind == "ARM" and not now)
                return "BOX" if upright else "UNPROVEN"
            if not shape or shape.kind != kind:
                return "UNPROVEN"
            if kind == "RAMP":
                return shape.ramp(at)
            if abs(angle-now) > 1.e-9 or pivot and hypot(pivot[0]-at[0], pivot[1]-at[1]) > 1.e-9:
                return "UNPROVEN"
            return ["PROFILE", [-2., -2., 0.], [shape.tip, 2., 10.]] if pivot else "LEVER"
        return reply

    def catch(self, fn, args):
        """VL-CATCH-ALL-APPLY also takes a quoted lambda expression."""
        try:
            return self.call(fn, *(args or [])) if isinstance(fn, str) else self.vm._run(fn[1] or [], fn[2:], args or [])
        except ValueError as error:
            return error

    def native(self):
        self.g.update({
            "vl-catch-all-apply": self.catch, "vl-load-com": lambda: None, "vlr-added-p": lambda reactor: TRUE,
            "vla-get-isdynamicblock": lambda block: 0, ":vlax-false": 0, ":vlax-true": -1,
            "c3d_ci22_scan_13": self.scan, "c3d_ci22_prism_13": lambda *_: None,
            "c3d_ci22_cylinder_13": lambda *_: "UNPROVEN", "c3d_ci22_box_13": self.prove("BOX"),
            "c3d_ci22_ramp_13": self.prove("RAMP"), "c3d_ci22_lever_13": self.prove("ARM"),
            "c3d_ci22_info_13": lambda: ["C3D_COLLISION_13"],
            "c3d_jog_start_25": lambda: ["READY", "tok", 0., self.picked()],
            "c3d_jog_end_25": lambda token: self.closed.append(token) or ["CLOSED", token],
            "c3d_jog_check_25": lambda *args: ["VALID", "tok"],
            "c3d_jog_blocktypes_25": lambda doc, handles: ["BLOCKTYPES", doc, *[x for h in handles for x in (h, "STATIC")]],
            "c3d_pv_begin_25": lambda token, rows: ["PREVIEW_READY", token, 0],
            "c3d_pv_show_25": lambda token, seq, mask, rows, *_: self.shown.append(rows) or ["PREVIEW_SHOWN", token, seq],
            "c3d_pv_boundary_25": lambda token, seq, *_: ["BOUNDARY_SHOWN", token, seq, "SHOWN"],
            "c3d_pv_alert_25": lambda token, seq, *_: ["ALERT_SHOWN", token, seq],
            "c3d_pv_confirm_25": lambda token, seq: ["PREVIEW_CONFIRMED", token, seq],
            "c3d-m6c-view": lambda: ["view"], "strcase": lambda s, low=None: s.lower() if low else s.upper(),
        })

    # -- outside calls and outside changes of a commit ------------------------
    def hook(self, name, label):
        plain = self.g[name]

        def call(*args):
            result = plain(*args)
            if self.closed:
                self.seen.append(label(*args))
            return result
        self.g[name] = call

    def trail(self):
        """The outside calls since the click, numbered per kind: entmod 1, entmod 2, ..."""
        return [f"{x} {self.seen[:i+1].count(x)}" for i, x in enumerate(self.seen)]

    def view(self, name, rows):
        if self.edit and self.closed and self.edit[0] == name and self.after in self.trail():
            edited = self.edit[1](rows)
            self.changed = self.changed or exact(edited) != exact(rows)
            return edited
        return rows

    def state(self):
        return exact([[self.insert(h) for h in self.blocks], self.record_rows(), self.g["*c3d-session*"]])

    # -- one CMOVE ----------------------------------------------------------
    def back(self):
        """One small step against the first drag."""
        return (-.03,) if self.pin(self.driver) else (-2.,)

    def pin(self, handle):
        return any(path.startswith(handle + "/") and shape.kind == "ARM" for path, shape in self.shapes.items())

    def picked(self, value=0.):
        """The gripped point of the driver, or where it goes with one more travel or turn."""
        (x, y, _), angle = self.insert(self.driver)
        a, b = self.grip
        if self.pin(self.driver):
            angle += value
        else:
            x, y = x+value*self.axis[0], y+value*self.axis[1]
        return [x+a*cos(angle)-b*sin(angle), y+a*sin(angle)+b*cos(angle), 0.]

    def drag(self, *values, end="CLICK"):
        """The C3DMOVE command; returns what C3DRESULT shows."""
        for log in (self.shown, self.closed, self.writes, self.actions, self.seen):
            log.clear()
        start, points = self.picked(), [self.picked(v) for v in values]

        def ticks():
            yield ["REBASE", "tok", 10., start, 0]
            for i, point in enumerate(points):
                yield ["TICK", "tok", 50.+40.*i, point, 0]
            yield ["CLICK", "tok", 90.+40.*len(points)] if end == "CLICK" else ["CANCEL", "USER_CANCELLED"]

        self.host.vars["CMDNAMES"] = "C3DMOVE"
        self.g["c3d_jog_poll_25"] = Mock(side_effect=ticks())
        self.g["entsel"] = lambda *_: [self.driver, start]
        self.call("c:c3dmove")
        return self.g["*c3d-ux-last*"]

    def confirm(self):
        return self.drag(*self.steps)

    def run_drag(self, values=None, end="CLICK"):
        """The same answer as the drawing of the profile cam gives in test_profile_steady_drawing.py."""
        result = self.drag(*(self.steps if values is None else values), end=end)
        shown = [r for r in result if not (r[0] if isinstance(r, list) else r.car) in ("performance", "product")]
        return (*self.told(result, "status", "reason"), exact(shown), self.writes[:], self.actions[:],
                self.trail(), exact(self.shown), self.closed[:])

    def told(self, result, *keys):
        return tuple(self.field(result, key) for key in keys)

    def performance(self, result):
        """PERFORMANCE of C3DRESULT by name, in the order shown."""
        return {str(x[0] if isinstance(x, list) else x.car): x[1:] if isinstance(x, list) else x.cdr
                for x in self.field(result, "performance") or []}

    def calls(self, result):
        """COMMIT-IO: how often each kind of work ran."""
        return {str(x[0]): self.field(x[1:], "calls") for x in self.performance(result)["commit-io"] if isinstance(x, list)}


UP, DOWN = 1./sqrt(5.), -1./sqrt(5.)


class Push(Mechanism, test_push_prep.PushPrepTests):
    command, ready = "C3DPUSHPREP", "READY / WORLD SLIDER x2"
    children = {"C3DEX07_DRIVER": "33", "C3DEX07_FOLLOWER": "3A"}
    shapes = {"34/33": Box(10., 10.), "3B/3A": Box(10., 10.)}
    walls = {"3E": ([40., 0., 0.], [50., 10., 10.])}
    steps = (4., 8., 12., 15.)

    @classmethod
    def setUpClass(cls):
        """The VM comes from setUp."""


class Chain(Mechanism, test_chain_prep.ChainPrepTests):
    command = "C3DCHAINPREP"
    shapes = {"34/33": Box(10., 10.), "3B/3A": Box(10., 10.), "42/41": Box(10., 10.)}
    walls = {"45": ([60., 0., 0.], [70., 10., 10.])}
    steps = (4., 8., 12., 16., 20., 23.)


class Wedge(Mechanism, test_wedge_prep.WedgePrepTests):
    command = "C3DWEDGEPREP"
    shapes = {"34/33": Box(32., 20., ([UP, 2*UP, 0.], 0., 20.)), "3B/3A": Box(8., 10., ([DOWN, 2*DOWN, 0.], 8., 0.))}
    walls = {"3E": ([22., 25., 0.], [30., 30., 10.])}
    steps = (4., 8., 12., 14.)


class Relay(Mechanism, test_relay_prep.RelayPrepTests):
    command = "C3DRELAYPREP"
    shapes = {"34/33": Box(32., 20., ([UP, 2*UP, 0.], 0., 20.)), "3B/3A": Box(8., 20.),
              "42/41": Box(21., 24., ([-1./sqrt(2.), -1./sqrt(2.), 0.], 0., 21.))}
    walls = {"45": ([48., 26., 0.], [53., 48., 10.])}
    steps = (4., 8., 12., 16., 20.)


class Branch(Mechanism, test_branch_prep.BranchPrepTests):
    command = "C3DBRANCHPREP"
    shapes = {"34/33": Box(12., 10.), "3B/3A": Box(14., 13., ([DOWN, 2*DOWN, 0.], 0., 7.)),
              "42/41": Box(14., 13., ([DOWN, 2*UP, 0.], 0., 6.))}
    walls = {"45": ([16., 22., 0.], [30., 26., 10.])}
    steps = (4., 8., 12.)


class Merge(Mechanism, test_merge_prep.MergePrepTests):
    command = "C3DMERGEPREP"
    shapes = {"34/33": Box(10., 30.), "3B/3A": Box(10., 10.), "42/41": Box(10., 10.), "49/48": Box(10., 30.),
              "50/4F": Box(10., 13., ([DOWN, 2*DOWN, 0.], 0., 5.))}
    walls = {"53": ([42., 42., 0.], [56., 46., 10.])}
    steps = (4., 8., 12., 16., 18.)


class Rotary(Mechanism, test_rotary_prep.RotaryPrepTests):
    command, ready = "C3DROTARYPREP", "READY / WORLD PIN +Z, SLIDER +Y"
    shapes = {"34/33": Arm(20.), "3B/3A": Box(18., 6.)}
    walls = {"3E": ([6., 22., 0.], [24., 26., 10.])}
    grip, steps = (18., 0.), tuple(.039*i for i in range(1, 11))


class Lever(Mechanism, test_lever_prep.LeverPrepTests):
    command = "C3DLEVERPREP"
    shapes = {"34/33": Arm(24.), "3B/3A": Arm(24.), "42/41": Arm(24.)}
    walls = {"45": ([35., 30., 0.], [43., 34., 10.])}
    grip, steps = (20., 0.), tuple(.039*i for i in range(1, 13))


class Linked(Lever):
    """Three arms in a row on PINs, moved by the tip of the last one. C3DCOLLISION stays Off.

    No example has linked parts. They are registered through the functions behind C3DMATE.
    """
    driver, grip, axis, steps = "42", (20., 0.), (0., 1.), (1., 2., 3.)
    pins = ([0., 0., 0.], [8., 10., 0.], [16., 20., 0.])

    def pin(self, handle):
        return False        # The gripped tip follows the pointer.

    def prepare(self):
        self.call("c3d-init")
        saved, sync, database = self.g["*c3d-session*"], self.g["*c3d-sync*"], self.call("c3d-db")
        end, pose = "WORLD", None
        for at, handle in zip(self.pins, [*self.blocks, None]):
            if handle:
                part, *database = self.call("c3d-mate-stage-part", database, handle)
                name, own = self.field(part, "id"), self.call("c3d-get-part-transform", handle)
                mate, *database = self.call("c3d-mate-insert", database, name, end, own, pose, at, [0., 0., 1.])
                end, pose = name, own
            else:           # The fourth pin closes the loop.
                mate, *database = self.call("c3d-mate-insert", database, end, "WORLD", pose, None, at, [0., 0., 1.])
            self.assertTrue(mate, database)
        self.assertEqual(self.call("c3d-mate-publish", database, saved, sync), [TRUE])


class FourBar(Linked):
    """The same arms as crank, coupler and rocker of a closed loop."""
    pins = ([0., 0., 0.], [0., 20., 0.], [30., 25., 0.], [30., 0., 0.])


class Mixed(Mechanism, test_mixed_prep.MixedPrepTests):
    command = "C3DMIXEDPREP"
    shapes = {"34/33": Arm(22.), "3B/3A": Box(8., 5.), "42/41": Arm(26.), "49/48": Box(11., 5.)}
    walls = {"4C": ([28., 34., 0.], [39., 38., 10.])}
    grip, steps = (20., 0.), tuple(.039*i for i in range(1, 9))


class Round(Mechanism):
    """A disc of radius 10 on a PIN beside its centre, under a plate or a roller."""
    roller, offset, stops = False, None, {}
    shapes = {"34/33": None, "3B/3A": None}
    ready = "READY / WORLD PIN +Z, SLIDER +Y"
    grip, steps = (14., 0.), (.039, .078, .117)

    def load_model(self):
        self.load(self.roller)

    def pin(self, handle):
        return handle == "34"

    def pose(self):
        """Centre of the disc and height of the follower."""
        angle = self.insert("34")[1]
        return self.offset*cos(angle), self.offset*sin(angle), self.insert("3B")[0][1]

    def scan(self):
        x, y, h = self.pose()
        half, low, high = (3., -3., 3.) if self.roller else (8., 0., 4.)
        return ["OK", 0, ["3B/3A", [-half, h+low, 0.], [half, h+high, 10.]], ["3E", *map(list, self.stops[self.roller])],
                ["34/33", [x-10., y-10., 0.], [x+10., y+10., 10.]]]

    def native(self):
        super().native()

        def cylinder(path):
            x, y, h = self.pose()
            if path == "34/33":
                return ["CYLINDER", [x, y, 0.], [x, y, 10.], 10.]
            return ["CYLINDER", [0., h, 0.], [0., h, 10.], 3.] if path == "3B/3A" and self.roller else "UNPROVEN"

        flat = ("3E",) if self.roller else ("3E", "3B/3A")
        self.g.update({"c3d_ci22_cylinder_13": cylinder,
                       "c3d_ci22_box_13": lambda path: "BOX" if path in flat else "UNPROVEN"})


class Cam(Round, test_cam_prep.CamPrepTests):
    command, offset = "C3DCAMPREP", 4.
    steps = tuple(.039*i for i in range(1, 9))          # The plate rests 1 mm above the disc at first.
    stops = {False: ([-9., 17., 0.], [9., 21., 10.]), True: ([-9., 19., 0.], [9., 23., 10.])}


class CamRoller(Cam):
    roller, steps = True, tuple(.039*i for i in range(1, 13))


class Spring(Round, test_spring_prep.SpringPrepTests):
    command, offset = "C3DSPRINGPREP", 5.
    stops = dict.fromkeys((False, True), ([-9., 23., 0.], [9., 25., 10.]))


class SpringRoller(Spring):
    roller = True


class Slider(Mechanism, test_push_prep.PushPrepTests):
    """Example 01 has no ledger yet: its first CMOVE installs one and then moves."""
    command, ready = "C3DMOVEPREP", "READY / WORLD SLIDER"
    children = {"C3DEX01_SLIDER": "35"}
    shapes, walls = {"36/35": Box(10., 10.)}, {"38": ([20., 0., 0.], [30., 10., 10.])}
    driver, steps = "36", (2., 4., 6.)
    lines = {"39": [cons(0, "LINE"), cons(8, "C3D_GUIDE")]}

    @classmethod
    def setUpClass(cls):
        """The VM comes from setUp."""

    def setUp(self):
        super().setUp()
        block, = self.children
        self.entities = {"36": [cons(0, "INSERT"), cons(2, block), cons(8, "C3D_MOVE"), cons(10, [0., 0., 0.])],
                         "38": [cons(0, "3DSOLID"), cons(8, "C3D_STOP")], **self.lines}
        self.host.selection = [*self.entities]
        self.host.scan.return_value = self.host.scene = [
            "OK", len(self.lines), *[[h, *map(list, x)] for h, x in self.walls.items()],
            ["36/35", *self.shapes["36/35"].bounds([0., 0., 0.], 0.)]]


class Cover(Slider):
    children, lines = {"C3DEX06_COVER": "35"}, {}
    walls = {"38": ([14., -2., 15.], [30., 12., 18.])}


ALL = (Slider, Cover, Push, Chain, Wedge, Relay, Branch, Merge, Rotary, Lever, Mixed, Cam, CamRoller, Spring, SpringRoller,
       Linked, FourBar)
