"""R19N Lisp release: the R19M package whose first CMOVE after Undo collects the types once."""
from collections import Counter
import re

import build_profile_report as r19m
from build import ROOT, replace_one
from build_profile import _required
from build_push import _windows
from samples.package import DIST, write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R19N.lsp"
LOADER = "C3D_Load_1_86_2_L27_R19N.lsp"
PRODUCT = "1.86.2-COLLISION-R19N"
PACKAGE = "C3DMOVE_R19N"
GUIDE = "JOG_2022_R19N.txt"
EXAMPLE, ROLLER, LIGHT, BLANK = r19m.EXAMPLE, r19m.ROLLER, r19m.LIGHT, r19m.BLANK
# This drawing shares the "19D" of the release by name only; it came with R19C.
ROLLER_LIGHT = r19m.ROLLER_LIGHT
FIXTURES = r19m.FIXTURES
JOG_DLL, JOG_FUNCTIONS, JOG_INFO = r19m.JOG_DLL, r19m.JOG_FUNCTIONS, r19m.JOG_INFO
COLLISION_DLL, COLLISION_FUNCTIONS = r19m.COLLISION_DLL, r19m.COLLISION_FUNCTIONS
MATCH_REQUIRED = ("c3d-r19n-held",)
PROFILE_REQUIRED = r19m.PROFILE_REQUIRED + MATCH_REQUIRED


_lf, _short_lines = r19m._lf, r19m._short_lines


def _brand(text):
    # Only uppercase Lisp release markers change. Keep c3d-r19b-* to c3d-r19m-*,
    # the R19 Jog INFO tag, and the 19B, 19C and 19D model names.
    return text.replace("R19M", "R19N")


def _loader(previous, original, core, helpers):
    text = replace_one(_brand(_lf(previous)), "build_profile_report.py", "build_profile_match.py")
    text = replace_one(text, "*c3d-l27-r19m-file*", "*c3d-l27-r19n-file*")
    text = _short_lines(replace_one(text, "c:C3DPROFILEBUILD", f"c:C3DPROFILEBUILD {' '.join(helpers)}"))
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
    raise ValueError("Unstable R19N loader size")


def _scripts(base):
    from match_patch import wire_match

    original = base[r19m.CORE]
    text = _brand(wire_match(_lf(original)))
    core = _windows(text)
    lines = core.splitlines()
    if (lines[1] != f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=25".encode()
            or lines[-1] != f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27".encode()
            or text.count('(list "C3D_JOG_25" jb-protocol "L27-R19")') != 1
            or COLLISION_DLL not in text or _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS):
        raise ValueError("Unexpected R19N core markers or native protocol")
    ready = re.findall(rb"\(foreach ci-fn '\(([^()]*)\)", core)
    if len(ready) != 1 or _symbols(ready[0]) != COLLISION_FUNCTIONS:
        raise ValueError("R19N readiness must require all collision ABI 13 functions")
    helpers = re.findall(r"^[ \t]*\(defun\s+(c3d-r19n-[^\s()]+)", text.lower(), re.M)
    if not set(MATCH_REQUIRED).issubset(helpers):
        raise ValueError("R19N core must include its match function")
    loader = _loader(base[r19m.LOADER], original, core, helpers)
    required = _required(base[r19m.LOADER]) | {name.encode() for name in helpers}
    if (_required(loader) != required or CORE.encode() not in loader or LOADER.encode() not in loader
            or JOG_DLL.encode() not in loader or any(name.upper().encode() not in loader for name in FIXTURES)):
        raise ValueError("R19N sibling loader is incomplete")
    definitions = Counter(re.findall(rb"\(defun\s+([^\s()]+)", core.lower()))
    for name in required:
        if definitions[name] != 1:
            raise ValueError(f"Missing or duplicated R19N release function {name.decode()}")
    return {CORE: core, LOADER: loader}


def render_profile_match():
    """Render both Lisp files without requiring prior archives or native binaries."""
    return _scripts(r19m.render_profile_report())


def package_files():
    """Reuse the verified R19M binary, model and source files without publishing."""
    base = r19m.package_files()
    parts = _scripts(base)
    parts.update((name, data) for name, data in base.items() if name not in (r19m.CORE, r19m.LOADER))
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    # Update the release heading only. The native rebuild flags stay R19B and R19.
    build = _lf(base["Source/BUILD.txt"])
    parts["Source/BUILD.txt"] = _windows(replace_one(build, "4.8 / R19M\n", "4.8 / R19N\n"))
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
            raise ValueError(f"R19N release copy differs for {name}")
        print(target)
    return archive


if __name__ == "__main__":
    package()
