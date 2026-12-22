"""Build and verify a top-view occlusion fixture with 5 mm of vertical clearance."""
from argparse import ArgumentParser
from math import hypot

import ezdxf

if __package__:
    from .make_models import ROOT, Model, Prism, box, drawing, step
    from .verify_solids import bounds, check, close, load_pair, probe
else:
    from make_models import ROOT, Model, Prism, box, drawing, step
    from verify_solids import bounds, check, close, load_pair, probe


COVER = Model(
    "C3DEX06_COVER",
    moving=(box(0, 0, 10, 10, 10),),
    stop=Prism(((14, -2), (30, -2), (30, 12), (14, 12)), z=15, height=3),
    view_center=(17, 5),
    view_height=40,
)


def verify():
    doc = ezdxf.readfile(ROOT / (COVER.name + ".dxf"))
    viewport, = doc.viewports.get("*Active")
    check(viewport.dxf.center.isclose((17, 5, 0)) and viewport.dxf.direction.isclose((0, 0, 1)),
          "Expected a WCS top view centered on (17, 5)")
    close(viewport.dxf.height, 40, "Viewport height")

    cube, slab = load_pair(COVER.name)
    bounds(cube, (0, 0, 0, 10, 10, 10))
    bounds(slab, (14, -2, 15, 30, 12, 18))
    close(cube.Volume(), 1000, "Cube volume")
    close(slab.Volume(), 672, "Slab volume")
    probe(cube, slab, gap=hypot(4, 5))
    probe(cube, slab, x=17, gap=5)
    hidden = cube.translate((17, 0, 0)).BoundingBox()
    cover = slab.BoundingBox()
    check(cover.xmin < hidden.xmin < hidden.xmax < cover.xmax
          and cover.ymin < hidden.ymin < hidden.ymax < cover.ymax
          and hidden.zmax < cover.zmin, "Cube should be fully hidden from above at X=17")
    print(f"{COVER.name} verified: full top-view coverage at X=17, 5 mm clearance")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="Check the existing DXF")
    mode.add_argument("--step", action="store_true", help="Also export and check a STEP assembly")
    args = parser.parse_args()
    if not args.verify_only:
        drawing(COVER)
    verify()
    if args.step:
        step(COVER)
