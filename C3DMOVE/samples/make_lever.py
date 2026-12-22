"""Build and independently verify the three-lever example in millimetres."""
from argparse import ArgumentParser
from itertools import combinations
from math import asin, atan2, cos, degrees, hypot, radians, sin

import ezdxf
from ezdxf.math import Matrix44

if __package__:
    from .make_models import MOVE, ROOT, STOP, box
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import check, close, probe
else:
    from make_models import MOVE, ROOT, STOP, box
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import check, close, probe


TARGET = ROOT / "C3DEX15_LEVER.dxf"
PARTS = (
    ("C3DEX15_A", "C3D_MOVE", (0, 0, 0), MOVE, 4, box(-2, -2, 26, 4, 10)),
    ("C3DEX15_B", "C3D_FOLLOW", (8, 10, 0), FOLLOW, 3, box(-2, -2, 26, 4, 10)),
    ("C3DEX15_C", "C3D_RELAY", (16, 20, 0), (172, 108, 237), 200, box(-2, -2, 26, 4, 10)),
)


def generate():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, origin, rgb, aci, prism in PARTS:
        doc.layers.add(layer, color=aci).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        prism.write(block, "0")
        model.add_blockref(name, origin, dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(35, 30, 8, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (-2, -2, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (43, 34, 10)
    doc.set_modelspace_vport(height=53, center=(20.5, 16), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def angle_at(rise):
    """Angle at which the top right corner is rise units above the pivot."""
    return asin(rise / hypot(24, 2)) - atan2(2, 24)


def contact(upper):
    """Rotate into the upper lever's basis and invert the tip height."""
    return upper + angle_at(10 * cos(upper) - 8 * sin(upper) - 2)


def gap(lower, upper):
    """Finite-edge separation in the coordinate frame of the flatter arm."""
    if lower >= upper:
        # The lower right tip projects onto the bottom face of the upper arm.
        delta = lower - upper
        x = 24 * cos(delta) - 2 * sin(delta) - 8 * cos(upper) - 10 * sin(upper)
        y = 10 * cos(upper) - 8 * sin(upper) - 24 * sin(delta) - 2 * cos(delta)
    else:
        # During withdrawal the upper left heel projects onto the lower arm.
        delta = upper - lower
        x = 8 * cos(lower) + 10 * sin(lower) - 2 * cos(delta) + 2 * sin(delta)
        y = 10 * cos(lower) - 8 * sin(lower) - 2 * sin(delta) - 2 * cos(delta)
    check(-2 < x < 24, "Support point outside the opposite finite face")
    return y - 2


def poses():
    yield 0., 0., 0.
    yield radians(8), 0., 0.
    # A engages B, then C. C reaches the wall at a 10 mm rise.
    for b in (0., radians(7), contact(0.)):
        yield contact(b), b, 0.
    for c in (radians(5), radians(14), angle_at(10)):
        yield contact(contact(c)), contact(c), c
    # Either withdraw the lower levers or reverse the entire chain from C.
    yield 0., contact(c), c
    yield 0., 0., c
    for c in (radians(10), 0.):
        yield contact(contact(c)), contact(c), c
    yield contact(0.), 0., 0.


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (-2, -2, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (43, 34, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((20.5, 16, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 53, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 4 and len(refs) == 3, "Expected three levers and one fixed stop")
    pieces = []
    expected = (
        ((-2, -2, 0, 24, 2, 10), 1040, None),
        ((6, 8, 0, 32, 12, 10), 1040, None),
        ((14, 18, 0, 40, 22, 10), 1040, None),
    )
    for (name, layer, origin, rgb, aci, _), spec in zip(PARTS, expected, strict=True):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Wrong insert transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == aci, "Wrong insert color")
        pieces.append(read_prism(leaf, tuple(ref.matrix44().origin), *spec))
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} origin={origin} RGB={rgb}")
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong fixed stop color")
    stop = read_prism(wall, (0, 0, 0), (35, 30, 0, 43, 34, 10), 320)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    for a, b, c in poses():
        moved = [arm.rotate(origin, (origin[0], origin[1], 1), degrees(angle))
                 for arm, (_, _, origin, *_), angle in zip(pieces, PARTS, (a, b, c), strict=True)]
        for left, right in combinations((*moved, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        first, second, third = moved
        close(first.distance(second), gap(a, b), "A-B gap")
        close(second.distance(third), gap(b, c), "B-C gap")
        check(35 < 16 + 24 * cos(c) - 2 * sin(c) < 43, "C tip outside stop")
        close(third.distance(stop), 10 - 24 * sin(c) - 2 * cos(c), "C-wall gap")
        check(first.distance(third) > 0 and first.distance(stop) > 0 and second.distance(stop) > 0,
              "Unintended non-neighbour contact")
        print(f"  A={degrees(a):.8f} deg, B={degrees(b):.8f} deg, C={degrees(c):.8f} deg passed")
    # Turning into a fixed neighbour clips a triangular prism from the tip.
    for arm, (_, _, origin, *_), target, rise in zip(pieces, PARTS, (*pieces[1:], stop), (8, 8, 10), strict=True):
        angle = angle_at(rise) + radians(.5)
        depth = 24 * sin(angle) + 2 * cos(angle) - rise
        offset = tuple(-x for x in origin)
        probe(arm.translate(offset), target.translate(offset), angle=degrees(angle),
              volume=5 * depth**2 / (sin(angle) * cos(angle)))
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
