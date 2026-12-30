"""Package R14 rotary contact with the R12 input and R14 collision modules."""
import re
from struct import unpack_from

import build_merge as r13
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R14.lsp"
LOADER = "C3D_Load_1_86_2_L27_R14.lsp"
PRODUCT = "1.86.2-COLLISION-R14"
PACKAGE = "C3DMOVE_R14"
EXAMPLE = "C3DEX13_ROTARY.dxf"
OFFSET_EXAMPLE = "C3DEX13B_OFFSET.dxf"
FIXTURES = r13.FIXTURES + (EXAMPLE, OFFSET_EXAMPLE)
GUIDE = "JOG_2022_R14.txt"
JOG_DLL = r13.JOG_DLL
JOG_FUNCTIONS = r13.JOG_FUNCTIONS
JOG_INFO = r13.JOG_INFO
COLLISION_DLL = "C3D_Collision_8.dll"
COLLISION_FUNCTIONS = {name.replace("_7", "_8") for name in r13.COLLISION_FUNCTIONS} | {"C3D_CI22_LEVER_8"}
ROTARY_REQUIRED = ("c:C3DROTARYTEST", "c:C3DROTARYPREP", "c:C3DROTARYSET", "c3d-r14-layout",
                   "c3d-r14-start", "c3d-r14-solve",
                   "c3d-r14-check", "c3d-r14-run", "c3d-r14-preview", "c3d-r14-verify-pair",
                   "c3d-r14-result", "c3d-r14-commit-guard", "c3d-r14-guard")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R13", "R14").replace("R14은 AutoCAD", "R14는 AutoCAD")
    text = text.replace(r13.COLLISION_DLL, COLLISION_DLL)
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_7\b", r"\1_8", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_merge.py", "build_rotary.py")
    text = replace_one(text, "*c3d-l27-r13-file*", "*c3d-l27-r14-file*")
    text = replace_one(text, '"C3DEX12_MERGE.DXF"',
                       f'"C3DEX12_MERGE.DXF" "{EXAMPLE.upper()}" "{OFFSET_EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DMERGEPREP c3d-r13-solve",
                       f"c:C3DMERGEPREP {' '.join(ROTARY_REQUIRED)} c3d-r13-solve")
    text = replace_one(text, "예제 12 준비 C3DMERGEPREP",
                       r"예제 12 준비 C3DMERGEPREP\n회전 밀기 검사 C3DROTARYTEST / 예제 13 준비 C3DROTARYPREP"
                       r"\n예제 13B 또는 사용자 도면에서 회전 밀기 설정 C3DROTARYSET")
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
    raise ValueError("Unstable R14 loader size")


def render_rotary():
    """Render both Lisp files without requiring compiled modules."""
    from rotary_patch import wire_rotary

    base = r13.render_merge()
    original = base[r13.CORE]
    # The R14 Lisp release reuses the R12 DLL's exact INFO tuple.
    protocol = '(list "C3D_JOG_23" jb-protocol "L27-R12")'
    text = replace_one(_brand(original), "C3D_CI22_BOX_8 C3D_CI22_RAMP_8)",
                       "C3D_CI22_BOX_8 C3D_CI22_RAMP_8 C3D_CI22_LEVER_8)")
    text = wire_rotary(text)
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R14 requires Jog 23 with L27-R12 INFO and collision ABI 8")
    return {CORE: core, LOADER: _loader(base[r13.LOADER], original, core)}


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R14 exports in {name}")
    if name == JOG_DLL and (b"test build R12" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("R14 requires the R12 input DLL")
    # The first internal ABI 8 build exposed LEVER but lacked the three-argument
    # profile reply used to measure offset pivots for C3DROTARYSET.
    if name == COLLISION_DLL and "PROFILE".encode("utf-16le") not in data:
        raise ValueError("R14 requires the LEVER profile reply")
    return data


def package_files():
    """Validate the release, requiring only the two DLLs shipped with R14."""
    parts = render_rotary()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R14 sibling loader is incomplete")
    for name in r13.MERGE_REQUIRED + ROTARY_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R14 release function {name}")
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
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R14\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR14=true\n"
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
                       (OFFSET_EXAMPLE, parts[OFFSET_EXAMPLE]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R14 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
