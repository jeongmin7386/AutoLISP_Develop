"""Render and package the R10 wedge trial on top of the R9 chain release."""
import re
from shutil import copyfile
from struct import unpack_from

import build_chain as r9
from build import ROOT, replace_one
from build_push import PUSH_REQUIRED, _windows
from samples.package import write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R10.lsp"
LOADER = "C3D_Load_1_86_2_L27_R10.lsp"
PRODUCT = "1.86.2-COLLISION-R10"
PACKAGE = "C3DMOVE-L27-Jog2022-R10"
EXAMPLE = "C3DEX09_WEDGE.dxf"
FIXTURES = r9.FIXTURES + (EXAMPLE,)
GUIDE = "JOG_2022_R10.txt"
JOG_DLL = "C3D_JogInput_20.dll"
JOG_FUNCTIONS = {name.replace("_19", "_20") for name in r9.JOG_FUNCTIONS}
COLLISION_DLL = "C3D_Collision_7.dll"
COLLISION_FUNCTIONS = {name.replace("_6", "_7") for name in r9.COLLISION_FUNCTIONS} | {"C3D_CI22_RAMP_7"}
WEDGE_REQUIRED = ("c:C3DWEDGETEST", "c:C3DWEDGEPREP", "c3d-r10-start", "c3d-r10-preview",
                  "c3d-r10-check", "c3d-r10-ramp", "c3d-r10-decode-ramp", "c3d-r10-solve", "c3d-r10-verify-pair")


def _brand(data):
    # Lowercase c3d-r9-* function names are part of the existing chain API.
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R9", "R10").replace("*c3d-l27-r9-file*", "*c3d-l27-r10-file*")
    text = text.replace(r9.JOG_DLL, JOG_DLL).replace(r9.COLLISION_DLL, COLLISION_DLL)
    text = text.replace("INPUT-ABI=19", "INPUT-ABI=20").replace("DLL 19]", "DLL 20]")
    text = text.replace("DLL v19가", "DLL v20이").replace("R10는 AutoCAD", "R10은 AutoCAD")
    text = re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_19\b", r"\1_20", text)
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_6\b", r"\1_7", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_chain.py", "build_wedge.py")
    text = replace_one(text, '"C3DEX08_CHAIN.DXF"', f'"C3DEX08_CHAIN.DXF" "{EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DCHAINTEST c3d-r9-solve",
                       f"c:C3DCHAINTEST {' '.join(WEDGE_REQUIRED)} c3d-r9-solve")
    text = replace_one(text, "c3d-ci22-preview-probe c3d-alert-hold",
                       "c3d-ci22-ready c3d-ci22-load c3d-ci22-preview-probe c3d-alert-hold")
    text = replace_one(text, "예제 08 준비 C3DCHAINPREP",
                       r"예제 08 준비 C3DCHAINPREP\n경사면 밀기 검사 C3DWEDGETEST / 예제 09 준비 C3DWEDGEPREP")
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
    raise ValueError("Unstable R10 loader size")


def render_wedge():
    from wedge_patch import wire_wedge

    base = r9.render_chain()
    previous = base[r9.CORE]
    text = replace_one(_brand(previous), "C3D_CI22_PROOF_7 C3D_CI22_BOX_7)",
                       "C3D_CI22_PROOF_7 C3D_CI22_BOX_7 C3D_CI22_RAMP_7)")
    text = wire_wedge(text)
    if text.count('(list "C3D_JOG_20" jb-protocol "L27-R10")') != 1:
        raise ValueError("Expected the R10 input protocol")
    core = _windows(text)
    if _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("Unexpected R10 core DLL references")
    return {CORE: core, LOADER: _loader(base[r9.LOADER], previous, core)}


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R10 exports in {name}")
    if name == JOG_DLL and (b"test build R10" not in data or "L27-R10".encode("utf-16le") not in data):
        raise ValueError("Expected the R10 input DLL build identity")
    return data


def package_files():
    """Validate and return release members without writing an archive."""
    parts = render_wedge()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R10 sibling loader is incomplete")
    for name in PUSH_REQUIRED + r9.CHAIN_REQUIRED + WEDGE_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R10 release function {name}")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        parts["native2022/" + name] = _module(name, symbols)
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R10\n"
        "The expected input INFO reply is C3D_JOG_20 / ACAD2022 / L27-R10.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR10=true\n"
        "dotnet build jog -c Release -p:JogR10=true\n"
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
    fixture = ROOT.parent / EXAMPLE
    fixture.write_bytes(parts[EXAMPLE])
    fixture.chmod(0o644)
    if fixture.read_bytes() != parts[EXAMPLE]:
        raise ValueError("R10 standalone example differs from the archive")
    print(fixture)
    for name in (source.name, "C3DMOVE_R10.zip"):
        target = ROOT.parent / name
        copyfile(source, target)
        if target.read_bytes() != archive:
            raise ValueError(f"R10 release copy differs from {source}")
        target.chmod(0o644)
        print(target)


if __name__ == "__main__":
    package()
