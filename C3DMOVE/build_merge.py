"""Render the R13 contact graph and package it with the existing R12 modules."""
import build_branch as r12
from build import ROOT, replace_one
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R13.lsp"
LOADER = "C3D_Load_1_86_2_L27_R13.lsp"
PRODUCT = "1.86.2-COLLISION-R13"
PACKAGE = "C3DMOVE_R13"
EXAMPLE = "C3DEX12_MERGE.dxf"
FIXTURES = r12.FIXTURES + (EXAMPLE,)
GUIDE = "JOG_2022_R13.txt"
JOG_DLL = r12.JOG_DLL
JOG_FUNCTIONS = r12.JOG_FUNCTIONS
JOG_INFO = r12.JOG_INFO
COLLISION_DLL = r12.COLLISION_DLL
COLLISION_FUNCTIONS = r12.COLLISION_FUNCTIONS
MERGE_REQUIRED = ("c:C3DMERGETEST", "c:C3DMERGEPREP", "c3d-r13-solve", "c3d-r13-run",
                  "c3d-r13-result", "c3d-r13-valid-graph", "c3d-r13-parallel-p", "c3d-r13-level")


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    return text.replace("R12", "R13").replace("R13는 AutoCAD", "R13은 AutoCAD")


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_branch.py", "build_merge.py")
    text = replace_one(text, "*c3d-l27-r12-file*", "*c3d-l27-r13-file*")
    text = replace_one(text, '"C3DEX11_BRANCH.DXF"', f'"C3DEX11_BRANCH.DXF" "{EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DBRANCHTEST c3d-r12-start",
                       f"c:C3DBRANCHTEST {' '.join(MERGE_REQUIRED)} c3d-r12-start")
    text = replace_one(text, "예제 11 준비 C3DBRANCHPREP",
                       r"예제 11 준비 C3DBRANCHPREP\n합류 밀기 검사 C3DMERGETEST / 예제 12 준비 C3DMERGEPREP")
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
    raise ValueError("Unstable R13 loader size")


def _scripts(base):
    from merge_patch import wire_merge

    original = base[r12.CORE]
    # The R13 Lisp release reuses the R12 DLL's exact INFO tuple.
    protocol = '(list "C3D_JOG_23" jb-protocol "L27-R12")'
    text = replace_one(_brand(original), protocol.replace("R12", "R13"), protocol)
    text = wire_merge(text)
    core = _windows(text)
    if text.count(protocol) != 1 or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("R13 must retain the R12 input and collision protocols")
    return {CORE: core, LOADER: _loader(base[r12.LOADER], original, core)}


def render_merge():
    """Render the complete pair of Lisp files without requiring compiled modules."""
    return _scripts(r12.render_branch())


def package_files():
    """Reuse all verified R12 binaries, native sources and build instructions."""
    base = r12.package_files()
    parts = _scripts(base)
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R13 sibling loader is incomplete")
    for name in r12.BRANCH_REQUIRED + MERGE_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R13 release function {name}")
    if b"(defun c3d-r12g-test-stage " not in parts[CORE]:
        raise ValueError("Missing R12A diagnostics")
    parts.update((key, data) for key, data in base.items()
                 if key not in (r12.CORE, r12.LOADER, "START_HERE.txt"))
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
            raise ValueError(f"R13 release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
