"""Package R19B with collision ABI 13 and the existing R19 Jog 25 input DLL."""
from collections import Counter
import re

import build_profile_fix as r19a
from build_profile import _module, _required
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R19B.lsp"
LOADER = "C3D_Load_1_86_2_L27_R19B.lsp"
PRODUCT = "1.86.2-COLLISION-R19B"
PACKAGE = "C3DMOVE_R19B"
EXAMPLE = "C3DEX19_FLAT.dxf"
ROLLER = "C3DEX19B_ROLLER.dxf"
LIGHT = "C3DEX19C_LIGHT.dxf"
BLANK = r19a.BLANK
NEW_FIXTURES = (EXAMPLE, ROLLER, LIGHT)
FIXTURES = r19a.FIXTURES + NEW_FIXTURES
GUIDE = "JOG_2022_R19B.txt"
JOG_DLL, JOG_FUNCTIONS, JOG_INFO = r19a.JOG_DLL, r19a.JOG_FUNCTIONS, r19a.JOG_INFO
COLLISION_DLL = "C3D_Collision_13.dll"
COLLISION_FUNCTIONS = {name.replace("_12", "_13") for name in r19a.COLLISION_FUNCTIONS} | {
    "C3D_CI22_PRIME_13", "C3D_CI22_SAMPLEAT_13"}
PERF_REQUIRED = ("c3d-r19b-track", "c3d-r19b-start")
PROFILE_REQUIRED = r19a.PROFILE_REQUIRED + PERF_REQUIRED


def _lf(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def _brand(text):
    # Keep all previous c3d-r19-* function names and the original Jog 25 INFO.
    text = text.replace("R19A", "R19B")
    text = text.replace(r19a.COLLISION_DLL, COLLISION_DLL).replace("Collision 12", "Collision 13")
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_12\b", r"\1_13", text)


def _loader(previous, original, core, helpers):
    text = replace_one(_brand(_lf(previous)), "build_profile_fix.py", "build_profile_perf.py")
    text = replace_one(text, "*c3d-l27-r19a-file*", "*c3d-l27-r19b-file*")
    examples = " ".join(f'"{name.upper()}"' for name in (BLANK,) + NEW_FIXTURES)
    text = replace_one(text, f'"{BLANK.upper()}"', examples)
    text = replace_one(text, "c:C3DPROFILEBUILD c3d-profilep-preflight",
                       f"c:C3DPROFILEBUILD {' '.join(helpers)} c3d-profilep-preflight")
    hint = "예제 18·18B·18C 준비 C3DPROFILEPREP"
    text = replace_one(text, hint, "예제 19·19B·19C 준비 C3DPROFILEPREP (18·18B·18C도 지원)")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    before, after = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {before})", f"({op} jl-count {after})")
    # The sibling locator checks the byte count including the BOM and CRLFs.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        loader = _windows(template.replace("@SIZE@", str(size)))
        if len(loader) == size:
            return loader
        size = len(loader)
    raise ValueError("Unstable R19B loader size")


def _scripts(base):
    from profile_perf_patch import wire_profile_perf

    original = base[r19a.CORE]
    text = _brand(wire_profile_perf(_lf(original)))
    if text.count('(list "C3D_JOG_25" jb-protocol "L27-R19")') != 1:
        raise ValueError("R19B requires the R19 Jog 25 protocol")
    core = _windows(text)
    lines = core.splitlines()
    if (lines[1] != f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=25".encode()
            or lines[-1] != f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27".encode()
            or COLLISION_DLL not in text or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS):
        raise ValueError("Unexpected R19B core markers or native exports")
    ready = re.findall(rb"\(foreach ci-fn '\(([^()]*)\)", core)
    if len(ready) != 1 or _symbols(ready[0]) != COLLISION_FUNCTIONS:
        raise ValueError("R19B readiness must require all collision ABI 13 functions")
    # Register every helper that actually ships, even when a new optimization
    # adds a private entry point. Keep a fixed floor for the two public hooks.
    helpers = re.findall(r"^[ \t]*\(defun\s+(c3d-r19b-[^\s()]+)", text.lower(), re.M)
    if not set(PERF_REQUIRED).issubset(helpers):
        raise ValueError("R19B core must include track and start helpers")
    loader = _loader(base[r19a.LOADER], original, core, helpers)
    required = _required(base[r19a.LOADER]) | {name.encode() for name in helpers}
    if (_required(loader) != required or CORE.encode() not in loader or LOADER.encode() not in loader
            or any(name.upper().encode() not in loader for name in FIXTURES)):
        raise ValueError("R19B sibling loader is incomplete")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", core.lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R19B release function {name.decode()}")
    return {CORE: core, LOADER: loader}


def render_profile_perf():
    """Render the hotfix independently of compiled binaries and prior archives."""
    return _scripts(r19a.render_profile_fix())


def _collision():
    # Reuse the PE architecture and export checks with the new assembly path.
    data = _module(COLLISION_DLL, COLLISION_FUNCTIONS)
    tags = ("PRISM", "TRACK", "BUILT", "EMPTY", "REFS ", "TRACK:", "TRACK_STALE")
    if b"C3D_Collision_13\0" not in data or any(tag.encode("utf-16le") not in data for tag in tags):
        raise ValueError("Expected collision ABI 13 with cached profile queries")
    return data


def package_files():
    """Collect the full R19B release without depending on C3D_Collision_12.dll."""
    parts = render_profile_perf()
    parts["native2022/" + JOG_DLL] = _module(JOG_DLL, JOG_FUNCTIONS)
    parts["native2022/" + COLLISION_DLL] = _collision()
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R19B\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR19B=true\n"
        "dotnet build jog -c Release -p:JogR19=true\n"
        f"Expected .build/out/{COLLISION_DLL} and .build/out/{JOG_DLL}\n"
    )
    for folder in ("jog", "native"):
        for source in sorted((ROOT / folder).iterdir()):
            if source.suffix in (".cs", ".csproj"):
                parts[f"Source/{folder}/{source.name}"] = source.read_bytes()
    return parts


def package():
    parts = package_files()
    DIST.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = DIST / (PACKAGE + ".zip")
    for name, data in ((archive.name, archive.read_bytes()), (EXAMPLE, parts[EXAMPLE]),
                       (ROLLER, parts[ROLLER]), (LIGHT, parts[LIGHT]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R19B release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
