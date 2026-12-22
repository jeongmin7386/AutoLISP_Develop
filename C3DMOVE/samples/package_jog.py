"""Build the separate 2022 R7 trial. Never modify the original L27 archive."""
from pathlib import Path
import re
from struct import unpack_from
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from build_orbit import CORE, LOADER, JOG_DLL, JOG_FUNCTIONS, COLLISION_DLL, COLLISION_FUNCTIONS, render_orbit
from samples.package import write_checked

PACKAGE = "C3DMOVE-L27-Jog2022-R7"


def windows(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig")


def package():
    parts = render_orbit()
    assert set(parts) == {CORE, LOADER}
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader
            or CORE not in loader or "@LOADER" in loader or "@CORE@" in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader):
        raise ValueError("Trial package is missing the release-specific sibling loader")
    for name in (COLLISION_DLL, JOG_DLL):
        data = (ROOT / ".build/out" / name).read_bytes()
        offset, = unpack_from("<I", data, 0x3C)
        if data[offset:offset+6] != b"PE\x00\x00\x64\x86":
            raise ValueError("Expected an x64 DLL: " + name)
        parts["native2022/" + name] = data
    for data in (parts[CORE], parts["native2022/" + COLLISION_DLL]):
        names = {n.decode("ascii") for n in re.findall(rb"\bC3D_CI22_[A-Z]+_\d+\b", data)}
        if names != COLLISION_FUNCTIONS:
            raise ValueError(f"Unexpected collision functions: {names ^ COLLISION_FUNCTIONS}")
    if parts[CORE].count(b"(defun c:C3DALERTDEMO ") != 1:
        raise ValueError("Missing stationary alert demo")
    for name in (b"c:C3DBISECTTEST", b"c3d-r7-bisect", b"c3d-r7-preview"):
        if parts[CORE].count(b"(defun " + name + b" ") != 1 or name not in parts[LOADER]:
            raise ValueError("Missing R7 bisection function " + name.decode())
    jog = parts["native2022/" + JOG_DLL]
    # Inspect both the core's call sites and the managed LispFunction names.
    for data in (parts[CORE], jog):
        names = {n.decode("ascii") for n in re.findall(rb"\bC3D_(?:JOG|PV)_[A-Z]+_R?\d+\b", data)}
        if names != JOG_FUNCTIONS or len(names) != 14:
            raise ValueError(f"Unexpected Jog functions: {names ^ JOG_FUNCTIONS}")
    if b"test build R7" not in jog or "L27-R7".encode("utf-16le") not in jog:
        raise ValueError("Check the R7 input build identity")
    if parts[CORE].count(b"(defun c:C3DMOVEPREP ") != 1:
        raise ValueError("Expected the built-in example command")
    for fixture in ("C3DEX01_SLIDER.dxf", "C3DEX06_COVER.dxf"):
        parts[fixture] = (HERE / fixture).read_bytes()
    parts["START_HERE.txt"] = windows((HERE / "JOG_2022_R7.txt").read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R7\n"
        "The R7 input DLL is built from Source/jog. Its INFO reply is "
        "C3D_JOG_17 / ACAD2022 / L27-R7. The collision DLL remains at ABI 5.\n"
        "dotnet build native -c Release -p:CollisionR6=true\n"
        "dotnet build jog -c Release\n"
        "Expected .build/out/C3D_Collision_5.dll and .build/out/C3D_JogInput_17.dll\n"
    )
    for folder in ("jog", "native"):
        for source in sorted((ROOT / folder).iterdir()):
            if source.suffix in (".cs", ".csproj"):
                parts["Source/" + folder + "/" + source.name] = source.read_bytes()
    (ROOT / "dist").mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)


if __name__ == "__main__":
    package()
