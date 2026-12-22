"""Exercise the assembled L27 Lisp collision policy on the saved DXFs.

Run from this checkout with the dependencies described in verify_solids.py.
The 2022 Lisp adapter, pose transforms, bounds and decisions are real. DXF
readback and OpenCascade replace the host's scan and pair functions. No
AutoCAD DLL, UI events, DWG transaction or native interference API runs here.
"""
from math import radians
import sys
from unittest.mock import patch

import cadquery as cq
import ezdxf
from ezdxf.math import Matrix44
from OCP.gp import gp_Trsf

from verify_solids import ROOT, TOL, check, rebuild

sys.path.insert(0, str(ROOT.parent / "headless"))
from lisp import Sym, TRUE, cons
from support import core


def get(row, field):
    return core().call("c3d-get", Sym(field), row)


def placed(solid, delta):
    # C3D_CI22_PAIR_3 takes the row-major matrix emitted by c3d-ci22-delta.
    check(len(delta) == 16 and delta[12:] == [0, 0, 0, 1], "Invalid solid transform")
    transform = gp_Trsf()
    transform.SetValues(*delta[:12])
    return solid.transformShape(cq.Matrix(transform))


def host(name):
    doc = ezdxf.readfile(ROOT / f"{name}.dxf")
    model = doc.modelspace()
    insert, = model.query("INSERT")
    wall, = model.query("3DSOLID")
    check(insert.dxf.name == name and tuple(insert.matrix44()) == tuple(Matrix44()),
          "Sample must be an identity insertion")
    owner = insert.dxf.handle
    solids = {f"{owner}/{e.dxf.handle}": rebuild(e) for e in doc.blocks[name]}
    solids[wall.dxf.handle] = rebuild(wall)
    return callbacks_for(owner, solids, len(model.query("LINE CIRCLE")))


def callbacks_for(owner, solids, references):
    scan = ["OK", references]
    for path, solid in solids.items():
        box = solid.BoundingBox()
        scan.append([path, [box.xmin, box.ymin, box.zmin], [box.xmax, box.ymax, box.zmax]])

    def pair(a, delta_a, b, delta_b):
        result = placed(solids[a], delta_a).intersect(placed(solids[b], delta_b))
        check(result.isValid(), f"Invalid solid intersection {a}, {b}")
        return "YES" if sum(s.Volume() for s in result.Solids()) > TOL else "NO"

    def abort():
        raise RuntimeError(core().globals["*dc-error*"])

    return owner, {
        "getvar": lambda key: "24.1" if key == "ACADVER" else None,
        "substr": lambda s, i, n: s[i-1:i-1+n],
        "vl-string-search": lambda sub, s: s.index(sub) if sub in s else None,
        "exit": abort, "c3d-ci22-ready": lambda: TRUE,
        "c3d_ci22_scan_3": lambda: scan, "c3d_ci22_pair_3": pair,
    }


def verify_nested():
    doc = ezdxf.readfile(ROOT / "Imported/SingleAssembly.dxf")
    top, = doc.modelspace()
    owner = top.dxf.handle
    solids = {}
    for insert in doc.blocks[top.dxf.name]:
        leaf, = doc.blocks[insert.dxf.name]
        path = f"{owner}/{insert.dxf.handle}/{leaf.dxf.handle}"
        transform = insert.matrix44() @ top.matrix44()
        check(tuple(transform) == tuple(Matrix44.translate(*transform.origin)), "Expected translations")
        solids[path] = rebuild(leaf).translate(tuple(transform.origin))
    owner, callbacks = callbacks_for(owner, solids, 0)

    def selected(handles):
        check(handles == [owner], "Local root differs from the selected assembly")
        return callbacks["c3d_ci22_scan_3"]()

    callbacks["c3d_ci22_selected_3"] = selected
    call = core().call
    with patch.dict(core().globals, callbacks):
        for local, phase, expected in ((TRUE, "LOCAL", 1), (None, "STATIC", 0)):
            scene = call("c3d-ci22-static-scene", [owner], local)
            rows = [[b, TRUE, get(b, "box")] for b in get(scene, "bodies")]
            result = call("c3d-ci-assess", "Frame", 0., rows, phase)
            check(get(result, "pairs") == expected, "Incorrect number of internal pairs")
            if local:
                check(get(result, "status") == "INTERFERENCE", "Internal collision not detected")
                check(set(p[0] for p in get(result, "pair")) == set(solids), "Wrong instance path")
    print("SingleAssembly   LOCAL INTERFERENCE   STATIC NO_PAIRS")


def pose(x=0., degrees=0.):
    call = core().call
    rotation = call("c3d-g6-exp-so3", [0., 0., radians(degrees)])
    return call("c3d-g6-pose", [float(x), 0., 0.], rotation)


def verify(name, static, moves):
    print(name)
    owner, callbacks = host(name)
    call = core().call
    with patch.dict(core().globals, callbacks):
        bound = [[cons(Sym("handle"), owner), cons(Sym("id"), name), cons(Sym("pose"), pose())]]
        capture = call("c3d-ci-capture", bound)
        bodies = call("c3d-ci-bind", capture, bound)
        # The selected block comes before the one stationary obstacle.
        rows = [[b, get(b, "moving"), get(b, "box")] for b in bodies]
        for margin, expected in static:
            mode = "On" if margin else "Frame"
            report = call("c3d-ci-assess", mode, margin, rows, "STATIC")
            status = get(report, "status")
            check(status == expected, f"Static {margin} mm expected {expected}, got {status}")
            print(f"  STATIC {margin:g} mm   {status}")

        for x, angle, margin, strict, frame in moves:
            start = [cons(name, pose())]
            target = [cons(name, pose(x, angle))]
            label = f"X={x:g} mm  Z={angle:g} deg"
            for mode, gap, expected in (("On", margin, strict), ("Frame", 0., frame)):
                report = call("c3d-ci-evaluate", mode, gap, bodies, start, target, "PREVIEW")
                status = get(report, "status")
                check(status == expected, f"{label} {mode} expected {expected}, got {status}")
                check(get(report, "pairs") == len(bodies) - 1, "Unexpected compared pair count")
                if status == "PASS":
                    commit = call("c3d-ci-evaluate", mode, gap, bodies, start, target, "COMMIT")
                    check(get(commit, "status") == "PASS", f"Rejected unchanged endpoint {label}")
            print(f"  {label}   On({margin:g} mm) {strict}   Frame {frame}")


if __name__ == "__main__":
    # Each move starts at the original drawing, not at the previous row.
    # Rows contain X, Z angle, On margin, expected On and Frame decisions.
    verify("C3DEX01_SLIDER", [(0, "PASS"), (10, "BOUND_HOLD")], [
        (7.9, 0, 2, "PASS", "PASS"),
        (8, 0, 2, "BOUND_HOLD", "PASS"),
        (10, 0, 0, "BOUND_HOLD", "PASS"),
        (12, 0, 0, "INTERFERENCE", "INTERFERENCE"),
    ])
    verify("C3DEX02_OVERLAP", [(0, "INTERFERENCE")], [])
    verify("C3DEX03_THIN", [(0, "PASS")], [
        (0.2, 0, 0, "PASS", "PASS"),
        (0.4, 0, 0, "INTERFERENCE", "INTERFERENCE"),
        (0.6, 0, 0, "BOUND_HOLD", "PASS"),
    ])
    verify("C3DEX04_ARM", [(0, "PASS")], [
        (0, 15, 0, "PASS", "PASS"),
        (0, 28, 0, "BOUND_HOLD", "PASS"),
        (0, 30, 0, "INTERFERENCE", "INTERFERENCE"),
    ])
    verify("C3DEX05_FORK", [(0, "PASS"), (1, "BOUND_HOLD")], [
        (11, 0, 0, "BOUND_HOLD", "PASS"),
        (12, 0, 0, "BOUND_HOLD", "PASS"),
        (13, 0, 0, "INTERFERENCE", "INTERFERENCE"),
    ])
    verify_nested()
