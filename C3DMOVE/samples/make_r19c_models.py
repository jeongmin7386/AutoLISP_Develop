"""Generate and audit the R19C test drawing: the 90-sided cam with a roller.

The R19B set has 360-sided flat and roller models but only a flat 90-sided
one. This fourth combination separates the effect of the facet count from the
effect of the follower type. It reuses the R19B generator unchanged.
Run with ezdxf 1.4.5 and CadQuery 2.7.
"""
from argparse import ArgumentParser
from math import cos, radians

if __package__:
    from .make_benchmark import Example, drawing, generate, read_light, ring
    from .make_cam import common_volume, read_cylinder
    from .make_profile import roller_height, rotated
    from .make_relay import read_prism
    from .verify_solids import bounds, check, close
else:
    from make_benchmark import Example, drawing, generate, read_light, ring
    from make_cam import common_volume, read_cylinder
    from make_profile import roller_height, rotated
    from make_relay import read_prism
    from verify_solids import bounds, check, close

MODEL = Example("C3DEX19D_ROLLER_LIGHT", step=4, roller=True)


def verify(example=MODEL):
    """Read the saved DXF back and check the contact heights it must show."""
    cam_leaf, follower_leaf, stop_leaf = drawing(example)
    cam, points = read_light(cam_leaf, example)
    follower = read_cylinder(follower_leaf).translate((0, example.home, 0))
    bounds(follower, (-3, 10, 0, 3, 16, 10))
    seat = read_prism(stop_leaf, (0, 0, 0), (-10, 25, 0, 10, 27, 10), 400)
    heights = []
    for index in range(721):
        degrees = index/2
        height = roller_height(rotated(points, degrees))
        heights.append(height)
        if degrees in (0, 70, 140):
            moving = cam.rotate((0, 0, 0), (0, 0, 1), degrees)
            driven = follower.translate((0, height - example.home, 0))
            close(moving.distance(driven), 0, "Loss of contact")
            close(driven.distance(seat), 25 - height - 3, "Seat clearance")
            common_volume(moving, driven, 0.)
    check(points == ring(example), "Unexpected cam corners")
    close(heights[0], example.home, "Home height")
    close(heights[280], 17, "Peak height")
    check(heights[720] - example.home < 1e-8, "One turn does not return home")
    lowest = 3 + 10*cos(radians(example.step/2))
    check(lowest - 1e-8 <= min(heights) <= example.home + 1e-8, "Lowest contact")
    print(f"  {len(points)} corners, Y={min(heights):.8f}..{max(heights):.8f}")
    for angle in (0, 70, 140):
        print(f"  {angle:3d} deg  Y={heights[2*angle]:.8f}   seat gap={22 - heights[2*angle]:.8f} mm")
    print("  DXF references, ACIS readback, 721 positions and OpenCascade checks passed.")
    return heights


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--verify-only", action="store_true", help="Audit the saved drawing without regenerating")
    if not cli.parse_args().verify_only:
        generate(MODEL)
    verify()
