"""Build and audit a second lever assembly for manual C3DROTARYSET selection."""
from argparse import ArgumentParser
from itertools import combinations
from math import asin, atan, cos, degrees, hypot, radians, sin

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


TARGET = ROOT / "C3DEX13B_OFFSET.dxf"
PIVOT = (10, 5, 0)
PARTS = (
    ("OFFSET_CRANK", "OFFSET_ARM", PIVOT, MOVE, 4, box(-3, -3, 33, 6, 10)),
    ("OFFSET_CARRIAGE", "OFFSET_LIFT", (16, 17, 0), FOLLOW, 3, box(0, 0, 30, 9, 10)),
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
    doc.layers.add("OFFSET_STOP", color=30).rgb = STOP
    box(16, 38, 30, 6, 10).write(model, "OFFSET_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (7, 2, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (46, 44, 10)
    doc.set_modelspace_vport(height=60, center=(26.5, 23), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def angle_at(y):
    return max(0., asin((y-5) / hypot(30, 3)) - atan(3/30))


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM and doc.header["$INSBASE"] == (0, 0, 0)
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (7, 2, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (46, 44, 10),
          "Unexpected WCS origin, units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((26.5, 23)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected a centered WCS top view")
    close(view.dxf.height, 60, "View height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 3 and len(refs) == 2, "Expected two inserts and one direct stop")
    expected = (((7, 2, 0, 40, 8, 10), 1980), ((16, 17, 0, 46, 26, 10), 2700))
    pieces = []
    for (name, layer, origin, rgb, aci, _), spec in zip(PARTS, expected, strict=True):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Wrong insert transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).color == aci
              and doc.layers.get(layer).rgb == rgb, "Wrong part color")
        pieces.append(read_prism(leaf, tuple(ref.matrix44().origin), *spec))
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} origin={origin} {layer} RGB={rgb}")
    check(wall.dxf.layer == "OFFSET_STOP" and wall.dxf.color == 256
          and doc.layers.get("OFFSET_STOP").rgb == STOP, "Wrong stop color")
    stop = read_prism(wall, (0, 0, 0), (16, 38, 0, 46, 44, 10), 1800)
    print(f"OFFSET_STOP {wall.dxf.handle} RGB={STOP}")

    lever, slider = pieces
    poses = [(0, 17), (radians(10), 17)]
    poses.extend((angle_at(y), y) for y in (17, 20, 23, 26, 29, 23, 17, 11, 8))
    poses.extend(((angle_at(17), 29), (0, 29)))
    for a, y in poses:
        arm = lever.rotate(PIVOT, (10, 5, 1), degrees(a))
        carriage = slider.translate((0, y-17, 0))
        for left, right in combinations((arm, carriage, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        tip_x = 10 + 30*cos(a) - 3*sin(a)
        tip_y = 5 + 30*sin(a) + 3*cos(a)
        check(16 < tip_x < 46, "Support vertex outside the carriage footprint")
        close(arm.distance(carriage), y-tip_y, "Lever-slider separation")
        close(arm.distance(stop), 38-tip_y, "Lever-stop separation")
        close(carriage.distance(stop), 29-y, "Slider-stop separation")
        print(f"  Lever={degrees(a):.8f} deg, slider.Y={y} passed")

    # Positive controls catch a missed pivot translation or an empty intersection.
    a = angle_at(17) + radians(1)
    depth = 5 + 30*sin(a) + 3*cos(a) - 17
    local = tuple(-v for v in PIVOT)
    probe(lever.translate(local), slider.translate(local), angle=degrees(a),
          volume=5*depth**2/(sin(a)*cos(a)))
    probe(slider.translate((0, 13, 0)), stop, volume=300)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
