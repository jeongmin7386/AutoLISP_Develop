"""Verify the five serialized sample DXFs with ezdxf and CadQuery.

Run with Python 3.12, ezdxf 1.4.5 and cadquery 2.7.0. The polyhedra used
by OpenCascade come from the saved ACIS faces, never from the generator.
This checks the drawings independently of AutoCAD and the CMOVE runtime.
"""
from collections import Counter
from math import cos, isclose, radians, sin
from pathlib import Path

import cadquery as cq
import ezdxf
from ezdxf.acis import api
from ezdxf.math import Matrix44

ROOT = Path(__file__).resolve().parent
TOL = 1e-7


def check(ok, message):
    if not ok:
        raise ValueError(message)


def close(value, expected, label):
    check(isclose(value, expected, abs_tol=TOL, rel_tol=1e-9),
          f"{label} expected {expected}, got {value}")


def rebuild(entity):
    """Sew exactly the planar loops stored in this 3DSOLID into a closed solid."""
    check(entity.dxftype() == "3DSOLID" and entity.acis_data, "Missing 3DSOLID data")
    body, = api.load_dxf(entity)
    lump, = body.lumps()
    shell, = lump.shells()
    mesh, = api.mesh_from_body(body)
    diag = mesh.diagnose()
    check(diag.is_manifold and diag.is_closed_surface and not diag.is_edge_balance_broken,
          f"{entity} has inconsistent face orientation or is open")
    check(diag.volume() > 0, f"{entity} has nonpositive signed volume")

    faces = []
    # The sample bodies only use ACIS translations, so normals don't rotate.
    for face, vertices, normal in zip(shell.faces(), mesh.faces_as_vertices(),
                                      mesh.face_normals(), strict=True):
        check(not face.double_sided and len(face.loops()) == 1
              and face.surface.type == "plane-surface", f"Unsupported face in {entity}")
        close(face.surface.normal.dot(normal), -1 if face.sense else 1, "Face normal")
        wire = cq.Wire.makePolygon(map(tuple, vertices), close=True)
        faces.append(cq.Face.makeFromWires(wire))
    sewn = cq.Shell.makeShell(faces)
    check(sewn.isValid() and sewn.Closed(), f"OpenCascade shell invalid for {entity}")
    solid = cq.Solid.makeSolid(sewn)
    check(solid.isValid(), f"OpenCascade solid invalid for {entity}")
    close(solid.Volume(), diag.volume(), "ACIS mesh vs. OpenCascade volume")
    return solid


def load_pair(name):
    doc = ezdxf.readfile(ROOT / f"{name}.dxf")
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit reported errors or repairs")
    check(doc.units == ezdxf.units.MM, "Expected millimetres")
    model = doc.modelspace()
    check(tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"])
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"])
          and all(a < b for a, b in zip(model.dxf.extmin, model.dxf.extmax)),
          "Invalid drawing extents")
    counts = Counter(e.dxftype() for e in model)
    expected = Counter(["INSERT", "3DSOLID"])
    if name in ("C3DEX01_SLIDER", "C3DEX02_OVERLAP"):
        expected["LINE"] = 1
    if name == "C3DEX04_ARM":
        expected["CIRCLE"] = 1
    check(counts == expected, f"Unexpected model space entities {counts}")
    for guide in model.query("LINE CIRCLE"):
        check(guide.dxf.layer == "C3D_GUIDE" and guide.dxf.thickness == 0, "Invalid guide")
    insert, = model.query("INSERT")
    stop, = model.query("3DSOLID")
    check(insert.dxf.name == name and insert.dxf.layer == "C3D_MOVE", "Wrong moving block")
    check(stop.dxf.layer == "C3D_STOP", "Wrong obstacle layer")
    check(doc.layers.get("C3D_MOVE").rgb == (26, 184, 226), "Wrong moving layer color")
    check(doc.layers.get("C3D_STOP").rgb == (248, 119, 53), "Wrong obstacle layer color")
    block = doc.blocks[name]
    check(block.block.dxf.flags == 0 and not insert.attribs, "Expected an ordinary block")
    check(block.block.dxf.base_point.is_null and insert.dxf.insert.is_null
          and tuple(insert.matrix44()) == tuple(Matrix44()), "Expected identity INSERT at origin")
    parts = [rebuild(entity) for entity in block]
    check(len(parts) == (3 if name == "C3DEX04_ARM" else 1), "Moving solid count")
    moving = parts[0].fuse(*parts[1:]) if len(parts) > 1 else parts[0]
    check(moving.isValid(), "Invalid moving assembly")
    return moving, rebuild(stop)


def bounds(shape, expected):
    box = shape.BoundingBox()
    actual = box.xmin, box.ymin, box.zmin, box.xmax, box.ymax, box.zmax
    for value, target in zip(actual, expected, strict=True):
        close(value, target, "Bounding box")


def probe(moving, wall, *, x=0, angle=0, volume=0, gap=None):
    pose = moving.rotate((0, 0, 0), (0, 0, 1), angle) if angle else moving.translate((x, 0, 0))
    result = pose.intersect(wall)
    check(result.isValid(), "OpenCascade intersection failed")
    actual = sum(s.Volume() for s in result.Solids())
    label = f"X={x:g} mm, rotation={angle:g} deg"
    close(actual, volume, f"{label} interference (mm³)")
    if gap is not None:
        close(pose.distance(wall), gap, f"{label} surface gap (mm)")
    print(f"  {label}    intersection {actual:.8g} mm³")


def verify(name):
    print(name)
    moving, wall = load_pair(name)
    if name in ("C3DEX01_SLIDER", "C3DEX02_OVERLAP"):
        start = 20 if name.endswith("SLIDER") else 8
        bounds(moving, (0, 0, 0, 10, 10, 10))
        bounds(wall, (start, 0, 0, start + 10, 10, 10))
        close(moving.Volume(), 1000, "Slider volume")
        close(wall.Volume(), 1000, "Wall volume")
        if start == 20:
            probe(moving, wall, gap=10)
        probe(moving, wall, x=start - 12, gap=2)
        probe(moving, wall, x=start - 10, gap=0)
        probe(moving, wall, x=start - 8, volume=200)
    elif name == "C3DEX03_THIN":
        bounds(moving, (0, 0, 0, 0.1, 100, 10))
        bounds(wall, (0.4, 0, 0, 0.5, 100, 10))
        close(moving.Volume(), 100, "Thin slider volume")
        close(wall.Volume(), 100, "Thin wall volume")
        probe(moving, wall, gap=0.3)
        probe(moving, wall, x=0.3, gap=0)
        probe(moving, wall, x=0.35, volume=50)
        probe(moving, wall, x=0.4, volume=100)
        probe(moving, wall, x=0.6, gap=0.1)
    elif name == "C3DEX04_ARM":
        bounds(moving, (-7, -7, 0, 57, 7, 11))
        bounds(wall, (31, 26, 0, 39, 34, 7))
        close(wall.Volume(), 448, "Arm stop volume")
        # Project the lower right stop corner onto the arm's width axis.
        # At 30 degrees only a triangular prism cuts into the 6 mm arm.
        probe(moving, wall, gap=22)
        angle = radians(28)
        probe(moving, wall, angle=28, gap=26*cos(angle) - 39*sin(angle) - 4)
        angle = radians(30)
        penetration = 4 - (26*cos(angle) - 39*sin(angle))
        probe(moving, wall, angle=30, volume=3 * penetration**2 / (sin(angle) * cos(angle)))
    elif name == "C3DEX05_FORK":
        # The tongue enters the empty slot despite overlapping bounding boxes.
        bounds(moving, (0, 0, 0, 34, 24, 8))
        bounds(wall, (18, 8, 0, 42, 16, 8))
        close(moving.Volume(), (34 * 24 - 28 * 14) * 8, "Fork volume")
        close(wall.Volume(), 24 * 8 * 8, "Tongue volume")
        probe(moving, wall, gap=3)
        probe(moving, wall, x=11, gap=1)
        probe(moving, wall, x=12, gap=0)
        probe(moving, wall, x=13, volume=64)


if __name__ == "__main__":
    for sample in ("C3DEX01_SLIDER", "C3DEX02_OVERLAP", "C3DEX03_THIN",
                   "C3DEX04_ARM", "C3DEX05_FORK"):
        verify(sample)
    print("All five DXFs passed ACIS geometry and OpenCascade interference checks.")
