"""Generate and verify the two-slider push example in millimetres."""
from argparse import ArgumentParser

import ezdxf
from ezdxf.acis import api
from ezdxf.math import Matrix44

if __package__:
    from .make_models import MOVE, ROOT, STOP, box
    from .verify_solids import bounds, check, close, probe, rebuild
else:
    from make_models import MOVE, ROOT, STOP, box
    from verify_solids import bounds, check, close, probe, rebuild


TARGET = ROOT / "C3DEX07_PUSH.dxf"
FOLLOW = (65, 192, 103)
SLIDERS = (("C3DEX07_DRIVER", "C3D_MOVE", 0, MOVE),
           ("C3DEX07_FOLLOWER", "C3D_FOLLOW", 20, FOLLOW))


def generate():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 4
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, x, rgb in SLIDERS:
        doc.layers.add(layer, color=4 if x == 0 else 3).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        box(0, 0, 10, 10, 10).write(block, "0")
        model.add_blockref(name, (x, 0, 0), dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(40, 0, 10, 10, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, 0, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (50, 10, 10)
    doc.set_modelspace_vport(height=44, center=(25, 5), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def read_cube(entity, x):
    solid = rebuild(entity)
    bounds(solid, (x, 0, 0, x + 10, 10, 10))
    close(solid.Volume(), 1000, "Cube volume")
    body, = api.load_dxf(entity)
    shell, = body.lumps()[0].shells()
    check(len(shell.faces()) == 6, "Expected six cube faces")
    for face in shell.faces():
        loop, = face.loops()
        check(len(loop.coedges()) == 4, "Expected a rectangular face")
        for edge in loop.coedges():
            mate = edge.partner_coedge
            check(mate.partner_coedge is edge and edge.edge is mate.edge and edge.sense != mate.sense
                  and edge.next_coedge.prev_coedge is edge and edge.prev_coedge.next_coedge is edge,
                  "Broken or misoriented ACIS coedge")
    return solid


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (0, 0, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (50, 10, 10),
          "Unexpected units or drawing extents")
    viewport, = doc.viewports.get("*Active")
    check(viewport.dxf.center.isclose((25, 5, 0)) and viewport.dxf.direction.isclose((0, 0, 1)),
          "Expected a centered top view")
    close(viewport.dxf.height, 44, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 3 and len(refs) == 2, "Expected two sliders and a fixed stop")
    cubes = []
    for name, layer, x, rgb in SLIDERS:
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(x, 0, 0)), "Wrong slider transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb, "Wrong slider color")
        shape = read_cube(leaf, 0).translate(tuple(ref.matrix44().origin))
        bounds(shape, (x, 0, 0, x + 10, 10, 10))
        cubes.append(shape)
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} X={x} mm")
    check(wall.dxf.layer == "C3D_STOP" and doc.layers.get("C3D_STOP").rgb == STOP,
          "Wrong fixed stop layer")
    stop = read_cube(wall, 40)
    print(f"C3D_STOP {wall.dxf.handle} X=40 mm")
    driver, follower = cubes
    for moving, obstacle in ((driver, follower), (follower, stop)):
        probe(moving, obstacle, gap=10)
        probe(moving, obstacle, x=8, gap=2)
        probe(moving, obstacle, x=10, gap=0)
        probe(moving, obstacle, x=11, volume=100)
    # At the end of the push both contacts must coexist without interference.
    probe(driver, follower.translate((10, 0, 0)), x=20, gap=0)
    print(f"{TARGET.name} passed the DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not parser.parse_args().verify_only:
        generate()
    verify()
