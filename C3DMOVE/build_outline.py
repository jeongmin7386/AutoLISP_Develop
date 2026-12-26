"""Render and package the R10A edge preview on the R10 wedge release."""
import re
from shutil import copyfile
from struct import unpack_from

import build_wedge as r10
from build import ROOT, replace_one
from build_chain import CHAIN_REQUIRED
from build_push import PUSH_REQUIRED, _windows
from samples.package import write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R10A.lsp"
LOADER = "C3D_Load_1_86_2_L27_R10A.lsp"
PRODUCT = "1.86.2-COLLISION-R10A"
PACKAGE = "C3DMOVE-L27-Jog2022-R10A"
FIXTURES = r10.FIXTURES
GUIDE = "JOG_2022_R10A.txt"
JOG_DLL = "C3D_JogInput_21.dll"
JOG_INFO = ("C3D_JOG_21", "ACAD2022", "L27-R10A")
JOG_FUNCTIONS = {name.replace("_20", "_21") for name in r10.JOG_FUNCTIONS}
COLLISION_DLL = r10.COLLISION_DLL
COLLISION_FUNCTIONS = r10.COLLISION_FUNCTIONS


def _brand(data):
    # Lowercase c3d-r10-* names are the existing wedge API.
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R10", "R10A").replace("*c3d-l27-r10-file*", "*c3d-l27-r10a-file*")
    text = text.replace(r10.JOG_DLL, JOG_DLL).replace("INPUT-ABI=20", "INPUT-ABI=21")
    text = text.replace("DLL 20]", "DLL 21]").replace("DLL v20이", "DLL v21이")
    text = text.replace("R10A은 AutoCAD", "R10A는 AutoCAD")
    return re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_20\b", r"\1_21", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_wedge.py", "build_outline.py")
    text = replace_one(text, "예제 09 준비 C3DWEDGEPREP",
                       r"예제 09 준비 C3DWEDGEPREP\n실선 모서리 미리보기는 CMOVE 전에 VS → R(실제)을 선택하세요.")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    before, after = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {before})", f"({op} jl-count {after})")
    # The sibling directory lookup checks the byte length of this loader.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        result = _windows(template.replace("@SIZE@", str(size)))
        if len(result) == size:
            return result
        size = len(result)
    raise ValueError("Unstable R10A loader size")


def render_outline():
    base = r10.render_wedge()
    previous = base[r10.CORE]
    text = _brand(previous)
    if text.count('(list "C3D_JOG_21" jb-protocol "L27-R10A")') != 1:
        raise ValueError("Expected the R10A input protocol")
    core = _windows(text)
    if _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("Unexpected R10A core DLL references")
    return {CORE: core, LOADER: _loader(base[r10.LOADER], previous, core)}


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R10A exports in {name}")
    if name == JOG_DLL and (b"test build R10A" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("Expected the R10A input DLL build identity")
    return data


def package_files():
    """Validate and return release members without writing an archive."""
    parts = render_outline()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R10A sibling loader is incomplete")
    for name in PUSH_REQUIRED + CHAIN_REQUIRED + r10.WEDGE_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R10A release function {name}")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        parts["native2022/" + name] = _module(name, symbols)
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R10A\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR10=true\n"
        "dotnet build jog -c Release -p:JogR10A=true\n"
        f"Expected .build/out/{COLLISION_DLL} and .build/out/{JOG_DLL}\n"
    )
    for folder in ("jog", "native"):
        for source in sorted((ROOT / folder).iterdir()):
            if source.suffix in (".cs", ".csproj"):
                parts[f"Source/{folder}/{source.name}"] = source.read_bytes()
    return parts


def package():
    parts = package_files()
    source = ROOT / "dist" / (PACKAGE + ".zip")
    source.parent.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = source.read_bytes()
    for name in (source.name, "C3DMOVE_R10A.zip"):
        target = ROOT.parent / name
        copyfile(source, target)
        if target.read_bytes() != archive:
            raise ValueError(f"R10A release copy differs from {source}")
        target.chmod(0o644)
        print(target)


if __name__ == "__main__":
    package()
