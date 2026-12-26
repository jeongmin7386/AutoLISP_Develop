"""Generate and audit the R19B cam benchmark drawings in millimetres.

The flat plate and the roller share the C3DEX18C custom support curve.
Only the light comparator changes its angular sampling, from 1 to 4 degrees.
Run with ezdxf 1.4.5 and CadQuery 2.7 on Python 3.12.
"""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from math import cos, hypot, radians

import ezdxf
from ezdxf.acis import api
from ezdxf.acis.mesh import lump_from_mesh
from ezdxf.math import Matrix44

if __package__:
    from .make_cam import common_volume, cylinder, read_cylinder
    from .make_models import GUIDE, MOVE, ROOT, STOP, Prism, box
    from .make_profile import CUSTOM, law, profile, read_cam, roller_height, rotated
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import bounds, check, close, rebuild
else:
    from make_cam import common_volume, cylinder, read_cylinder
    from make_models import GUIDE, MOVE, ROOT, STOP, Prism, box
    from make_profile import CUSTOM, law, profile, read_cam, roller_height, rotated
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import bounds, check, close, rebuild


@dataclass(frozen=True)
class Example:
    name: str
    step: int = 1
    roller: bool = False

    @property
    def path(self):
        return ROOT / (self.name + ".dxf")

    @property
    def home(self):
        return 13 if self.roller else 10

    @property
    def follower(self):
        return "C3DEX18_ROLLER" if self.roller else "C3DEX18_FLAT"


EXAMPLES = (Example("C3DEX19_FLAT"), Example("C3DEX19B_ROLLER", roller=True),
            Example("C3DEX19C_LIGHT", step=4))
PIVOT = (0, 0, 10.02)
DATUM = ((14.5, 0, 10.02), (16, 0, 10.02))


def ring(example):
    # CCW custom profile starts at 359 degrees. The light variant must keep
    # the zero, 140, 180 and 320 degree support samples exactly.
    return profile(CUSTOM)[example.step-1::example.step]


def extent(example):
    points = ring(example)
    lo = min(x for x, _ in points) if example.roller else -16
    return (lo, -14, 0), (16, 27, PIVOT[2])


def generate(example):
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()
    for name, layer, y, aci, color in (
            ("C3DEX18_CAM", "C3D_MOVE", 0, 4, MOVE),
            (example.follower, "C3D_FOLLOW", example.home, 3, FOLLOW)):
        doc.layers.add(layer, color=aci).rgb = color
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        if layer == "C3D_MOVE":
            # Store full binary coordinates directly in the prism, so no
            # rounded SAB translation can move the rotor relative to its pin.
            body = api.Body()
            body.append_lump(lump_from_mesh(Prism(ring(example), 0, 10).mesh()))
            entity = block.add_3dsolid(dxfattribs={"layer": "0", "color": 0})
            api.export_dxf(entity, [body])
        elif example.roller:
            cylinder(block, 0., 3.)
        else:
            box(-16, 0, 32, 4, 10).write(block, "0")
        model.add_blockref(name, (0, y, 0), dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(-10, 25, 20, 2, 10).write(model, "C3D_STOP")

    # Add references last so all three solid paths match example 18C.
    doc.layers.add("C3D_GUIDE", color=8).rgb = GUIDE
    refs = {"layer": "C3D_GUIDE", "thickness": 0.0}
    model.add_circle(PIVOT, .65, dxfattribs=refs)
    model.add_line(*DATUM, dxfattribs=refs)
    low, high = extent(example)
    model.dxf.extmin = doc.header["$EXTMIN"] = low
    model.dxf.extmax = doc.header["$EXTMAX"] = high
    doc.set_modelspace_vport(height=54, center=(0, 6), dxfattribs={"flags": 0})
    doc.saveas(example.path)


def drawing(example):
    doc = ezdxf.readfile(example.path)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF errors or repairs")
    model = doc.modelspace()
    check(doc.dxfversion == "AC1032" and doc.units == ezdxf.units.MM and
          Counter(e.dxftype() for e in model) == {"INSERT": 2, "3DSOLID": 1, "LINE": 1, "CIRCLE": 1},
          "Expected three bodies and two references")
    low, high = extent(example)
    for key, loaded, expected in (("$EXTMIN", model.dxf.extmin, low),
                                  ("$EXTMAX", model.dxf.extmax, high)):
        check(loaded.isclose(expected) and loaded.isclose(doc.header[key]), "Wrong model extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.direction.isclose((0, 0, 1)) and view.dxf.center.isclose((0, 6, 0))
          and view.dxf.height == 54, "Wrong initial view")
    pin, = model.query("CIRCLE")
    axis, = model.query("LINE")
    check(pin.dxf.center.isclose(PIVOT) and pin.dxf.radius == .65 and
          axis.dxf.start.isclose(DATUM[0]) and axis.dxf.end.isclose(DATUM[1]), "Guide positions")
    check(doc.layers.get("C3D_GUIDE").rgb == GUIDE and
          all(g.dxf.owner == model.layout_key and g.dxf.layer == "C3D_GUIDE" and
              g.dxf.thickness == 0 and g.dxf.color == 256 and g.dxf.extrusion.isclose((0, 0, 1))
              for g in (pin, axis)), "Unexpected guide type, thickness or owner")

    def leaf(name, layer, y, rgb):
        ref, = (r for r in model.query("INSERT") if r.dxf.name == name)
        block = doc.blocks[name]
        solid, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null and
              block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs and
              tuple(ref.matrix44()) == tuple(Matrix44.translate(0, y, 0)), "Unexpected insert pose")
        check(solid.dxftype() == "3DSOLID" and solid.dxf.layer == "0" and solid.dxf.color == 0
              and ref.dxf.layer == layer and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb,
              "Unexpected block leaf or color")
        return solid, ref.dxf.handle + "/" + solid.dxf.handle

    cam, a = leaf("C3DEX18_CAM", "C3D_MOVE", 0, MOVE)
    follower, b = leaf(example.follower, "C3D_FOLLOW", example.home, FOLLOW)
    seat, = model.query("3DSOLID")
    check((a, b, seat.dxf.handle) == ("34/33", "3B/3A", "3E") and seat.dxf.layer == "C3D_STOP"
          and doc.layers.get("C3D_STOP").rgb == STOP, "Unexpected drawing identities")
    print(f"{example.path.name}  {a} {b} {seat.dxf.handle}  guides {pin.dxf.handle} {axis.dxf.handle}")
    return cam, follower, seat



def read_light(leaf, example):
    """Validate the two 90-vertex caps and paired side faces directly."""
    cam = rebuild(leaf)
    body, = api.load_dxf(leaf)
    lump, = body.lumps()
    shell, = lump.shells()
    mesh, = api.mesh_from_body(body)
    check(len(shell.faces()) == 92 and len(mesh.vertices) == 180, "Wrong light topology")
    loops = {}
    for face, vertices in zip(shell.faces(), mesh.faces_as_vertices(), strict=True):
        loop, = face.loops()
        for edge in loop.coedges():
            mate = edge.partner_coedge
            check(mate.partner_coedge is edge and edge.edge is mate.edge
                  and edge.sense != mate.sense, "Broken light coedge")
        xy = tuple((v.x, v.y) for v in vertices)
        if len(xy) == 90:
            z, = {v.z for v in vertices}
            loops[z] = xy
        else:
            check(len(xy) == 4 and len(set(xy)) == 2, "Expected vertical prism side")
    check(set(loops) == {0, 10} and set(loops[0]) == set(loops[10]), "Mismatched caps")
    expected = ring(example)
    points = loops[10]
    offset = points.index(expected[0])
    points = points[offset:] + points[:offset]
    check(points == expected, "Light example must be the exact four-degree subset")
    close(cam.Volume(), 5*sum(points[i-1][0]*y - points[i-1][1]*x for i, (x,y) in enumerate(points)),
          "Light cam volume")
    return cam, points


def verify(example):
    cam_leaf, follower_leaf, stop_leaf = drawing(example)
    if example.step == 1:
        cam, points = read_cam(cam_leaf, CUSTOM)
        check(points == ring(example), "Unexpected loss of cam precision")
    else:
        cam, points = read_light(cam_leaf, example)
    if example.roller:
        follower = read_cylinder(follower_leaf).translate((0, 13, 0))
        bounds(follower, (-3, 10, 0, 3, 16, 10))
    else:
        follower = read_prism(follower_leaf, (0, 10, 0), (-16, 10, 0, 16, 14, 10), 1280)
    seat = read_prism(stop_leaf, (0, 0, 0), (-10, 25, 0, 10, 27, 10), 400)
    radius = 3 if example.roller else 0
    outer = max(hypot(x,y) for x,y in points)
    close(outer, 14, "Maximum radius")
    check(outer < DATUM[0][0] and PIVOT[2] > 10, "Guide intersects a body")
    minimum, perimeter = float("inf"), 0.
    for i, (x,y) in enumerate(points):
        u,v = points[i-1]
        a,b = points[i-2]
        check((u-a)*(y-v) > (v-b)*(x-u) and u*y > x*v, "Convexity or pivot")
        length = hypot(x-u, y-v)
        perimeter += length
        minimum = min(minimum, (u*y-x*v)/length + radius)
    close(minimum, radius + 10*cos(radians(example.step/2)), "Minimum geometric lift")
    if example.roller:
        # One turn of the roller centre on the offset boundary adds 2*pi*r.
        # That term cancels the cam frame's rotation in world coordinates.
        close(-perimeter/radius, -25.1324222354, "Net roller spin")

    heights, gaps = [], []
    for index in range(721):
        degrees = index/2
        loop = rotated(points, degrees)
        if example.roller:
            # Also checks the nearest point of every real segment.
            height = roller_height(loop)
        else:
            height = max(y for x,y in loop)
            ideal = law(degrees)[0]
            check(-1e-8 <= ideal-height <= .0007*example.step**2, "Flat chord error")
            if degrees % example.step == 0:
                close(height, ideal, "Sampled support law")
        gap = 25-height-(3 if example.roller else 4)
        heights.append(height)
        gaps.append(gap)
        if degrees in (0,70,140):
            moving = cam.rotate((0,0,0), (0,0,1), degrees)
            driven = follower.translate((0,height-example.home,0))
            close(moving.distance(driven), 0, "Loss of contact")
            close(driven.distance(seat), gap, "Seat clearance")
            common_volume(moving, driven, 0.)
    for angle, value in ((0,example.home), (140,14+radius), (180,14+radius),
                         (320,example.home), (360,example.home)):
        close(heights[2*angle], value, "Landmark height")
    expected = 14.779081534 if example.roller else 12 if example.step == 1 else 11.992713725
    close(heights[140], expected, "70-degree reference")
    close(min(heights), minimum, "Lowest contact")
    close(max(heights), 14+radius, "Highest contact")
    close(min(gaps), 5 if example.roller else 7, "Minimum seat clearance")
    print(f"  {len(points)} corners, {cam.Volume():.8f} mm³, Y={minimum:.8f}..{max(heights):.8f}")
    for angle in (0,35,70,90,105,140,180,250,320,360):
        print(f"  {angle:3d} deg  Y={heights[2*angle]:.8f}   seat gap={gaps[2*angle]:.8f} mm")
    print("  DXF references, ACIS readback, 721 positions and OpenCascade checks passed.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Audit saved drawings without regenerating")
    args = cli.parse_args()
    if not args.verify_only:
        for item in EXAMPLES:
            generate(item)
    for item in EXAMPLES:
        verify(item)
