"""Build and independently verify the five-slider merge example in millimetres."""
from argparse import ArgumentParser
from itertools import combinations
from math import hypot, sqrt

import ezdxf
from ezdxf.math import Matrix44, Vec3

if __package__:
    from .make_models import MOVE, ROOT, STOP, Prism, box
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import check, close, probe
else:
    from make_models import MOVE, ROOT, STOP, Prism, box
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import check, close, probe


TARGET = ROOT / "C3DEX12_MERGE.dxf"
SLIDERS = (
    ("C3DEX12_A", "C3D_MOVE", (0, 0, 0), MOVE, 4, box(0, 0, 10, 30, 10)),
    ("C3DEX12_B", "C3D_FOLLOW", (14, 20, 0), FOLLOW, 3, box(0, 0, 10, 10, 10)),
    ("C3DEX12_C", "C3D_TAIL", (14, 0, 0), (172, 108, 237), 200, box(0, 0, 10, 10, 10)),
    ("C3DEX12_D", "C3D_MERGE", (30, 0, 0), (72, 112, 221), 5, box(0, 0, 10, 30, 10)),
    # The cut reaches the right corner, leaving four profile vertices for CI7.
    ("C3DEX12_E", "C3D_LIFT", (42, 26, 0), (250, 208, 47), 2,
     Prism(((0, 5), (10, 0), (10, 13), (0, 13)), 0, 10)),
)


def generate():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, origin, rgb, aci, prism in SLIDERS:
        doc.layers.add(layer, color=aci).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        prism.write(block, "0")
        model.add_blockref(name, origin, dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(42, 42, 14, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, 0, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (56, 46, 10)
    doc.set_modelspace_vport(height=66, center=(28, 23), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def separation(dx, ey):
    """Distance from the top right corner of D to E's finite slope."""
    gap = 104 + 2*(ey - 26) - (dx + 10 + 2*30)
    if dx + 10 + gap/5 < 42:
        return hypot(42 - (dx + 10), ey + 5 - 30)
    return gap/sqrt(5)


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (0, 0, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (56, 46, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((28, 23, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 66, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 6 and len(refs) == 5, "Expected five sliders and one fixed stop")
    pieces = []
    expected = (
        ((0, 0, 0, 10, 30, 10), 3000, None),
        ((14, 20, 0, 24, 30, 10), 1000, None),
        ((14, 0, 0, 24, 10, 10), 1000, None),
        ((30, 0, 0, 40, 30, 10), 3000, None),
        ((42, 26, 0, 52, 39, 10), 1050, (Vec3(-1, -2, 0), -104)),
    )
    for (name, layer, origin, rgb, aci, _), spec in zip(SLIDERS, expected, strict=True):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Wrong slider transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == aci, "Wrong slider color")
        pieces.append(read_prism(leaf, tuple(ref.matrix44().origin), *spec))
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} origin={origin} RGB={rgb}")
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong fixed stop color")
    stop = read_prism(wall, (0, 0, 0), (42, 42, 0, 56, 46, 10), 560)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    a, b, c, d, e = pieces
    # Both branches hit D at X=10. E engages at X=14 and reaches the
    # stop at X=20. A can then retreat independently of the rest.
    for ax, bx, dx, ey in ((0, 14, 30, 26), (4, 14, 30, 26), (7, 17, 30, 26),
                           (10, 20, 30, 26), (12, 22, 32, 26), (14, 24, 34, 26),
                           (16, 26, 36, 27), (20, 30, 40, 29), (8, 30, 40, 29)):
        moved = (a.translate((ax, 0, 0)), b.translate((bx-14, 0, 0)), c.translate((bx-14, 0, 0)),
                 d.translate((dx-30, 0, 0)), e.translate((0, ey-26, 0)))
        for left, right in combinations((*moved, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        driver, upper, lower, receiver, lift = moved
        for follower in (upper, lower):
            close(driver.distance(follower), bx - ax - 10, "Distance to driver")
            close(follower.distance(receiver), dx - bx - 10, "Distance to receiver")
        close(upper.distance(lower), 10, "Branch separation")
        close(receiver.distance(lift), separation(dx, ey), "D-E separation")
        close(lift.distance(stop), 29 - ey, "E-wall separation")
        print(f"  A.X={ax}, B.X=C.X={bx}, D.X={dx}, E.Y={ey} passed")
    # Each blocked follower would produce a measurable intersection.
    for branch in (b, c):
        probe(a, branch, x=5, volume=100)
        probe(branch, d, x=7, volume=100)
    probe(d, e, x=5, volume=2.5)
    probe(e.translate((0, 4, 0)), stop, volume=100)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
