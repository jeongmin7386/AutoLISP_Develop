"""Render the R15 lever and slider chain with the verified R14 native modules."""
import build_rotary as r14
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R15.lsp"
LOADER = "C3D_Load_1_86_2_L27_R15.lsp"
PRODUCT = "1.86.2-COLLISION-R15"
PACKAGE = "C3DMOVE_R15"
EXAMPLE = "C3DEX14_MIXED.dxf"
FIXTURES = r14.FIXTURES + (EXAMPLE,)
GUIDE = "JOG_2022_R15.txt"
JOG_DLL = r14.JOG_DLL
JOG_FUNCTIONS = r14.JOG_FUNCTIONS
JOG_INFO = r14.JOG_INFO
COLLISION_DLL = r14.COLLISION_DLL
COLLISION_FUNCTIONS = r14.COLLISION_FUNCTIONS
MIXED_REQUIRED = ("c:C3DMIXEDTEST", "c:C3DMIXEDPREP", "c:C3DMIXEDSET", "c3d-r15-solve",
                  "c3d-r15-start", "c3d-r15-run", "c3d-r15-layout", "c3d-r15-check",
                  "c3d-r15-preview", "c3d-r15-verify-pair", "c3d-r15-result",
                  "c3d-r15-commit-guard", "c3d-r15-guard")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    return text.replace("R14", "R15")


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_rotary.py", "build_mixed.py")
    text = replace_one(text, "*c3d-l27-r14-file*", "*c3d-l27-r15-file*")
    text = replace_one(text, '"C3DEX13B_OFFSET.DXF"', f'"C3DEX13B_OFFSET.DXF" "{EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DROTARYSET c3d-r14-layout",
                       f"c:C3DROTARYSET {' '.join(MIXED_REQUIRED)} c3d-r14-layout")
    text = replace_one(text, "회전 밀기 설정 C3DROTARYSET",
                       r"회전 밀기 설정 C3DROTARYSET\n레버·슬라이더 혼합 밀기 검사 C3DMIXEDTEST"
                       r" / 예제 14 준비 C3DMIXEDPREP / 사용자 설정 C3DMIXEDSET")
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
    raise ValueError("Unstable R15 loader size")


def _scripts(base):
    from mixed_patch import wire_mixed

    original = base[r14.CORE]
    # The R15 Lisp release reuses the R12 DLL's exact INFO tuple.
    protocol = '(list "C3D_JOG_23" jb-protocol "L27-R12")'
    text = wire_mixed(_brand(original))
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R15 must retain Jog 23 with L27-R12 INFO and collision ABI 8")
    return {CORE: core, LOADER: _loader(base[r14.LOADER], original, core)}


def render_mixed():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r14.render_rotary())


def package_files():
    """Reuse all verified R14 binaries, native sources and build instructions."""
    base = r14.package_files()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R15 sibling loader is incomplete")
    for name in r14.ROTARY_REQUIRED + MIXED_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R15 release function {name}")
    if b"(defun c3d-r12g-test-stage " not in parts[CORE]:
        raise ValueError("Missing R12A diagnostics")
    parts.update((key, data) for key, data in base.items()
                 if key not in (r14.CORE, r14.LOADER, "START_HERE.txt"))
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
            raise ValueError(f"R15 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
