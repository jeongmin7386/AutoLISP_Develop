"""Generate and verify the analytic eccentric cam and its two followers.

Use ezdxf 1.4.5 and CadQuery 2.7. The R2018 files encode ACIS as binary
SAB, version 21800. A circle is a unit-ratio ellipse and a cylinder is a
zero-angle cone. Neither the ACIS boundary nor its verification uses facets.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from math import acos, asin, cos, degrees, hypot, inf, pi, radians, sin, sqrt

import cadquery as cq
import ezdxf
from ezdxf.acis import api, entities as acis
from ezdxf.acis.const import Tags
from ezdxf.acis.sab import parse_sab
from ezdxf.math import Matrix44, Vec3
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.gp import gp_Ax3, gp_Cylinder, gp_Dir, gp_Pnt

if __package__:
    from .make_models import MOVE, ROOT, STOP, box
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import bounds, check, close
else:
    from make_models import MOVE, ROOT, STOP, box
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import bounds, check, close


TARGETS = (ROOT / "C3DEX16_CAM.dxf", ROOT / "C3DEX16B_ROLLER.dxf")
Z = Vec3(0, 0, 1)


def circular_section(out, center, radius):
    # SAB ellipse parameters include the unbounded parameter interval.
    out.write_loc_vec3(center)
    out.write_dir_vec3(Z)
    out.write_dir_vec3(Vec3(radius, 0, 0))
    out.write_double(1.)
    out.write_interval(inf)
    out.write_interval(inf)


class Circle(acis.Curve):
    type = "ellipse-curve"

    def __init__(self, center, radius):
        self.center, self.radius = center, radius

    def write_data(self, exporter):
        circular_section(exporter, self.center, self.radius)

    def evaluate(self, param):
        return self.center + Vec3(cos(param), sin(param), 0) * self.radius


class Cylinder(acis.Surface):
    type = "cone-surface"

    def __init__(self, origin, radius):
        self.origin, self.radius = origin, radius

    def write_data(self, exporter):
        circular_section(exporter, self.origin, self.radius)
        exporter.write_double(0.)  # sine of half-angle
        exporter.write_double(1.)  # cosine of half-angle
        exporter.write_double(self.radius)
        exporter.write_bool(False, "reversed", "forward")
        super().write_data(exporter)  # infinite U and V intervals


def cylinder(space, x, radius):
    """Three outward faces, two circular edges, one closed shell."""
    body, lump, shell = acis.Body(), acis.Lump(), acis.Shell()
    body.append_lump(lump)
    lump.append_shell(shell)
    side = acis.Face()
    side.surface = Cylinder(Vec3(x, 0, 0), radius)
    shell.append_face(side)
    for z in (10., 0.):
        center = Vec3(x, 0, z)
        cap = acis.Face()
        cap.surface = acis.Plane()
        cap.surface.origin = center
        cap.sense = z == 0  # both planes have +Z normal, reverse the bottom
        shell.append_face(cap)

        # Each periodic curve has a single seam vertex shared by its ends.
        edge, vertex = acis.Edge(), acis.Vertex()
        edge.curve = Circle(center, radius)
        edge.start_vertex = edge.end_vertex = vertex
        edge.start_param, edge.end_param = -pi, pi
        vertex.edge = edge
        vertex.point = acis.Point()
        vertex.point.location = center - Vec3(radius, 0, 0)
        vertex.ref_count = 2

        rim, disk = acis.Coedge(), acis.Coedge()
        rim.edge = disk.edge = edge
        rim.sense, disk.sense = not cap.sense, cap.sense
        edge.coedge = rim
        rim.add_partner_coedge(disk)
        for face, coedge in ((side, rim), (cap, disk)):
            loop = acis.Loop()
            loop.set_coedges([coedge])
            face.append_loop(loop)
    solid = space.add_3dsolid(dxfattribs={"layer": "0", "color": 0})
    api.export_dxf(solid, [body])


def parts(roller):
    yield "C3DEX16_CAM", "C3D_MOVE", (0, 0, 0), MOVE, 4
    yield ("C3DEX16_ROLLER" if roller else "C3DEX16_FLAT"), "C3D_FOLLOW", (0, 14 if roller else 11, 0), FOLLOW, 3


def generate(target, roller):
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, origin, rgb, aci in parts(roller):
        doc.layers.add(layer, color=aci).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        if layer == "C3D_MOVE":
            cylinder(block, 4., 10.)
        elif roller:
            cylinder(block, 0., 3.)
        else:
            box(-8, 0, 16, 4, 10).write(block, "0")
        model.add_blockref(name, origin, dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    wall_y = 19 if roller else 17
    box(-9, wall_y, 18, 4, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (-9, -10, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (14, wall_y + 4, 10)
    doc.set_modelspace_vport(height=48, center=(2.5, (wall_y - 6) / 2), dxfattribs={"flags": 0})
    doc.saveas(target)


def values(record):
    return [token.value for token in record.data]


def read_cylinder(entity):
    """Read the saved analytic records and sew their faces in OpenCascade.

    ezdxf's ordinary high-level reader does not understand conical surfaces
    or elliptical curves. Inspect the raw SAB graph, including the topology,
    instead of reconstructing from the intended dimensions.
    """
    check(entity.dxftype() == "3DSOLID" and entity.sab, "Missing cylinder SAB")
    sab = parse_sab(entity.sab)
    records = sab.entities
    expected = {"asmheader": 1, "body": 1, "lump": 1, "shell": 1, "face": 3,
                "cone-surface": 1, "plane-surface": 2, "loop": 4, "coedge": 4,
                "edge": 2, "ellipse-curve": 2, "vertex": 2, "point": 2, "End-of-ASM-data": 1}
    check(sab.header.version == 21800 and Counter(e.name for e in records) == expected,
          "Unexpected SAB version or cylinder record counts")
    body, = sab.bodies
    lump = values(body)[1]
    shell = values(lump)[2]
    check(lump.name == "lump" and values(lump)[3] is body and shell.name == "shell"
          and values(shell)[5] is lump and values(body)[3].is_null_ptr, "Broken solid hierarchy")
    side = values(shell)[3]
    top = values(side)[1]
    bottom = values(top)[1]
    check(values(bottom)[1].is_null_ptr and len({side, top, bottom}) == 3, "Broken face chain")
    for face in (side, top, bottom):
        row = values(face)
        check(face.name == "face" and row[3] is shell and row[6] == (face is bottom)
              and not row[7], "Invalid face orientation")

    def circle(record, wall=False):
        schema = [Tags.POINTER, Tags.LOCATION_VEC, Tags.DIRECTION_VEC, Tags.DIRECTION_VEC,
                  Tags.DOUBLE, Tags.BOOL_FALSE, Tags.BOOL_FALSE]
        if wall:
            schema.extend([Tags.DOUBLE] * 3 + [Tags.BOOL_FALSE] * 5)
        check(record.name == ("cone-surface" if wall else "ellipse-curve")
              and [t.tag for t in record.data] == schema, "Invalid circular record")
        row = values(record)
        radius = row[3][0]
        check(row[2] == (0., 0., 1.) and radius > 0. and row[3] == (radius, 0., 0.)
              and row[4] == 1., "Expected a circle normal to +Z")
        if wall:
            check(row[7:10] == [0., 1., radius], "Nonzero taper or inconsistent radius")
        return row[1], radius

    origin, radius = circle(values(side)[5], wall=True)
    rims = [values(side)[2]]
    rims.append(values(rims[0])[1])
    check(rims[0] is not rims[1] and values(rims[1])[1].is_null_ptr, "Expected two side loops")
    faces, centers = [], []
    for cap, rim in zip((top, bottom), rims, strict=True):
        cap_loop = values(cap)[2]
        check(values(cap_loop)[1].is_null_ptr, "Unexpected hole in disk")
        first, second = values(rim)[2], values(cap_loop)[2]
        for loop, owner, half, partner in ((rim, side, first, second), (cap_loop, cap, second, first)):
            row = values(half)
            check(loop.name == "loop" and values(loop)[3] is owner and half.name == "coedge"
                  and row[1] is half and row[2] is half and row[3] is partner
                  and row[4] is values(partner)[4] and row[5] != values(partner)[5]
                  and row[6] is loop and row[8].is_null_ptr, "Broken circular coedge")
        edge = values(first)[4]
        row = values(edge)
        check(edge.name == "edge" and row[1] is row[3] and row[2] == -pi and row[4] == pi
              and row[5] is first and not row[7] and values(second)[5] == (cap is bottom),
              "Circular edge is not a full oriented turn")
        center, r = circle(row[6])
        centers.append(center)
        vertex = row[1]
        point = values(vertex)[3]
        check(vertex.name == "vertex" and values(vertex)[1] is edge and values(vertex)[2] == 2
              and point.name == "point" and values(point)[1] == (center[0] - r, center[1], center[2]),
              "Bad periodic seam")
        plane = values(cap)[5]
        check(plane.name == "plane-surface" and values(plane)[1:4] == [center, (0., 0., 1.), (1., 0., 0.)]
              and r == radius and center[:2] == origin[:2], "Inconsistent end cap")
        face = cq.Face.makeFromWires(cq.Wire.makeCircle(r, center, (0, 0, 1)))
        if cap is bottom:
            face.wrapped.Reverse()
        faces.append(face)
    height = centers[0][2] - centers[1][2]
    check(centers[1] == origin and height > 0., "Bad cylinder height")
    axis = gp_Ax3(gp_Pnt(*origin), gp_Dir(0, 0, 1))
    side_face = BRepBuilderAPI_MakeFace(gp_Cylinder(axis, radius), 0., 2 * pi, 0., height).Face()
    sewn = cq.Shell.makeShell([cq.Face(side_face), *faces])
    check(sewn.Closed() and sewn.isValid(), "OpenCascade could not close cylinder")
    solid = cq.Solid.makeSolid(sewn)
    check(solid.isValid() and sorted(f.geomType() for f in solid.Faces()) == ["CYLINDER", "PLANE", "PLANE"],
          "Invalid reconstructed cylinder")
    close(solid.Volume(), pi * radius**2 * height, "Cylinder volume")
    return solid


def segment(radius, chord):
    return radius**2 * acos(chord / radius) - chord * sqrt(radius**2 - chord**2)


def common_volume(first, second, expected):
    common = first.intersect(second)
    check(common.isValid(), "OpenCascade intersection failed")
    close(sum(s.Volume() for s in common.Solids()), expected, "Overlap volume")


def verify_motion(cam, follower, stop, roller):
    home, minimum, maximum = (14, sqrt(153), 16) if roller else (11, 10, 13)

    def contact(y):
        # The roller axis is on X=0. Its centre distance at tangency is 10+3.
        return asin((y*y - 153) / (8*y) if roller else (y - 10) / 4)

    start, end = contact(home), contact(maximum)
    poses = [(0., home), (start / 2, home), (start, home),
             (contact(home+1), home+1), (end, maximum),
             (start, maximum), (0., maximum), (start, home), (0., minimum)]
    for angle, y in poses:
        moving = cam.rotate((0, 0, 0), (0, 0, 1), degrees(angle))
        driven = follower.translate((0, y-home, 0))
        for a, b in combinations((moving, driven, stop), 2):
            common_volume(a, b, 0.)
        x, h = 4 * cos(angle), 4 * sin(angle)
        clearance = hypot(x, y - h) - 13 if roller else y - h - 10
        close(moving.distance(driven), clearance, "Cam-to-follower clearance")
        close(driven.distance(stop), maximum - y, "Follower-to-stop clearance")
        close(moving.distance(stop), (19 if roller else 17) - h - 10, "Cam-to-stop clearance")
        print(f"  A={degrees(angle):.8f} deg B.Y={y:.8f} passed")
    # At 30° the entire penetration chord is within the flat plate.
    # A blocked follower cuts a circular segment or a disk lens.
    angle = radians(30)
    h = 4 * sin(angle)
    if roller:
        dist = hypot(4 * cos(angle), home - h)
        chord = (dist**2 + 10**2 - 3**2) / (2 * dist)
        area = segment(10, chord) + segment(3, dist - chord)
    else:
        check(4 * cos(angle) + sqrt(100 - (home - h)**2) < 8, "Segment extends beyond the plate")
        area = segment(10, home - h)
    common_volume(cam.rotate((0, 0, 0), (0, 0, 1), degrees(angle)), follower, area * 10)
    common_volume(follower.translate((0, 3, 0)), stop, 10 * segment(3, 2) if roller else 160)


def verify(target, roller):
    doc = ezdxf.readfile(target)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    wall_y = 19 if roller else 17
    check(doc.dxfversion == "AC1032" and doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (-9, -10, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (14, wall_y + 4, 10),
          "Unexpected version, drawing units or extents")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(model) == 3 and len(refs) == 2, "Expected two inserts and one fixed stop")
    pieces = []
    for name, layer, origin, rgb, aci in parts(roller):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Wrong insert transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == aci, "Wrong insert color")
        if name == "C3DEX16_FLAT":
            piece = read_prism(leaf, origin, (-8, 11, 0, 8, 15, 10), 640)
        else:
            piece = read_cylinder(leaf).translate(origin)
            bounds(piece, (-6, -10, 0, 14, 10, 10) if name == "C3DEX16_CAM" else (-3, 11, 0, 3, 17, 10))
        print(f"{name} {ref.dxf.handle}/{leaf.dxf.handle} origin={origin} volume={piece.Volume():.8f} mm³")
        pieces.append(piece)
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong fixed stop color")
    stop = read_prism(wall, (0, 0, 0), (-9, wall_y, 0, 9, wall_y + 4, 10), 720)
    print(f"C3D_STOP {wall.dxf.handle} volume={stop.Volume():.8f} mm³")
    verify_motion(*pieces, stop, roller)
    print(f"{target.name} passed DXF audit, ACIS topology and OpenCascade checks.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawings")
    args = cli.parse_args()
    for is_roller, path in zip((False, True), TARGETS, strict=True):
        if not args.verify_only:
            generate(path, is_roller)
        verify(path, is_roller)
