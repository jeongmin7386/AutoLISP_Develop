"""R19C Lisp release using the R19B native modules; one added test drawing."""
from collections import Counter
import re

import build_profile_perf as r19b
from build import ROOT, replace_one
from build_profile import _required
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R19C.lsp"
LOADER = "C3D_Load_1_86_2_L27_R19C.lsp"
PRODUCT = "1.86.2-COLLISION-R19C"
PACKAGE = "C3DMOVE_R19C"
GUIDE = "JOG_2022_R19C.txt"
EXAMPLE, ROLLER, LIGHT, BLANK = r19b.EXAMPLE, r19b.ROLLER, r19b.LIGHT, r19b.BLANK
# The 90-sided roller completes the flat/roller by 360/90 comparison set.
ROLLER_LIGHT = "C3DEX19D_ROLLER_LIGHT.dxf"
FIXTURES = r19b.FIXTURES + (ROLLER_LIGHT,)
JOG_DLL, JOG_FUNCTIONS, JOG_INFO = r19b.JOG_DLL, r19b.JOG_FUNCTIONS, r19b.JOG_INFO
COLLISION_DLL, COLLISION_FUNCTIONS = r19b.COLLISION_DLL, r19b.COLLISION_FUNCTIONS
FAST_REQUIRED = ("c3d-r19c-commit",)
PROFILE_REQUIRED = r19b.PROFILE_REQUIRED + FAST_REQUIRED


def _brand(text):
    # Only uppercase Lisp release markers change. Keep c3d-r19b-*, the
    # R19 Jog INFO tag, and the 19B roller model name.
    return text.replace("R19B", "R19C")


def _loader(previous, original, core, helpers):
    text = replace_one(_brand(r19b._lf(previous)), "build_profile_perf.py", "build_profile_fast.py")
    text = replace_one(text, "*c3d-l27-r19b-file*", "*c3d-l27-r19c-file*")
    text = replace_one(text, f'"{LIGHT.upper()}"', f'"{LIGHT.upper()}" "{ROLLER_LIGHT.upper()}"')
    text = replace_one(text, "19·19B·19C 준비", "19·19B·19C·19D 준비")
    text = replace_one(text, "c:C3DPROFILEBUILD ", f"c:C3DPROFILEBUILD {' '.join(helpers)} ")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    before, after = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {before})", f"({op} jl-count {after})")
    # The sibling locator checks the final loader size with BOM and CRLFs.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        loader = _windows(template.replace("@SIZE@", str(size)))
        if len(loader) == size:
            return loader
        size = len(loader)
    raise ValueError("Unstable R19C loader size")


def _scripts(base):
    from profile_fast_patch import wire_profile_fast

    original = base[r19b.CORE]
    text = _brand(wire_profile_fast(r19b._lf(original)))
    core = _windows(text)
    lines = core.splitlines()
    if (lines[1] != f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=25".encode()
            or lines[-1] != f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27".encode()
            or text.count('(list "C3D_JOG_25" jb-protocol "L27-R19")') != 1
            or COLLISION_DLL not in text or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS):
        raise ValueError("Unexpected R19C core markers or native protocol")
    ready = re.findall(rb"\(foreach ci-fn '\(([^()]*)\)", core)
    if len(ready) != 1 or _symbols(ready[0]) != COLLISION_FUNCTIONS:
        raise ValueError("R19C readiness must require all collision ABI 13 functions")
    helpers = re.findall(r"^[ \t]*\(defun\s+(c3d-r19c-[^\s()]+)", text.lower(), re.M)
    if not set(FAST_REQUIRED).issubset(helpers):
        raise ValueError("R19C core must include c3d-r19c-commit")
    loader = _loader(base[r19b.LOADER], original, core, helpers)
    required = _required(base[r19b.LOADER]) | {name.encode() for name in helpers}
    if (_required(loader) != required or CORE.encode() not in loader or LOADER.encode() not in loader
            or JOG_DLL.encode() not in loader or any(name.upper().encode() not in loader for name in FIXTURES)):
        raise ValueError("R19C sibling loader is incomplete")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", core.lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R19C release function {name.decode()}")
    return {CORE: core, LOADER: loader}


def render_profile_fast():
    """Render both Lisp files without requiring prior archives or native binaries."""
    return _scripts(r19b.render_profile_perf())


def package_files():
    """Reuse the verified R19B binary, model and source files without publishing."""
    base = r19b.package_files()
    parts = _scripts(base)
    parts.update((name, data) for name, data in base.items() if name not in (r19b.CORE, r19b.LOADER))
    parts[ROLLER_LIGHT] = (ROOT / "samples" / ROLLER_LIGHT).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    # Update the release heading only. The native rebuild flags stay R19B and R19.
    build = r19b._lf(base["Source/BUILD.txt"])
    parts["Source/BUILD.txt"] = _windows(replace_one(build, "4.8 / R19B\n", "4.8 / R19C\n"))
    return parts


def package():
    parts = package_files()
    DIST.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = DIST / (PACKAGE + ".zip")
    for name, data in ((archive.name, archive.read_bytes()), (PACKAGE + "_START.txt", parts["START_HERE.txt"])):
        target = ROOT.parent / name
        target.write_bytes(data)
        target.chmod(0o644)
        if target.read_bytes() != data:
            raise ValueError(f"R19C release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
