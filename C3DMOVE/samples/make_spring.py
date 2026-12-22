"""Build and verify the flat and roller spring-return examples in millimetres.

Both inserts remain editable ACIS solids. The spring is the return law,
so the drawing has only the eccentric, the follower and a stationary stop.
Run with Python 3.12, ezdxf 1.4.5 and CadQuery 2.7.
"""
from argparse import ArgumentParser
from math import cos, pi, radians, sin, sqrt

import ezdxf
from ezdxf.math import Matrix44

if __package__:
    from .make_cam import common_volume, cylinder, read_cylinder, segment
    from .make_models import MOVE, ROOT, STOP, box
    from .make_push import FOLLOW
    from .make_relay import read_prism
    from .verify_solids import bounds, check, close
else:
    from make_cam import common_volume, cylinder, read_cylinder, segment
    from make_models import MOVE, ROOT, STOP, box
    from make_push import FOLLOW
    from make_relay import read_prism
    from verify_solids import bounds, check, close


TARGETS = (ROOT / "C3DEX17_SPRING.dxf", ROOT / "C3DEX17B_SPRING_ROLLER.dxf")


def generate(target, roller):
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 6
    doc.header["$INSBASE"] = (0, 0, 0)
    model = doc.modelspace()

    parts = (
        ("C3DEX17_CAM", "C3D_MOVE", (0, 0, 0), 4, MOVE),
        ("C3DEX17_ROLLER" if roller else "C3DEX17_FLAT", "C3D_FOLLOW", (0, 12 if roller else 10, 0), 3, FOLLOW),
    )
    for name, layer, origin, color, rgb in parts:
        doc.layers.add(layer, color=color).rgb = rgb
        block = doc.blocks.new(name, base_point=(0, 0, 0))
        block.block_record.dxf.units = ezdxf.units.MM
        if layer == "C3D_MOVE":
            cylinder(block, 5., 10.)
        elif roller:
            cylinder(block, 0., 3.)
        else:
            box(-8, 0, 16, 4, 10).write(block, "0")
        model.add_blockref(name, origin, dxfattribs={"layer": layer})
    doc.layers.add("C3D_STOP", color=30).rgb = STOP
    box(-9, 23, 18, 2, 10).write(model, "C3D_STOP")
    model.dxf.extmin = doc.header["$EXTMIN"] = (-9, -10, 0)
    model.dxf.extmax = doc.header["$EXTMAX"] = (15, 25, 10)
    doc.set_modelspace_vport(height=54, center=(0, 5), dxfattribs={"flags": 0})
    doc.saveas(target)


def read_pair(target, roller):
    """Audit the saved drawing before recovering its three OpenCascade solids."""
    doc = ezdxf.readfile(target)
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, "DXF audit errors or repairs")
    model = doc.modelspace()
    check(doc.dxfversion == "AC1032" and doc.units == ezdxf.units.MM
          and tuple(model.dxf.extmin) == tuple(doc.header["$EXTMIN"]) == (-9, -10, 0)
          and tuple(model.dxf.extmax) == tuple(doc.header["$EXTMAX"]) == (15, 25, 10),
          "Wrong DXF version, units or extents")
    view, = doc.viewports.get("*Active")
    check(view.dxf.direction.isclose((0, 0, 1)) and view.dxf.center.isclose((0, 5, 0)),
          "Expected a top view centered on the full stroke")
    close(view.dxf.height, 54, "Viewport height")
    refs = list(model.query("INSERT"))
    wall, = model.query("3DSOLID")
    check(len(refs) == 2 and len(model) == 3, "Expected two inserts and one stop")

    def read_leaf(name, layer, origin, color, rgb):
        ref, = (r for r in refs if r.dxf.name == name)
        block = doc.blocks[name]
        leaf, = block
        check(block.block.dxf.flags == 0 and block.block.dxf.base_point.is_null
              and block.block_record.dxf.units == ezdxf.units.MM and not ref.attribs
              and tuple(ref.matrix44()) == tuple(Matrix44.translate(*origin)), "Wrong insert transform")
        check(leaf.dxf.layer == "0" and leaf.dxf.color == 0 and ref.dxf.layer == layer
              and ref.dxf.color == 256 and doc.layers.get(layer).rgb == rgb
              and doc.layers.get(layer).color == color, "Wrong insert color")
        print(f"  {name} {ref.dxf.handle}/{leaf.dxf.handle} origin={origin}")
        return leaf

    cam = read_cylinder(read_leaf("C3DEX17_CAM", "C3D_MOVE", (0, 0, 0), 4, MOVE))
    bounds(cam, (-5, -10, 0, 15, 10, 10))
    close(cam.Volume(), 1000 * pi, "Eccentric volume")
    if roller:
        leaf = read_leaf("C3DEX17_ROLLER", "C3D_FOLLOW", (0, 12, 0), 3, FOLLOW)
        follower = read_cylinder(leaf).translate((0, 12, 0))
        bounds(follower, (-3, 9, 0, 3, 15, 10))
        close(follower.Volume(), 90 * pi, "Roller volume")
    else:
        leaf = read_leaf("C3DEX17_FLAT", "C3D_FOLLOW", (0, 10, 0), 3, FOLLOW)
        follower = read_prism(leaf, (0, 10, 0), (-8, 10, 0, 8, 14, 10), 640)
    check(wall.dxf.layer == "C3D_STOP" and wall.dxf.color == 256
          and doc.layers.get("C3D_STOP").rgb == STOP, "Wrong fixed stop layer")
    stop = read_prism(wall, (0, 0, 0), (-9, 23, 0, 9, 25, 10), 360)
    print(f"  C3D_STOP {wall.dxf.handle}")
    return cam, follower, stop


def verify_motion(cam, follower, stop, roller):
    """Check tangency and the selected upper contact branch over one full turn."""
    home = 12 if roller else 10
    low, high = (8, 18) if roller else (5, 15)
    heights, clearances = [], []
    # The top of a circular cam is always over the 16-wide plate. For a
    # roller the upper tangent solution has a vertical separation >= 12.
    for deg in range(361):
        angle = radians(deg)
        x, h = 5 * cos(angle), 5 * sin(angle)
        y = h + (sqrt(13**2 - x*x) if roller else 10)
        heights.append(y)
        moving = cam.rotate((0, 0, 0), (0, 0, 1), deg)
        driven = follower.translate((0, y-home, 0))
        center = moving.Center()
        close(center.x, x, "Cam X")
        close(center.y, h, "Cam Y")
        if roller:
            close((driven.Center() - center).Length, 13, "Roller tangency")
            check(driven.Center().y > center.y, "Wrong contact branch")
        else:
            span = driven.BoundingBox()
            check(span.xmin < center.x < span.xmax, "Tip outside flat follower")
            close(span.ymin - center.y, 10, "Plate tangency")
        close(moving.distance(driven), 0., "Return stroke lost contact")
        clearance = driven.distance(stop)
        clearances.append(clearance)
        close(clearance, 23 - y - (3 if roller else 4), "Follower-to-stop clearance")
        close(moving.distance(stop), 13 - h, "Cam-to-stop clearance")
        if deg % 15 == 0:
            common_volume(moving, driven, 0.)
            common_volume(moving, stop, 0.)
            common_volume(driven, stop, 0.)
        if deg % 90 == 0:
            print(f"  {deg:3d} deg  Y={y:.8f}  stop gap={clearance:.8f} mm")
    for measured, expected in zip(heights[::90], (home, high, home, low, home), strict=True):
        close(measured, expected, "Cardinal angle")
    check(all((v > u) == (i < 90 or i >= 270) and u != v
              for i, (u, v) in enumerate(zip(heights, heights[1:]))), "Nonmonotonic return")
    close(min(clearances), 2 if roller else 4, "Minimum stop clearance")

    # Deliberately displace the follower at peak lift in both directions
    # to distinguish real contact from a separated or penetrating pair.
    peak = cam.rotate((0, 0, 0), (0, 0, 1), 90)
    close(peak.distance(follower.translate((0, high-home+.25, 0))), .25, "Forced separation")
    if roller:
        d = 13 - .25
        chord = (d*d + 10**2 - 3**2) / (2*d)
        area = segment(10, chord) + segment(3, d-chord)
    else:
        area = segment(10, 10-.25)
    common_volume(peak, follower.translate((0, high-home-.25, 0)), 10 * area)


def verify(target, roller):
    print(target.name)
    verify_motion(*read_pair(target, roller), roller)
    print("  DXF audit, ACIS topology and full-turn OpenCascade checks passed.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Read the existing drawings")
    args = cli.parse_args()
    if not args.verify_only:
        for is_roller, path in zip((False, True), TARGETS, strict=True):
            generate(path, is_roller)
    for is_roller, path in zip((False, True), TARGETS, strict=True):
        verify(path, is_roller)
