"""Package the R17 cam and roller trial with Jog 23 and collision ABI 9."""
from collections import Counter
import re
from struct import unpack_from

import build_lever as r16
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R17.lsp"
LOADER = "C3D_Load_1_86_2_L27_R17.lsp"
PRODUCT = "1.86.2-COLLISION-R17"
PACKAGE = "C3DMOVE_R17"
EXAMPLE = "C3DEX16_CAM.dxf"
ROLLER = "C3DEX16B_ROLLER.dxf"
FIXTURES = r16.FIXTURES + (EXAMPLE, ROLLER)
GUIDE = "JOG_2022_R17.txt"
JOG_DLL = r16.JOG_DLL
JOG_FUNCTIONS = r16.JOG_FUNCTIONS
JOG_INFO = r16.JOG_INFO
COLLISION_DLL = "C3D_Collision_9.dll"
COLLISION_FUNCTIONS = {name.replace("_8", "_9") for name in r16.COLLISION_FUNCTIONS} | {
    "C3D_CI22_CYLINDER_9", "C3D_CI22_SAMPLE_9"}
CAM_REQUIRED = ("c:C3DCAMTEST", "c:C3DCAMPREP", "c:C3DCAMSET", "c:C3DCAMBUILD",
                "c3d-r17-solve", "c3d-r17-start", "c3d-r17-run", "c3d-r17-layout",
                "c3d-r17-check", "c3d-r17-preview", "c3d-r17-verify-pair",
                "c3d-r17-result", "c3d-r17-commit-guard", "c3d-r17-guard",
                "c3d-pin-slide-config", "c3d-pin-slide-state", "c3d-pin-slide-wall",
                "c3d-camp-scene")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R16", "R17").replace(r16.COLLISION_DLL, COLLISION_DLL)
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_8\b", r"\1_9", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_lever.py", "build_cam.py")
    text = replace_one(text, "*c3d-l27-r16-file*", "*c3d-l27-r17-file*")
    text = replace_one(text, '"C3DEX15_LEVER.DXF"', f'"C3DEX15_LEVER.DXF" "{EXAMPLE.upper()}" "{ROLLER.upper()}"')
    text = replace_one(text, "c:C3DLEVERSET c3d-r16-solve",
                       f"c:C3DLEVERSET {' '.join(CAM_REQUIRED)} c3d-r16-solve")
    text = replace_one(text, "사용자 설정 C3DLEVERSET",
                       r"사용자 설정 C3DLEVERSET\n편심 캠과 팔로워 접촉 검사 C3DCAMTEST"
                       r" / 예제 16·16B 준비 C3DCAMPREP / 사용자 설정 C3DCAMSET"
                       r"\n빈 mm 도면에서 캠 예제 생성 C3DCAMBUILD")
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
    raise ValueError("Unstable R17 loader size")


def _scripts(base):
    from cam_patch import wire_cam

    original = base[r16.CORE]
    # The R17 Lisp release reuses the R12 DLL's exact INFO tuple.
    protocol = '(list "C3D_JOG_23" jb-protocol "L27-R12")'
    text = replace_one(_brand(original), "C3D_CI22_RAMP_9 C3D_CI22_LEVER_9)",
                       "C3D_CI22_RAMP_9 C3D_CI22_LEVER_9 C3D_CI22_CYLINDER_9 C3D_CI22_SAMPLE_9)")
    text = wire_cam(text)
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R17 requires Jog 23 with L27-R12 INFO and collision ABI 9")
    return {CORE: core, LOADER: _loader(base[r16.LOADER], original, core)}


def render_cam():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r16.render_lever())


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"Invalid PE file {name}")
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R17 exports in {name}")
    if name == JOG_DLL and (b"test build R12" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("R17 requires the R12 input DLL")
    if name == COLLISION_DLL and any(tag.encode("utf-16le") not in data
                                     for tag in ("PROFILE", "CYLINDER", "BUILT")):
        raise ValueError("R17 requires the LEVER profile, CYLINDER and SAMPLE replies")
    return data


def package_files():
    """Validate the R17 release without reading any prior release binaries."""
    base = r16.render_lever()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R17 sibling loader is incomplete")
    # Preserve the entire historical loader preflight, not just the latest pair.
    required = r16._required(base[r16.LOADER]) | {name.lower().encode() for name in CAM_REQUIRED}
    if r16._required(parts[LOADER]) != required:
        raise ValueError("R17 loader command list differs from the required set")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", parts[CORE].lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R17 release function {name.decode()}")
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
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R17\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR17=true\n"
        "dotnet build jog -c Release -p:JogR12=true\n"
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
            raise ValueError(f"R17 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
