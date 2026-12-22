"""Build and independently verify the rotary lever example in millimetres."""
from argparse import ArgumentParser
from itertools import combinations
from math import asin, atan, cos, degrees, radians, sin, sqrt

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


TARGET = ROOT / "C3DEX13_ROTARY.dxf"
PARTS = (
    ("C3DEX13_LEVER", "C3D_MOVE", (0, 0, 0), MOVE, 4, box(-2, -2, 22, 4, 10)),
    ("C3DEX13_SLIDER", "C3D_FOLLOW", (6, 8, 0), FOLLOW, 3, box(0, 0, 18, 6, 10)),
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
    box(6, 22, 18, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (-2, -2, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (24, 26, 10)
    doc.set_modelspace_vport(height=40, center=(10, 11), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def angle_at(y):
    """Solve the height of the lever corner (20, 2) on the rising arc."""
    return asin(y / sqrt(404)) - atan(0.1)


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (-2, -2, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (24, 26, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((10, 11, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 40, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 3 and len(refs) == 2, "Expected a lever, a slider and one fixed stop")
    pieces = []
    expected = (
        ((-2, -2, 0, 20, 2, 10), 880, None),
        ((6, 8, 0, 24, 14, 10), 1080, None),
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
    stop = read_prism(wall, (0, 0, 0), (6, 22, 0, 24, 26, 10), 720)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    lever, slider = pieces
    # Free stroke, upward push to the stop, reverse push from the stop,
    # then independent withdrawal of the lever with the slider still raised.
    poses = [(0, 8), (radians(10), 8)]
    poses.extend((angle_at(y), y) for y in (8, 10, 12, 14, 16, 12, 8, 4, 2))
    poses.extend(((angle_at(8), 16), (0, 16)))
    for angle, y in poses:
        arm = lever.rotate((0, 0, 0), (0, 0, 1), degrees(angle))
        slide = slider.translate((0, y - 8, 0))
        for left, right in combinations((arm, slide, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        tip_x = 20 * cos(angle) - 2 * sin(angle)
        tip_y = 20 * sin(angle) + 2 * cos(angle)
        check(6 < tip_x < 24, "Tip outside slider footprint")
        close(arm.distance(slide), y - tip_y, "Lever-slider separation")
        close(arm.distance(stop), 22 - tip_y, "Lever-stop separation")
        close(slide.distance(stop), 16 - y, "Slider-stop separation")
        print(f"  Lever={degrees(angle):.8f} deg, slider.Y={y} passed")
    # A blocked slider cuts a triangular prism from the rising lever tip.
    angle = angle_at(8) + radians(1)
    depth = 20 * sin(angle) + 2 * cos(angle) - 8
    probe(lever, slider, angle=degrees(angle), volume=5 * depth**2 / (sin(angle) * cos(angle)))
    probe(slider.translate((0, 9, 0)), stop, volume=180)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
