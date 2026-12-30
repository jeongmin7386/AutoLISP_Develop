"""Render the R16 three-lever trial using the R15 release and existing DLLs."""
from collections import Counter
import re

import build_mixed as r15
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R16.lsp"
LOADER = "C3D_Load_1_86_2_L27_R16.lsp"
PRODUCT = "1.86.2-COLLISION-R16"
PACKAGE = "C3DMOVE_R16"
EXAMPLE = "C3DEX15_LEVER.dxf"
FIXTURES = r15.FIXTURES + (EXAMPLE,)
GUIDE = "JOG_2022_R16.txt"
JOG_DLL = r15.JOG_DLL
JOG_FUNCTIONS = r15.JOG_FUNCTIONS
JOG_INFO = r15.JOG_INFO
COLLISION_DLL = r15.COLLISION_DLL
COLLISION_FUNCTIONS = r15.COLLISION_FUNCTIONS
LEVER_REQUIRED = ("c:C3DLEVERTEST", "c:C3DLEVERPREP", "c:C3DLEVERSET", "c3d-r16-solve",
                  "c3d-r16-start", "c3d-r16-run", "c3d-r16-layout", "c3d-r16-check",
                  "c3d-r16-preview", "c3d-r16-verify-pair", "c3d-r16-result",
                  "c3d-r16-commit-guard", "c3d-r16-guard")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    return text.replace("R15", "R16").replace("R16는 AutoCAD", "R16은 AutoCAD")


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_mixed.py", "build_lever.py")
    text = replace_one(text, "*c3d-l27-r15-file*", "*c3d-l27-r16-file*")
    text = replace_one(text, '"C3DEX14_MIXED.DXF"', f'"C3DEX14_MIXED.DXF" "{EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DMIXEDSET c3d-r15-solve",
                       f"c:C3DMIXEDSET {' '.join(LEVER_REQUIRED)} c3d-r15-solve")
    text = replace_one(text, "사용자 설정 C3DMIXEDSET",
                       r"사용자 설정 C3DMIXEDSET\n회전 레버 3개 직접 접촉 검사 C3DLEVERTEST"
                       r" / 예제 15 준비 C3DLEVERPREP / 사용자 설정 C3DLEVERSET")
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
    raise ValueError("Unstable R16 loader size")


def _scripts(base):
    from lever_patch import wire_lever

    original = base[r15.CORE]
    # The R16 Lisp release reuses the R12 DLL's exact INFO tuple.
    protocol = '(list "C3D_JOG_23" jb-protocol "L27-R12")'
    text = wire_lever(_brand(original))
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R16 must retain Jog 23 with L27-R12 INFO and collision ABI 8")
    return {CORE: core, LOADER: _loader(base[r15.LOADER], original, core)}


def render_lever():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r15.render_mixed())


def _required(loader):
    entries = re.findall(rb"\(foreach jl-command '\(([^()]*)\)", loader.lower())
    if len(entries) != 1:
        raise ValueError("Expected a single loader command list")
    return set(entries[0].split())


def package_files():
    """Reuse all verified R15 binaries, native sources and build instructions."""
    base = r15.package_files()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R16 sibling loader is incomplete")
    # Preserve the entire historical loader preflight, not just the latest pair.
    required = _required(base[r15.LOADER]) | {name.lower().encode() for name in LEVER_REQUIRED}
    if _required(parts[LOADER]) != required:
        raise ValueError("R16 loader command list differs from the required set")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", parts[CORE].lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R16 release function {name.decode()}")
    if b"(defun c3d-r12g-test-stage " not in parts[CORE]:
        raise ValueError("Missing R12A diagnostics")
    parts.update((key, data) for key, data in base.items()
                 if key not in (r15.CORE, r15.LOADER, "START_HERE.txt"))
    parts[EXAMPLE] = (ROOT / "samples" / EXAMPLE).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    return parts


def package():
    parts = package_files()
    DIST.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = DIST / (PACKAGE + ".zip")
    for name, data in ((archive.name, archive.read_bytes()), (EXAMPLE, parts[EXAMPLE]),
                       (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R16 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
