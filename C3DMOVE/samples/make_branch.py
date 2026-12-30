"""Build and independently verify the simultaneous two-follower example in millimetres."""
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


TARGET = ROOT / "C3DEX11_BRANCH.dxf"
SLIDERS = (
    ("C3DEX11_A", "C3D_MOVE", (0, 0, 0), MOVE, 4, box(0, 0, 12, 10, 10)),
    ("C3DEX11_B", "C3D_FOLLOW", (16, 6, 0), FOLLOW, 3,
     Prism(((0, 7), (14, 0), (14, 13), (0, 13)), 0, 10)),
    ("C3DEX11_C", "C3D_TAIL", (16, -9, 0), (172, 108, 237), 200,
     Prism(((0, 0), (14, 0), (14, 13), (0, 6)), 0, 10)),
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
    box(16, 22, 14, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, -9, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (30, 26, 10)
    # Allow room for C to descend to Y=-12 as B reaches the upper stop.
    doc.set_modelspace_vport(height=48, center=(15, 7), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def separation(ax, travel):
    """Distance from the leading corner of A to either inclined segment."""
    # Near the starting pose the closest point is the left end of the slope.
    # Farther right it is the orthogonal projection onto the inclined face.
    gap = 10 + 2*travel - ax
    if ax + 12 + gap/5 < 16:
        return hypot(4 - ax, 3 + travel)
    return gap/sqrt(5)


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (0, -9, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (30, 26, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((15, 7, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 48, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 4 and len(refs) == 3, "Expected three sliders and one fixed stop")
    pieces = []
    expected = (
        ((0, 0, 0, 12, 10, 10), 1200, None),
        ((16, 6, 0, 30, 19, 10), 1330, (Vec3(-1, -2, 0), -42)),
        ((16, -9, 0, 30, 4, 10), 1330, (Vec3(-1, 2, 0), -22)),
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
    stop = read_prism(wall, (0, 0, 0), (16, 22, 0, 30, 26, 10), 560)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    a, b, c = pieces
    # At X=10 both slopes meet A. The lower follower travels as far as
    # the upper one in the opposite direction. Retreat leaves both in place.
    for ax, by, cy in ((0, 6, -9), (4, 6, -9), (9, 6, -9), (10, 6, -9),
                       (12, 7, -10), (14, 8, -11), (16, 9, -12), (14, 9, -12), (0, 9, -12)):
        moved = a.translate((ax, 0, 0)), b.translate((0, by-6, 0)), c.translate((0, cy+9, 0))
        for left, right in combinations((*moved, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        driver, upper, lower = moved
        close(driver.distance(upper), separation(ax, by-6), "A-B separation")
        close(driver.distance(lower), separation(ax, -9-cy), "A-C separation")
        close(upper.distance(lower), by - cy - 13, "B-C separation")
        close(upper.distance(stop), 9 - by, "B-wall separation")
        print(f"  A.X={ax}, B.Y={by}, C.Y={cy} passed")
    # Suppress each follower separately, then lift B beyond the upper stop.
    probe(a, b, x=11, volume=2.5)
    probe(a, c, x=11, volume=2.5)
    probe(b.translate((0, 4, 0)), stop, volume=140)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
