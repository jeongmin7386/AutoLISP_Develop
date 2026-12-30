"""Build and audit a single anonymous assembly with two instances of one solid."""
from argparse import ArgumentParser

import ezdxf
from ezdxf.math import Matrix44

from make_models import MOVE, STOP, ROOT, box
from verify_solids import bounds, check, close, rebuild

TARGET = ROOT / "Imported" / "SingleAssembly.dxf"


def generate():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$INSBASE"] = (0, 0, 0)
    doc.layers.add("C3D_MOVE", color=4).rgb = MOVE
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    cube = doc.blocks.new("C3D_CUBE_10")
    cube.block_record.dxf.units = ezdxf.units.MM
    box(0, 0, 10, 10, 10).write(cube, "0")

    assembly = doc.blocks.new_anonymous_block()
    assembly.block_record.dxf.units = ezdxf.units.MM
    for x, layer in ((0, "C3D_MOVE"), (8, "C3D_STOP")):
        assembly.add_blockref(cube.name, (x, 0, 0), dxfattribs={"layer": layer})
    model = doc.modelspace()
    model.add_blockref(assembly.name, (0, 0, 0))
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, 0, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (18, 10, 10)
    doc.set_modelspace_vport(height=23, center=(9, 5))
    TARGET.parent.mkdir(exist_ok=True)
    doc.saveas(TARGET)


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    check(doc.units == ezdxf.units.MM and tuple(doc.header["$EXTMIN"]) == (0, 0, 0)
          and tuple(doc.header["$EXTMAX"]) == (18, 10, 10), "Unexpected units or extents")
    viewport, = doc.viewports.get("*Active")
    check(viewport.dxf.center.isclose((9, 5, 0)) and viewport.dxf.direction.isclose((0, 0, 1)),
          "Expected a centered WCS top view")
    root, = doc.modelspace()
    check(root.dxftype() == "INSERT" and tuple(root.matrix44()) == tuple(Matrix44()),
          "Expected one identity INSERT")
    assembly = doc.blocks[root.dxf.name]
    check(assembly.name.startswith("*U") and assembly.block.dxf.flags == 1,
          "Expected a local anonymous block")
    first, second = assembly
    check(first.dxf.name == second.dxf.name == "C3D_CUBE_10", "Expected a shared definition")
    leaf, = doc.blocks[first.dxf.name]
    cube = rebuild(leaf)
    close(cube.Volume(), 1000, "Shared cube volume")
    instances = []
    for ref, x, color in ((first, 0, MOVE), (second, 8, STOP)):
        check(ref.dxftype() == "INSERT" and doc.layers.get(ref.dxf.layer).rgb == color,
              "Expected a colored nested INSERT")
        world = ref.matrix44() @ root.matrix44()
        check(tuple(world) == tuple(Matrix44.translate(x, 0, 0)), "Incorrect nested transform")
        solid = cube.translate(tuple(world.origin))
        bounds(solid, (x, 0, 0, x + 10, 10, 10))
        instances.append(solid)
        print(f"{assembly.name}  {root.dxf.handle}/{ref.dxf.handle}/{leaf.dxf.handle}  X={x} mm")
    common = instances[0].intersect(instances[1])
    check(common.isValid(), "Invalid solid intersection")
    close(common.Volume(), 200, "Nested interference")
    print(f"OpenCascade overlap {common.Volume():g} mm³")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not parser.parse_args().verify_only:
        generate()
    verify()
