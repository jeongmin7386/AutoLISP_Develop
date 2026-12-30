"""Package verified drawings with or without the existing L27 bundle.

Rebuild samples with make_models.py (ezdxf 1.4.5, cadquery 2.7.0) and
make_preview.py (Inkscape, Noto Sans CJK KR). Run verify_solids.py and
verify_modes.py. Run this script after the repository's build.py.
"""
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
sys.path.insert(0, str(HERE.parent))
from build import PACKAGE, CORE, LOADER, render


def drag_addon():
    """Keep the read-only fixture and L27 guards identical for both commands."""
    motion = (HERE / "C3D_MotionTest_L27.lsp").read_text(encoding="utf-8-sig")
    shared, marker, _ = motion.partition('\n(princ "\\nC3DBOXDEMO')
    if not marker:
        raise ValueError("Check the motion test startup message")
    dialog = (HERE / "drag_dialog.lsp").read_text(encoding="utf-8-sig")
    return (shared + "\n" + dialog).replace("\n", "\r\n").encode("utf-8-sig")


def write_checked(name, files):
    path = DIST / (name + ".zip")
    with ZipFile(path, "w") as z:
        for member, data in files.items():
            z.writestr(ZipInfo(member), data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        if (z.testzip() or z.namelist() != list(files)
                or any(z.read(k) != v for k, v in files.items())):
            raise ValueError(f"Bad archive: {path}")
    print(f"{path}: {len(files)} files, {path.stat().st_size} bytes")


def package():
    if PACKAGE != "C3DMOVE-1.86.2-L27":
        raise ValueError("These examples require C3DMOVE 1.86.2-L27")
    with ZipFile(DIST / (PACKAGE + ".zip")) as z:
        base = {name: z.read(name) for name in z.namelist()}
    if any(base[name] != data for name, data in render().items()):
        raise ValueError("L27 archive differs from the current core or loader")
    names = ["START_HERE.txt", "Preview.png", "C3D_ExampleMate.lsp", "Imported/SingleAssembly.dxf", "CHECK_2022.txt", "C3D_MotionTest_L27.lsp"]
    drawings = sorted(HERE.glob("C3DEX0[1-5]_*.dxf"))
    if len(drawings) != 5:
        raise ValueError("Five DXF fixtures expected")
    names.extend(p.name for p in drawings)
    names.extend("STEP/" + p.with_suffix(".step").name for p in drawings)
    examples = {"Examples/" + name: (HERE / name).read_bytes() for name in names}
    write_checked(PACKAGE + "-examples", examples)
    write_checked(PACKAGE + "-with-examples", base | examples)

    quick = {name: base[name] for name in (LOADER, CORE, "native2022/C3D_Collision_3.dll")}
    quick["SingleAssembly.dxf"] = examples["Examples/Imported/SingleAssembly.dxf"]
    quick["C3DEX02_OVERLAP.dxf"] = examples["Examples/C3DEX02_OVERLAP.dxf"]
    quick["CHECK_2022.txt"] = (HERE / "CHECK_2022.txt").read_bytes()
    quick["C3D_MotionTest_L27.lsp"] = examples["Examples/C3D_MotionTest_L27.lsp"]
    write_checked("C3DMOVE-L27-Check2022", quick)
    drag = {name: base[name] for name in (LOADER, CORE, "native2022/C3D_Collision_3.dll")}
    drag["C3D_DragTest_L27.lsp"] = drag_addon()
    (DIST / "C3D_DragTest_L27.lsp").write_bytes(drag["C3D_DragTest_L27.lsp"])
    for name in ("DRAG_2022.txt", "C3DEX01_SLIDER.dxf", "C3D_ExampleMate.lsp"):
        drag[name] = (HERE / name).read_bytes()
    write_checked("C3DMOVE-L27-DragTest", drag)


if __name__ == "__main__":
    package()
