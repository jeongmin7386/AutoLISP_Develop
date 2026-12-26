"""Create and check three 1-degree convex cam prisms in editable R2018 DXFs.

Lengths are millimetres. The serialized ACIS faces, not the smooth design
curves, determine the actual contact positions. Run with ezdxf 1.4.5 and
CadQuery 2.7 on Python 3.12.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
from math import cos, hypot, pi, radians, sin, sqrt

import ezdxf
from ezdxf.acis import api
from ezdxf.acis.mesh import lump_from_mesh
from ezdxf.math import Matrix44

if __package__:
    from .make_cam import common_volume, cylinder, read_cylinder
    from .make_models import MOVE, ROOT, STOP, Prism, box
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import bounds, check, close, rebuild
else:
    from make_cam import common_volume, cylinder, read_cylinder
    from make_models import MOVE, ROOT, STOP, Prism, box
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import bounds, check, close, rebuild


@dataclass(frozen=True)
class Example:
    name: str
    home: float
    peak: float
    peak_angle: int
    roller: bool = False

    @property
    def path(self):
        return ROOT / (self.name + ".dxf")


ELLIPSE = Example("C3DEX18_ELLIPSE", 9, 14, 90)
TRILOBE = Example("C3DEX18B_TRILOBE", 13.9, 16.1, 60, True)
CUSTOM = Example("C3DEX18C_CUSTOM", 10, 14, 140)
EXAMPLES = ELLIPSE, TRILOBE, CUSTOM


def law(angle):
    """Flat follower height and its derivative in mm per radian."""
    t = angle % 360
    if 140 <= t < 180:
        return 14., 0.
    if t >= 320:
        return 10., 0.
    sign = 1 if t < 140 else -1
    phase = pi * (t if t < 140 else t - 180) / 140
    return 12 - sign*2*cos(phase), sign*2*pi*sin(phase)/radians(140)


def rotated(points, angle):
    c, s = cos(radians(angle)), sin(radians(angle))
    return tuple((c*x - s*y, s*x + c*y) for x, y in points)


def profile(example):
    if example == CUSTOM:
        # For CCW rotation, vertical velocity per radian equals world X.
        # Undo the rotation at each contact, then reverse the clockwise loop.
        points = []
        for deg in range(360):
            h, dh = law(deg)
            points.extend(rotated(((dh, h),), -deg))
        return tuple(reversed(points))
    points = []
    for deg in range(360):
        t = radians(deg)
        if example == ELLIPSE:
            points.append((14*cos(t), 9*sin(t)))
        else:
            radius = 12 - 1.1*cos(3*(t - pi/2))
            points.append((radius*cos(t), radius*sin(t)))
    return tuple(points)


def extents(example):
    xs, ys = zip(*profile(example))
    width = 10 if example.roller else 16
    return (min(-width, min(xs)), min(ys), 0), (max(width, max(xs)), 27, 10)


def generate(example):
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, origin, aci, rgb in (
            ("C3DEX18_CAM", "C3D_MOVE", (0, 0, 0), 4, MOVE),
            ("C3DEX18_ROLLER" if example.roller else "C3DEX18_FLAT",
             "C3D_FOLLOW", (0, example.home, 0), 3, FOLLOW)):
        doc.layers.add(layer, color=aci).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        if layer == "C3D_MOVE":
            # Keep the full-precision vertices relative to the pivot. The
            # usual body_from_mesh helper rounds the translation of asymmetric
            # profiles to six significant figures in the SAB transform.
            body = api.Body()
            body.append_lump(lump_from_mesh(Prism(profile(example), 0, 10).mesh()))
            leaf = block.add_3dsolid(dxfattribs={"layer": "0", "color": 0})
            api.export_dxf(leaf, [body])
        elif example.roller:
            cylinder(block, 0., 3.)
        else:
            box(-16, 0, 32, 4, 10).write(block, "0")
        model.add_blockref(name, origin, dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(-10, 25, 20, 2, 10).write(model, "C3D_STOP")
    low, high = extents(example)
    model.dxf.extmin = doc.header["$EXTMIN"] = low
    model.dxf.extmax = doc.header["$EXTMAX"] = high
    doc.set_modelspace_vport(height=54, center=(0, 6), dxfattribs={"flags": 0})
    doc.saveas(example.path)


def read_cam(leaf, example):
    """Check oriented ACIS cap loops and all paired edges after DXF readback."""
    solid = rebuild(leaf)
    body, = api.load_dxf(leaf)
    lump, = body.lumps()
    shell, = lump.shells()
    mesh, = api.mesh_from_body(body)
    check(len(shell.faces()) == 362 and len(mesh.vertices) == 720, "Wrong prism topology")
    top, bottom = [], []
    for face, vertices in zip(shell.faces(), mesh.faces_as_vertices(), strict=True):
        loop, = face.loops()
        for coedge in loop.coedges():
            other = coedge.partner_coedge
            check(other.partner_coedge is coedge and other.edge is coedge.edge
                  and other.sense != coedge.sense and coedge.next_coedge.prev_coedge is coedge
                  and coedge.prev_coedge.next_coedge is coedge, "Broken prism edge")
        if len(vertices) == 360:
            cap = tuple((p.x, p.y) for p in vertices)
            if all(abs(p.z - 10) < 1e-8 for p in vertices):
                top.append(cap)
            else:
                check(all(abs(p.z) < 1e-8 for p in vertices), "Nonplanar bottom")
                bottom.append(cap)
        else:
            check(len(vertices) == 4 and len({(p.x, p.y) for p in vertices}) == 2,
                  "Expected vertical side")
    points, = top
    lower, = bottom
    check(set(points) == set(lower), "Unequal cap profiles")
    reference = profile(example)
    start = min(range(360), key=lambda i: hypot(points[i][0] - reference[0][0],
                                              points[i][1] - reference[0][1]))
    points = points[start:] + points[:start]
    area = 0.
    for i, (x, y) in enumerate(points):
        close(x, reference[i][0], "Sample X")
        close(y, reference[i][1], "Sample Y")
        ax, ay = points[i-2]
        bx, by = points[i-1]
        check((bx-ax)*(y-by) > (by-ay)*(x-bx), "Cam is not strictly convex CCW")
        check(bx*y > by*x, "Cam pivot outside polygon")
        area += (bx*y - by*x)/2
    close(solid.Volume(), area*10, "Prism volume")
    print(f"  360 sides, {solid.Volume():.8f} mm³")
    return solid, points


def read_model(example):
    doc = ezdxf.readfile(example.path)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF errors or repairs")
    model = doc.modelspace()
    check(doc.dxfversion == "AC1032" and doc.units == ezdxf.units.MM
          and len(model) == 3, "Expected three modelspace objects in R2018 mm")
    low, high = extents(example)
    for key, point, expected in (("$EXTMIN", model.dxf.extmin, low),
                                 ("$EXTMAX", model.dxf.extmax, high)):
        check(point.isclose(expected) and point.isclose(doc.header[key]), "Incorrect extents")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")

    def leaf(name, layer, origin, aci, rgb):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        entity, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Incorrect insert")
        check(entity.dxf.layer == "0" and entity.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == aci, "Incorrect insert color")
        print(f"  {name} {ref.dxf.handle}/{entity.dxf.handle} origin={origin}")
        return entity

    cam, points = read_cam(leaf("C3DEX18_CAM", "C3D_MOVE", (0, 0, 0), 4, MOVE), example)
    home = example.home
    origin = (0, home, 0)
    if example.roller:
        follower = read_cylinder(leaf("C3DEX18_ROLLER", "C3D_FOLLOW", origin, 3, FOLLOW)).translate(origin)
        bounds(follower, (-3, home-3, 0, 3, home+3, 10))
        close(follower.Volume(), 90*pi, "Roller volume")
    else:
        plate = leaf("C3DEX18_FLAT", "C3D_FOLLOW", origin, 3, FOLLOW)
        follower = read_prism(plate, origin, (-16, home, 0, 16, home+4, 10), 1280)
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong seat")
    stop = read_prism(wall, (0, 0, 0), (-10, 25, 0, 10, 27, 10), 400)
    print(f"  C3D_STOP {wall.dxf.handle}")
    return cam, points, follower, stop


def roller_height(points):
    # The upper boundary of the offset polygon consists of vertex arcs
    # and translated line segments. Evaluate both at the guide X = 0.
    highest = max(y + sqrt(9-x*x) for x, y in points if abs(x) <= 3)
    distance = float("inf")
    for i, (x, y) in enumerate(points):
        u, v = points[i-1]
        dx, dy = x-u, y-v
        if dx < 0:
            nx = dy/hypot(dx, dy)
            if x + 3*nx <= 0 <= u + 3*nx:
                highest = max(highest, v - (u + 3*nx)*dy/dx - 3*dx/hypot(dx, dy))
    # Independently verify the nearest point of each original segment.
    for i, (x, y) in enumerate(points):
        u, v = points[i-1]
        dx, dy = x-u, y-v
        t = min(1., max(0., ((highest-v)*dy - u*dx)/(dx*dx + dy*dy)))
        distance = min(distance, hypot(u+t*dx, v+t*dy-highest))
    close(distance, 3, "Cam to roller center")
    return highest


def verify(example):
    print(example.path.name)
    cam, points, follower, seat = read_model(example)
    heights, gaps = [], []
    for step in range(721):
        angle = step/2
        loop = rotated(points, angle)
        if example.roller:
            height = roller_height(loop)
        else:
            check(all(abs(x) < 16 for x, y in loop), "Contact off the plate")
            height = max(y for x, y in loop)
            a = radians(angle)
            reference = hypot(14*sin(a), 9*cos(a)) if example == ELLIPSE else law(angle)[0]
            check(-1e-8 <= reference - height < 0.0007, "Excess chord error")
            if example == CUSTOM and step % 2 == 0:
                close(height, reference, "Custom lift law")
        heights.append(height)
        gap = 25 - height - (3 if example.roller else 4)
        gaps.append(gap)
        check(gap > 0 and max(y for x, y in loop) <= 14.000001, "Seat touched")
        if angle in (0, 37.5, example.peak_angle, 245.5):
            moving = cam.rotate((0, 0, 0), (0, 0, 1), angle)
            driven = follower.translate((0, height-example.home, 0))
            close(moving.distance(driven), 0, "Lost contact")
            close(driven.distance(seat), gap, "Seat clearance")
            common_volume(moving, driven, 0.)
            if angle == example.peak_angle:
                # Probe the same pose with a deliberate gap and penetration.
                check(moving.distance(driven.translate((0, .25, 0))) > .249, "No release")
                overlap = moving.intersect(driven.translate((0, -.25, 0)))
                check(overlap.isValid() and sum(s.Volume() for s in overlap.Solids()) > 0.,
                      "Missing interference")
            print(f"  {angle:5.1f} deg  Y={height:.8f}  seat gap={gap:.8f} mm")
    close(heights[0], example.home, "Starting contact")
    close(heights[-1], example.home, "Full return")
    close(heights[2*example.peak_angle], example.peak, "Peak lift")
    close(max(heights), example.peak, "Upper bound")
    close(min(gaps), 5.9 if example.roller else 7, "Minimum seat clearance")
    if example == TRILOBE:
        for step in range(481):
            close(heights[step], heights[step+240], "Three-lobe periodicity")
    print("  DXF audit, ACIS readback, full-turn contacts and OpenCascade probes passed.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawings")
    args = cli.parse_args()
    for item in EXAMPLES:
        if not args.verify_only:
            generate(item)
        verify(item)
