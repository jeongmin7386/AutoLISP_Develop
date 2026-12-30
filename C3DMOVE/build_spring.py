"""Package the R18 spring-return cam trial with Jog 24 and collision ABI 10."""
from collections import Counter
import re
from struct import unpack_from

import build_cam as r17
from build import ROOT, replace_one
from build_lever import _required
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R18.lsp"
LOADER = "C3D_Load_1_86_2_L27_R18.lsp"
PRODUCT = "1.86.2-COLLISION-R18"
PACKAGE = "C3DMOVE_R18"
EXAMPLE = "C3DEX17_SPRING.dxf"
ROLLER = "C3DEX17B_SPRING_ROLLER.dxf"
FIXTURES = r17.FIXTURES + (EXAMPLE, ROLLER)
GUIDE = "JOG_2022_R18.txt"
JOG_DLL = "C3D_JogInput_24.dll"
JOG_FUNCTIONS = {name.replace("_23", "_24") for name in r17.JOG_FUNCTIONS}
JOG_INFO = ("C3D_JOG_24", "ACAD2022", "L27-R18")
COLLISION_DLL = "C3D_Collision_10.dll"
COLLISION_FUNCTIONS = {name.replace("_9", "_10") for name in r17.COLLISION_FUNCTIONS}
SPRING_REQUIRED = ("c:C3DSPRINGTEST", "c:C3DSPRINGPREP", "c:C3DSPRINGSET", "c:C3DSPRINGBUILD",
                   "c3d-r18-solve", "c3d-r18-run", "c3d-r18-dimensions", "c3d-r18-demo",
                   "c3d-r18-active", "c3d-r18-start", "c3d-r18-receipt", "c3d-r18-result",
                   "c3d-r18-check", "c3d-r18-show-args", "c3d-springp-scene",
                   "c3d-springp-layout", "c3d-springp-command-p")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R17", "R18").replace(r17.COLLISION_DLL, COLLISION_DLL)
    text = text.replace(r17.JOG_DLL, JOG_DLL).replace("L27-R12", "L27-R18")
    text = text.replace("INPUT-ABI=23", "INPUT-ABI=24").replace("DLL 23]", "DLL 24]")
    text = text.replace("DLL v23이", "DLL v24가")
    text = re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_23\b", r"\1_24", text)
    text = text.replace("Collision 9", "Collision 10")
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_9\b", r"\1_10", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_cam.py", "build_spring.py")
    text = replace_one(text, "*c3d-l27-r17-file*", "*c3d-l27-r18-file*")
    text = replace_one(text, '"C3DEX16B_ROLLER.DXF"',
                       f'"C3DEX16B_ROLLER.DXF" "{EXAMPLE.upper()}" "{ROLLER.upper()}"')
    text = replace_one(text, "c:C3DCAMBUILD c3d-r17-solve",
                       f"c:C3DCAMBUILD {' '.join(SPRING_REQUIRED)} c3d-r17-solve")
    text = replace_one(text, "빈 mm 도면에서 캠 예제 생성 C3DCAMBUILD",
                       r"빈 mm 도면에서 캠 예제 생성 C3DCAMBUILD\n스프링 복귀 검사 C3DSPRINGTEST"
                       r" / 예제 17·17B 준비 C3DSPRINGPREP / 사용자 설정 C3DSPRINGSET"
                       r"\n빈 mm 도면에서 스프링 복귀 예제 생성 C3DSPRINGBUILD")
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
    raise ValueError("Unstable R18 loader size")


def _scripts(base):
    from spring_patch import wire_spring

    original = base[r17.CORE]
    protocol = '(list "C3D_JOG_24" jb-protocol "L27-R18")'
    text = wire_spring(_brand(original))
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R18 requires Jog 24 with L27-R18 INFO and collision ABI 10")
    return {CORE: core, LOADER: _loader(base[r17.LOADER], original, core)}


def render_spring():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r17.render_cam())


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"Invalid PE file {name}")
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R18 exports in {name}")
    if name == JOG_DLL and (b"test build R18" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("R18 requires the Jog 24 input DLL")
    if name == COLLISION_DLL and any(tag.encode("utf-16le") not in data
                                     for tag in ("PROFILE", "CYLINDER", "BUILT", "SPRING_FLAT", "SPRING_ROLLER")):
        raise ValueError("R18 requires both spring return models in the collision DLL")
    return data


def package_files():
    """Validate the R18 release without reading any prior release binaries."""
    base = r17.render_cam()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R18 sibling loader is incomplete")
    # Preserve the entire historical loader preflight, not just the latest pair.
    required = _required(base[r17.LOADER]) | {name.lower().encode() for name in SPRING_REQUIRED}
    if _required(parts[LOADER]) != required:
        raise ValueError("R18 loader command list differs from the required set")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", parts[CORE].lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R18 release function {name.decode()}")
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
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R18\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR18=true\n"
        "dotnet build jog -c Release -p:JogR18=true\n"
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
                       (ROLLER, parts[ROLLER]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R18 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
