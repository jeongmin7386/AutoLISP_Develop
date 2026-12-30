"""Build and independently verify the mixed lever and slider example in millimetres."""
from argparse import ArgumentParser
from itertools import combinations
from math import asin, atan, cos, degrees, hypot, radians, sin, tan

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


TARGET = ROOT / "C3DEX14_MIXED.dxf"
PARTS = (
    ("C3DEX14_A", "C3D_MOVE", (0, 0, 0), MOVE, 4, box(-2, -2, 24, 4, 10)),
    ("C3DEX14_B", "C3D_FOLLOW", (16, 5, 0), FOLLOW, 3, box(0, 0, 8, 5, 10)),
    ("C3DEX14_C", "C3D_RELAY", (10, 14, 0), (172, 108, 237), 200, box(-2, -2, 28, 4, 10)),
    ("C3DEX14_D", "C3D_LIFT", (28, 21, 0), (250, 208, 47), 2, box(0, 0, 11, 5, 10)),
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
    box(28, 34, 11, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (-2, -2, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (39, 38, 10)
    doc.set_modelspace_vport(height=56, center=(18.5, 18), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def angle_at(length, rise):
    """Angle at which the top right corner is rise units above the pivot."""
    return asin(rise / hypot(length, 2)) - atan(2 / length)


def b_ceiling(c):
    """B touches the underside of C at the top left edge of B."""
    return 14 + 6 * tan(c) - 2 / cos(c) - 5


def poses():
    yield 0., 5., 0., 21.
    # Close the three gaps in order, then raise D to the stop.
    for b in (5., 6., 7.):
        yield angle_at(22, b), b, 0., 21.
    for d in (18., 21., 24., 27., 29.):
        c = angle_at(26, d - 14)
        b = b_ceiling(c)
        yield angle_at(22, b), b, c, max(21., d)
    # A can retreat on its own. Alternatively lower D from the wall to
    # return C to horizontal, then lower B to return A to horizontal.
    yield 0., b, c, 29.
    for d in (23., 19., 16.):
        c = angle_at(26, d - 14)
        b = b_ceiling(c)
        yield angle_at(22, b), b, c, d
    yield 0., 2., 0., 16.


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (-2, -2, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (39, 38, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((18.5, 18, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 56, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 5 and len(refs) == 4, "Expected two levers, two sliders and one fixed stop")
    pieces = []
    expected = (
        ((-2, -2, 0, 22, 2, 10), 960, None),
        ((16, 5, 0, 24, 10, 10), 400, None),
        ((8, 12, 0, 36, 16, 10), 1120, None),
        ((28, 21, 0, 39, 26, 10), 550, None),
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
    stop = read_prism(wall, (0, 0, 0), (28, 34, 0, 39, 38, 10), 440)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    lever, plate, relay, lift = pieces
    for a, b, c, d in poses():
        arm = lever.rotate((0, 0, 0), (0, 0, 1), degrees(a))
        middle = plate.translate((0, b - 5, 0))
        rocker = relay.rotate((10, 14, 0), (10, 14, 1), degrees(c))
        output = lift.translate((0, d - 21, 0))
        for left, right in combinations((arm, middle, rocker, output, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        check(16 < 22 * cos(a) - 2 * sin(a) < 24, "A tip outside B")
        check(28 < 10 + 26 * cos(c) - 2 * sin(c) < 39, "C tip outside D")
        close(arm.distance(middle), b - 22 * sin(a) - 2 * cos(a), "A-B gap")
        close(middle.distance(rocker), (b_ceiling(c) - b) * cos(c), "B-C gap")
        close(rocker.distance(output), d - 14 - 26 * sin(c) - 2 * cos(c), "C-D gap")
        close(output.distance(stop), 29 - d, "D-wall gap")
        print(f"  A={degrees(a):.8f} deg, B.Y={b:.8f}, C={degrees(c):.8f} deg, D.Y={d:g} passed")
    # Counterexamples with each follower immobilized. A lever cuts a
    # triangular prism from a blocked plate just past first contact.
    for body, base, length, rise, target in ((lever, (0, 0, 0), 22, 5, plate),
                                            (relay, (10, 14, 0), 26, 7, lift)):
        angle = angle_at(length, rise) + radians(.5)
        depth = length * sin(angle) + 2 * cos(angle) - rise
        origin = tuple(-x for x in base)
        probe(body.translate(origin), target.translate(origin), angle=degrees(angle),
              volume=5 * depth**2 / (sin(angle) * cos(angle)))
    probe(plate.translate((0, 3, 0)), relay, volume=80)
    probe(lift.translate((0, 9, 0)), stop, volume=110)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
