"""Build and audit the three-slider chain example in millimetres."""
from argparse import ArgumentParser
from itertools import pairwise

import ezdxf
from ezdxf.math import Matrix44

if __package__:
    from .make_models import MOVE, ROOT, STOP, box
    from .make_push import FOLLOW, read_cube
    from .verify_solids import bounds, check, close, probe
else:
    from make_models import MOVE, ROOT, STOP, box
    from make_push import FOLLOW, read_cube
    from verify_solids import bounds, check, close, probe


TARGET = ROOT / "C3DEX08_CHAIN.dxf"
SLIDERS = (("C3DEX08_A", "C3D_MOVE", 0, MOVE, 4),
           ("C3DEX08_B", "C3D_FOLLOW", 20, FOLLOW, 3),
           ("C3DEX08_C", "C3D_TAIL", 40, (172, 108, 237), 200))


def generate():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, x, rgb, aci in SLIDERS:
        doc.layers.add(layer, color=aci).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        box(0, 0, 10, 10, 10).write(block, "0")
        model.add_blockref(name, (x, 0, 0), dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(60, 0, 10, 10, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, 0, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (70, 10, 10)
    doc.set_modelspace_vport(height=58, center=(35, 5), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def verify():
    # Check only entities read from disk, including the ACIS coedge partners,
    # signed volumes, and independently sewn OpenCascade solids in read_cube.
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit reported errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (0, 0, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (70, 10, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((35, 5, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected a centered top view")
    close(view.dxf.height, 58, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 4 and len(refs) == 3, "Expected three sliders and one fixed stop")
    cubes = []
    for name, layer, x, rgb, aci in SLIDERS:
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(x, 0, 0)), "Wrong slider transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == aci, "Wrong slider color")
        shape = read_cube(leaf, 0).translate(tuple(ref.matrix44().origin))
        bounds(shape, (x, 0, 0, x + 10, 10, 10))
        cubes.append(shape)
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} X={x} mm RGB={rgb}")
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong stop layer or color")
    stop = read_cube(wall, 60)
    print(f"C3D_STOP {wall.dxf.handle} X=60 mm RGB={STOP}")
    for left, right in pairwise([*cubes, stop]):
        probe(left, right, gap=10)
        probe(left, right, x=11, volume=100)
    # Check successive engagement, the limiting position and driver retreat.
    for offsets, gaps in (((10, 0, 0), (0, 10, 10)), ((20, 10, 0), (0, 0, 10)),
                          ((30, 20, 10), (0, 0, 0)), ((26, 20, 10), (4, 0, 0))):
        poses = [part.translate((step, 0, 0)) for part, step in zip(cubes, offsets, strict=True)]
        for (left, right), gap in zip(pairwise([*poses, stop]), gaps, strict=True):
            probe(left, right, gap=gap)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
