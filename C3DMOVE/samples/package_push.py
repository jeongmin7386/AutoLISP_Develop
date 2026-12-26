"""Assemble the two R8 download names from one checked trial archive."""
from pathlib import Path
import re
from shutil import copyfile
from struct import unpack_from
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from build_push import (CORE, LOADER, JOG_DLL, JOG_FUNCTIONS, COLLISION_DLL,
                        COLLISION_FUNCTIONS, render_push)
from samples.package import write_checked
from samples.package_jog import windows

PACKAGE = "C3DMOVE-L27-Jog2022-R8"
FIXTURES = ("C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf", "C3DEX07_PUSH.dxf")


def _symbols(data):
    return {s.decode("ascii") for s in re.findall(rb"\bC3D_(?:JOG|PV|CI22)_[A-Z]+_R?\d+\b", data)}


def package_files():
    """Validate and collect the release in memory without publishing it."""
    parts = render_push()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader
            or CORE not in loader or "C3DEX07_PUSH.DXF" not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader):
        raise ValueError("R8 sibling loader is incomplete")
    if _symbols(parts[CORE]) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("Unexpected R8 core DLL references")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        data = (ROOT / ".build/out" / name).read_bytes()
        offset, = unpack_from("<I", data, 0x3C)
        if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
            raise ValueError(f"Expected x64 R8 exports in {name}")
        if name == JOG_DLL and (b"test build R8" not in data or "L27-R8".encode("utf-16le") not in data):
            raise ValueError("Expected the R8 input DLL build identity")
        parts["native2022/" + name] = data
    for name in FIXTURES:
        parts[name] = (HERE / name).read_bytes()
    parts["START_HERE.txt"] = windows((HERE / "JOG_2022_R8.txt").read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R8\n"
        "R8 uses C3D_Collision_6.dll and C3D_JogInput_18.dll.\n"
        "The expected input INFO reply is C3D_JOG_18 / ACAD2022 / L27-R8.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR8=true\n"
        "dotnet build jog -c Release -p:JogR8=true\n"
        "Expected .build/out/C3D_Collision_6.dll and .build/out/C3D_JogInput_18.dll\n"
    )
    for folder in ("jog", "native"):
        for source in sorted((ROOT / folder).iterdir()):
            if source.suffix in (".cs", ".csproj"):
                parts[f"Source/{folder}/{source.name}"] = source.read_bytes()
    return parts


def package():
    parts = package_files()
    source = ROOT / "dist" / (PACKAGE + ".zip")
    source.parent.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = source.read_bytes()
    for name in (source.name, "C3DMOVE_R8.zip"):
        target = ROOT.parent / name
        copyfile(source, target)
        if target.read_bytes() != archive:
            raise ValueError(f"R8 release copy differs from {source}")
        target.chmod(0o644)
        print(target)


if __name__ == "__main__":
    package()
