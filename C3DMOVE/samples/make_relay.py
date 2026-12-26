"""Build and independently verify the three-slider relay example in millimetres."""
from argparse import ArgumentParser
from itertools import combinations
from math import sqrt

import ezdxf
from ezdxf.acis import api
from ezdxf.math import Matrix44, Vec3

if __package__:
    from .make_models import MOVE, ROOT, STOP, Prism, box
    from .make_push import FOLLOW
    from .verify_solids import bounds, check, close, probe, rebuild
else:
    from make_models import MOVE, ROOT, STOP, Prism, box
    from make_push import FOLLOW
    from verify_solids import bounds, check, close, probe, rebuild


TARGET = ROOT / "C3DEX10_RELAY.dxf"
SLIDERS = (
    ("C3DEX10_A", "C3D_MOVE", (0, 0, 0), MOVE, 4,
     Prism(((0, 0), (32, 0), (32, 4), (0, 20)), 0, 10)),
    ("C3DEX10_B", "C3D_FOLLOW", (26, 12, 0), FOLLOW, 3, box(0, 0, 8, 20, 10)),
    ("C3DEX10_C", "C3D_TAIL", (24, 24, 0), (172, 108, 237), 200,
     Prism(((0, 21), (21, 0), (21, 24), (0, 24)), 0, 10)),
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
    box(48, 26, 5, 22, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (0, 0, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (53, 48, 10)
    # Keep the full stroke, from X=-2 to X=54, in view.
    doc.set_modelspace_vport(height=66, center=(26, 24), dxfattribs={"flags": 0})
    doc.saveas(TARGET)


def read_prism(entity, origin, expected_bounds, volume, slope=None):
    """Check ACIS topology and measure the serialized inclined face in WCS."""
    solid = rebuild(entity).translate(origin)
    bounds(solid, expected_bounds)
    close(solid.Volume(), volume, "Prism volume")
    body, = api.load_dxf(entity)
    shell, = body.lumps()[0].shells()
    mesh, = api.mesh_from_body(body)
    check(len(shell.faces()) == 6, "Expected a six-face prism")
    ramps = []
    for face, normal, vertices in zip(shell.faces(), mesh.face_normals(), mesh.faces_as_vertices(), strict=True):
        loop, = face.loops()
        check(len(loop.coedges()) == 4, "Expected a quadrilateral")
        for edge in loop.coedges():
            mate = edge.partner_coedge
            check(mate.partner_coedge is edge and edge.edge is mate.edge and edge.sense != mate.sense
                  and edge.next_coedge.prev_coedge is edge and edge.prev_coedge.next_coedge is edge,
                  "Broken or misoriented ACIS coedge")
        if sum(abs(v) > 1.e-8 for v in normal) > 1:
            ramps.append((normal, [p + Vec3(origin) for p in vertices]))
    if slope is None:
        check(not ramps, "Box has an inclined face")
    else:
        (normal, vertices), = ramps
        outward, intercept = slope
        check(normal.isclose(outward.normalize()), "Wrong inclined face normal")
        for p in vertices:
            close(outward.dot(p), intercept, "Inclined plane")
    return solid


def verify():
    doc = ezdxf.readfile(TARGET)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (0, 0, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (53, 48, 10),
          "Unexpected drawing units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.center.isclose((26, 24, 0)) and view.dxf.direction.isclose((0, 0, 1)),
          "Expected top view centered on the stroke")
    close(view.dxf.height, 66, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 4 and len(refs) == 3, "Expected three sliders and one fixed stop")
    pieces = []
    expected = (
        ((0, 0, 0, 32, 20, 10), 3840, (Vec3(1, 2, 0), 40)),
        ((26, 12, 0, 34, 32, 10), 1600, None),
        ((24, 24, 0, 45, 48, 10), 2835, (Vec3(-1, -1, 0), -69)),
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
    stop = read_prism(wall, (0, 0, 0), (48, 26, 0, 53, 48, 10), 1100)
    print(f"C3D_STOP {wall.dxf.handle} RGB={STOP}")
    a, b, c = pieces
    # Forward pickup at A=10 then 16, terminal wall at 22. On the reverse
    # pass, C moves left from its original pose and picks up B, then A.
    for ax, by, cx in ((0, 12, 24), (9, 12, 24), (10, 12, 24), (12, 13, 24),
                       (16, 15, 24), (18, 16, 25), (22, 18, 27), (18, 18, 27),
                       (0, 12, 21), (0, 7, 16), (-2, 6, 15)):
        moved = a.translate((ax, 0, 0)), b.translate((0, by-12, 0)), c.translate((cx-24, 0, 0))
        for left, right in combinations((*moved, stop), 2):
            common = left.intersect(right)
            check(common.isValid(), "Invalid OpenCascade intersection")
            close(sum(s.Volume() for s in common.Solids()), 0, "Unintended penetration")
        first, middle, last = moved
        close(first.distance(middle), (26 + 2*by - 40 - ax)/sqrt(5), "A-B separation")
        close(middle.distance(last), (cx + 45 - 34 - by - 20)/sqrt(2), "B-C separation")
        close(last.distance(stop), 27 - cx, "C-wall separation")
        print(f"  A.X={ax}, B.Y={by}, C.X={cx} passed")
    # Deliberately suppress the corresponding follower to verify each contact.
    probe(a, b, x=11, volume=2.5)
    probe(b.translate((0, 4, 0)), c, volume=5)
    probe(c, stop, x=4, volume=220)
    print(f"{TARGET.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawing")
    if not cli.parse_args().verify_only:
        generate()
    verify()
