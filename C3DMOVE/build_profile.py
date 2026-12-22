"""Package the R19 profile cam trial with Jog 25 and collision ABI 11."""
from collections import Counter
import re
from struct import unpack_from

import build_spring as r18
from build import ROOT, replace_one
from build_lever import _required
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R19.lsp"
LOADER = "C3D_Load_1_86_2_L27_R19.lsp"
PRODUCT = "1.86.2-COLLISION-R19"
PACKAGE = "C3DMOVE_R19"
EXAMPLE = "C3DEX18_ELLIPSE.dxf"
ROLLER = "C3DEX18B_TRILOBE.dxf"
CUSTOM = "C3DEX18C_CUSTOM.dxf"
FIXTURES = r18.FIXTURES + (EXAMPLE, ROLLER, CUSTOM)
GUIDE = "JOG_2022_R19.txt"
JOG_DLL = "C3D_JogInput_25.dll"
JOG_FUNCTIONS = {name.replace("_24", "_25") for name in r18.JOG_FUNCTIONS}
JOG_INFO = ("C3D_JOG_25", "ACAD2022", "L27-R19")
COLLISION_DLL = "C3D_Collision_11.dll"
COLLISION_FUNCTIONS = {name.replace("_10", "_11") for name in r18.COLLISION_FUNCTIONS} | {
    "C3D_CI22_PRISM_11", "C3D_CI22_TRACK_11", "C3D_CI22_BUILDER_11"}
PROFILE_REQUIRED = ("c:C3DPROFILETEST", "c:C3DPROFILEPREP", "c:C3DPROFILESET", "c:C3DPROFILEBUILD",
                    "c3d-r19-active", "c3d-r19-run", "c3d-r19-dimensions", "c3d-r19-check",
                    "c3d-r19-demo", "c3d-r19-metrics", "c3d-r19-track", "c3d-r19-start",
                    "c3d-r19-sample", "c3d-r19-receipt", "c3d-r19-result", "c3d-r19-safe",
                    "c3d-r19-spin", "c3d-r19-ring", "c3d-r19-reply", "c3d-round-dimensions",
                    "c3d-profilep-layout", "c3d-profilep-scene", "c3d-profilep-command-p",
                    "c3d-profilep-build", "c3d-profilep-input")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R18", "R19").replace("R19은 AutoCAD", "R19는 AutoCAD")
    text = text.replace(r18.JOG_DLL, JOG_DLL).replace("INPUT-ABI=24", "INPUT-ABI=25")
    text = text.replace("DLL 24]", "DLL 25]").replace("DLL v24가", "DLL v25가")
    text = re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_24\b", r"\1_25", text)
    text = text.replace(r18.COLLISION_DLL, COLLISION_DLL).replace("Collision 10", "Collision 11")
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_10\b", r"\1_11", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_spring.py", "build_profile.py")
    text = replace_one(text, "*c3d-l27-r18-file*", "*c3d-l27-r19-file*")
    text = replace_one(text, '"C3DEX17B_SPRING_ROLLER.DXF"',
                       f'"C3DEX17B_SPRING_ROLLER.DXF" "{EXAMPLE.upper()}" "{ROLLER.upper()}" "{CUSTOM.upper()}"')
    text = replace_one(text, "c:C3DSPRINGBUILD c3d-r18-solve",
                       f"c:C3DSPRINGBUILD {' '.join(PROFILE_REQUIRED)} c3d-r18-solve")
    text = replace_one(text, "빈 mm 도면에서 스프링 복귀 예제 생성 C3DSPRINGBUILD",
                       r"빈 mm 도면에서 스프링 복귀 예제 생성 C3DSPRINGBUILD\n비원형 캠 검사 C3DPROFILETEST"
                       r" / 예제 18·18B·18C 준비 C3DPROFILEPREP / 사용자 설정 C3DPROFILESET"
                       r"\n빈 mm 도면에서 비원형 캠 예제 생성 C3DPROFILEBUILD")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    before, after = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {before})", f"({op} jl-count {after})")
    # The sibling locator validates the byte length of this loader.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        result = _windows(template.replace("@SIZE@", str(size)))
        if len(result) == size:
            return result
        size = len(result)
    raise ValueError("Unstable R19 loader size")


def _scripts(base):
    from profile_patch import wire_profile

    original = base[r18.CORE]
    protocol = '(list "C3D_JOG_25" jb-protocol "L27-R19")'
    text = replace_one(_brand(original), "C3D_CI22_SAMPLE_11)",
                       "C3D_CI22_SAMPLE_11 C3D_CI22_PRISM_11 C3D_CI22_TRACK_11 C3D_CI22_BUILDER_11)")
    text = wire_profile(text)
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R19 requires Jog 25 with L27-R19 INFO and collision ABI 11")
    return {CORE: core, LOADER: _loader(base[r18.LOADER], original, core)}


def render_profile():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r18.render_spring())


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"Invalid PE file {name}")
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R19 exports in {name}")
    if name == JOG_DLL and (b"test build R19" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("R19 requires the Jog 25 input DLL")
    if name == COLLISION_DLL and any(tag.encode("utf-16le") not in data
                                     for tag in ("PROFILE", "CYLINDER", "BUILT", "PRISM", "TRACK")):
        raise ValueError("R19 requires the PRISM, TRACK and BUILT replies in the collision DLL")
    return data


def package_files():
    """Validate the R19 scripts, native binaries, sources and examples in memory."""
    base = r18.render_spring()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R19 sibling loader is incomplete")
    # Preserve the entire historical loader preflight, not just the latest pair.
    required = _required(base[r18.LOADER]) | {name.lower().encode() for name in PROFILE_REQUIRED}
    if _required(parts[LOADER]) != required:
        raise ValueError("R19 loader command list differs from the required set")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", parts[CORE].lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R19 release function {name.decode()}")
    if b"(defun c3d-r12g-test-stage " not in parts[CORE]:
        raise ValueError("Missing R12A diagnostics")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        parts["native2022/" + name] = _module(name, symbols)
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R19\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR19=true\n"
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
                       (ROLLER, parts[ROLLER]), (CUSTOM, parts[CUSTOM]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R19 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
