"""Package R19A with collision ABI 12 and the existing R19 Jog 25 input DLL."""
from collections import Counter
import re

import build_profile as r19
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R19A.lsp"
LOADER = "C3D_Load_1_86_2_L27_R19A.lsp"
PRODUCT = "1.86.2-COLLISION-R19A"
PACKAGE = "C3DMOVE_R19A"
EXAMPLE, ROLLER, CUSTOM = r19.EXAMPLE, r19.ROLLER, r19.CUSTOM
BLANK = "C3DEX18_BLANK.dxf"
FIXTURES = r19.FIXTURES + (BLANK,)
GUIDE = "JOG_2022_R19A.txt"
JOG_DLL, JOG_FUNCTIONS, JOG_INFO = r19.JOG_DLL, r19.JOG_FUNCTIONS, r19.JOG_INFO
COLLISION_DLL = "C3D_Collision_12.dll"
COLLISION_FUNCTIONS = {name.replace("_11", "_12") for name in r19.COLLISION_FUNCTIONS} | {
    "C3D_CI22_PREFLIGHT_12"}
FIX_REQUIRED = ("c3d-profilep-preflight", "c3d-profilep-diagnostic", "c3d-profilep-accept-refs",
                "c3d-profilep-fixture", "c3d-profilep-reference-p", "c3d-rts-strict-fixture")
PROFILE_REQUIRED = r19.PROFILE_REQUIRED + FIX_REQUIRED


def _lf(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def _brand(text):
    text = re.sub(r"R19(?![A-Z0-9])", "R19A", text)
    text = text.replace(r19.COLLISION_DLL, COLLISION_DLL).replace("Collision 11", "Collision 12")
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_11\b", r"\1_12", text)


def _loader(previous, original, core):
    text = replace_one(_brand(_lf(previous)), "build_profile.py", "build_profile_fix.py")
    text = replace_one(text, "*c3d-l27-r19-file*", "*c3d-l27-r19a-file*")
    text = replace_one(text, '"C3DEX18C_CUSTOM.DXF"', f'"C3DEX18C_CUSTOM.DXF" "{BLANK.upper()}"')
    text = replace_one(text, "c:C3DPROFILEBUILD c3d-r19-active",
                       f"c:C3DPROFILEBUILD {' '.join(FIX_REQUIRED)} c3d-r19-active")
    hint = "빈 mm 도면에서 비원형 캠 예제 생성 C3DPROFILEBUILD"
    text = replace_one(text, hint, f"{hint} ({BLANK})")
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
    raise ValueError("Unstable R19A loader size")


def _scripts(base):
    from profile_fix_patch import wire_profile_fix

    original = base[r19.CORE]
    text = _brand(wire_profile_fix(_lf(original)))
    # Only the Lisp release changes. The immutable Jog 25 DLL reports R19.
    text = replace_one(text, '(list "C3D_JOG_25" jb-protocol "L27-R19A")',
                       '(list "C3D_JOG_25" jb-protocol "L27-R19")')
    core = _windows(text)
    lines = core.splitlines()
    if (lines[1] != f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=25".encode()
            or lines[-1] != f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27".encode()
            or COLLISION_DLL not in text or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS):
        raise ValueError("Unexpected R19A core markers or native exports")
    ready = re.findall(rb"\(foreach ci-fn '\(([^()]*)\)", core)
    if len(ready) != 1 or _symbols(ready[0]) != COLLISION_FUNCTIONS:
        raise ValueError("R19A readiness must require all collision ABI 12 functions")
    loader = _loader(base[r19.LOADER], original, core)
    required = r19._required(base[r19.LOADER]) | {name.encode() for name in FIX_REQUIRED}
    if (r19._required(loader) != required or CORE.encode() not in loader or LOADER.encode() not in loader
            or any(name.upper().encode() not in loader for name in FIXTURES)):
        raise ValueError("R19A sibling loader is incomplete")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", core.lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R19A release function {name.decode()}")
    return {CORE: core, LOADER: loader}


def render_profile_fix():
    """Render the hotfix independently of compiled binaries and prior archives."""
    return _scripts(r19.render_profile())


def _collision():
    # Reuse the PE architecture and export checks with the new assembly path.
    data = r19._module(COLLISION_DLL, COLLISION_FUNCTIONS)
    if (b"C3D_Collision_12\0" not in data or
            any(tag.encode("utf-16le") not in data for tag in ("PRISM", "TRACK", "BUILT", "EMPTY", "REFS "))):
        raise ValueError("Expected collision ABI 12 with profile preflight replies")
    return data


def package_files():
    """Collect the full R19A release without depending on C3D_Collision_11.dll."""
    parts = render_profile_fix()
    parts["native2022/" + JOG_DLL] = r19._module(JOG_DLL, JOG_FUNCTIONS)
    parts["native2022/" + COLLISION_DLL] = _collision()
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R19A\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR19A=true\n"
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
                       (ROLLER, parts[ROLLER]), (CUSTOM, parts[CUSTOM]), (BLANK, parts[BLANK]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        # Existing standalone copies of the R19 examples may contain user edits.
        if name not in r19.FIXTURES or not target.exists():
            target.write_bytes(data)
            target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R19A release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
