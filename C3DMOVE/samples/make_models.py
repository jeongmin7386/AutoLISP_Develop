"""Generate the C3DMOVE test drawings. Dimensions are in millimetres."""
from dataclasses import dataclass
from pathlib import Path

import ezdxf
from ezdxf.acis import api
from ezdxf.render.mesh import MeshVertexMerger


ROOT = Path(__file__).resolve().parent
MOVE = (26, 184, 226)
STOP = (248, 119, 53)
GUIDE = (146, 160, 176)


@dataclass(frozen=True)
class Prism:
    outline: tuple
    z: float
    height: float

    def mesh(self):
        # Both cap polygons start at a convex corner, even for the fork.
        bottom = [(x, y, self.z) for x, y in self.outline]
        top = [(x, y, self.z + self.height) for x, y in self.outline]
        mesh = MeshVertexMerger()
        mesh.add_face(reversed(bottom))
        mesh.add_face(top)
        for i in range(len(bottom)):
            j = (i + 1) % len(bottom)
            mesh.add_face((bottom[i], bottom[j], top[j], top[i]))
        diag = mesh.diagnose()
        assert diag.is_closed_surface and diag.is_manifold and diag.volume() > 0
        return mesh

    def write(self, space, layer):
        body = api.body_from_mesh(self.mesh())
        solid = space.add_3dsolid(dxfattribs={"layer": layer, "color": 0 if layer == "0" else 256})
        api.export_dxf(solid, [body])


def box(x, y, width, depth, height):
    return Prism(((x, y), (x + width, y), (x + width, y + depth), (x, y + depth)), 0, height)


def cap(x, radius, height):
    # Twelve planar sides, all points on the same circumcircle.
    xy = [(5, 0), (4, 3), (3, 4), (0, 5), (-3, 4), (-4, 3),
          (-5, 0), (-4, -3), (-3, -4), (0, -5), (3, -4), (4, -3)]
    return Prism(tuple((x + radius * a / 5, radius * b / 5) for a, b in xy), 6, height)


@dataclass(frozen=True)
class Model:
    name: str
    moving: tuple[Prism, ...]
    stop: Prism
    view_center: tuple
    view_height: float
    guide: str = ""


def models():
    cube = (box(0, 0, 10, 10, 10),)
    lever = Prism(((-7, -4), (-4, -7), (4, -7), (12, -4), (54, -4), (57, -1),
                   (57, 1), (54, 4), (12, 4), (4, 7), (-4, 7), (-7, 4)), 0, 6)
    fork = Prism(((0, 0), (34, 0), (34, 5), (6, 5), (6, 19), (34, 19),
                  (34, 24), (0, 24)), 0, 8)
    return [
        Model("C3DEX01_SLIDER", cube, box(20, 0, 10, 10, 10), (15, 5), 27, "line"),
        Model("C3DEX02_OVERLAP", cube, box(8, 0, 10, 10, 10), (9, 5), 25, "line"),
        Model("C3DEX03_THIN", (box(0, 0, .1, 100, 10),), box(.4, 0, .1, 100, 10),
              (.25, 99.6), 1.5),
        Model("C3DEX04_ARM", (lever, cap(0, 5, 3), cap(48, 3, 5)), box(31, 26, 8, 8, 7),
              (25, 15), 61, "circle"),
        Model("C3DEX05_FORK", (fork,), box(18, 8, 24, 8, 8), (21, 12), 39),
    ]


def drawing(model):
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 4
    doc.header["$INSBASE"] = (0, 0, 0)
    for layer, index, color in (("C3D_MOVE", 4, MOVE), ("C3D_STOP", 30, STOP),
                                ("C3D_GUIDE", 8, GUIDE)):
        doc.layers.add(layer, color=index).rgb = color

    msp = doc.modelspace()
    block = doc.blocks.new(model.name, base_point=(0, 0, 0))
    block.block_record.dxf.units = ezdxf.units.MM
    for shape in model.moving:
        shape.write(block, "0")
    msp.add_blockref(model.name, (0, 0, 0), dxfattribs={"layer": "C3D_MOVE"})
    model.stop.write(msp, "C3D_STOP")
    bounds = ezdxf.math.BoundingBox()
    for part in [*model.moving, model.stop]:
        bounds.extend(part.mesh().vertices)
    if model.guide == "line":
        ends = ((15, -5, 0), (15, 15, 0))
        msp.add_line(*ends, dxfattribs={"layer": "C3D_GUIDE"})
        bounds.extend(ends)
    elif model.guide == "circle":
        msp.add_circle((0, 0, 9), 2.5, dxfattribs={"layer": "C3D_GUIDE"})
    # ezdxf's update_extents skips the header if one corner is the origin.
    msp.dxf.extmin = doc.header["$EXTMIN"] = bounds.extmin
    msp.dxf.extmax = doc.header["$EXTMAX"] = bounds.extmax
    # Zoom the thin-wall case to the selectable top edge, preserving full extents.
    doc.set_modelspace_vport(model.view_height, model.view_center, dxfattribs={"flags": 0})
    doc.saveas(ROOT / (model.name + ".dxf"))


def step(model):
    import cadquery as cq
    from cadquery.occ_impl.exporters.assembly import exportAssembly

    assembly = cq.Assembly(name=model.name)
    for name, color, pieces in [("MOVE", MOVE, model.moving), ("STOP", STOP, [model.stop])]:
        solids = []
        for p in pieces:
            solid = cq.Workplane("XY", origin=(0, 0, p.z)).polyline(list(p.outline)).close().extrude(p.height).val()
            assert solid.isValid() and abs(p.mesh().diagnose().volume() - solid.Volume()) < 1e-6
            solids.append(solid)
        assembly.add(cq.Compound.makeCompound(solids), name=name,
                     color=cq.Color(*(c / 255 for c in color), 1., True))
    target = ROOT / "STEP" / (model.name + ".step")
    target.parent.mkdir(exist_ok=True)
    if not exportAssembly(assembly, str(target)):
        raise RuntimeError(f"STEP export failed for {target}")
    actual = cq.importers.importStep(str(target)).solids().vals()
    expected = sorted(p.mesh().diagnose().volume() for p in [*model.moving, model.stop])
    assert all(s.isValid() for s in actual)
    assert len(actual) == len(expected)
    assert all(abs(v - e) < 1e-6 for v, e in zip(sorted(s.Volume() for s in actual), expected))


if __name__ == "__main__":
    for example in models():
        drawing(example)
        print(example.name, "DXF", flush=True)
    for example in models():
        step(example)
        print(example.name, "STEP", flush=True)
