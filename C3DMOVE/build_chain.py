"""Render and package the R9 chain trial on top of the unchanged R8 core."""
import re
from shutil import copyfile
from struct import unpack_from

import build_push as r8
from build import ROOT, replace_one
from samples.package import write_checked
from samples.package_push import FIXTURES as PUSH_FIXTURES, _symbols

CORE = "C3D_Core_1_86_2_L27_R9.lsp"
LOADER = "C3D_Load_1_86_2_L27_R9.lsp"
PRODUCT = "1.86.2-COLLISION-R9"
PACKAGE = "C3DMOVE-L27-Jog2022-R9"
FIXTURES = PUSH_FIXTURES + ("C3DEX08_CHAIN.dxf",)
GUIDE = "JOG_2022_R9.txt"
JOG_DLL = "C3D_JogInput_19.dll"
JOG_FUNCTIONS = {name.replace("_18", "_19") for name in r8.JOG_FUNCTIONS}
COLLISION_DLL = r8.COLLISION_DLL
COLLISION_FUNCTIONS = r8.COLLISION_FUNCTIONS
CHAIN_REQUIRED = ("c:C3DCHAINPREP", "c:C3DCHAINTEST", "c3d-r9-solve", "c3d-r9-start",
                  "c3d-r9-preview", "c3d-r9-check", "c3d-r9-verify-pair")


def _brand(data):
    # Lowercase c3d-r8-* functions are the original two-slider path.
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R8", "R9").replace("*c3d-l27-r8-file*", "*c3d-l27-r9-file*")
    text = text.replace(r8.JOG_DLL, JOG_DLL).replace("INPUT-ABI=18", "INPUT-ABI=19")
    text = text.replace("DLL 18]", "DLL 19]").replace("DLL v18이", "DLL v19가")
    text = text.replace("R9은 AutoCAD", "R9는 AutoCAD")
    return re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_18\b", r"\1_19", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_push.py", "build_chain.py")
    text = replace_one(text, '"C3DEX07_PUSH.DXF"', '"C3DEX07_PUSH.DXF" "C3DEX08_CHAIN.DXF"')
    text = replace_one(text, "c:C3DPUSHTEST c3d-r8-start",
                       f"c:C3DPUSHTEST {' '.join(CHAIN_REQUIRED)} c3d-r8-start")
    text = replace_one(text, "밀기 설정 C3DPUSH",
                       r"밀기 설정 C3DPUSH\n연쇄 밀기 검사 C3DCHAINTEST / 예제 08 준비 C3DCHAINPREP")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    before, after = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {before})", f"({op} jl-count {after})")
    # The directory hint is accepted only for an exact-size sibling loader.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        result = r8._windows(template.replace("@SIZE@", str(size)))
        if len(result) == size:
            return result
        size = len(result)
    raise ValueError("Unstable R9 loader size")


def render_chain():
    from chain_patch import wire_chain

    base = r8.render_push()
    previous = base[r8.CORE]
    text = wire_chain(_brand(previous))
    if text.count('(list "C3D_JOG_19" jb-protocol "L27-R9")') != 1:
        raise ValueError("Expected the R9 input protocol")
    core = r8._windows(text)
    return {CORE: core, LOADER: _loader(base[r8.LOADER], previous, core)}


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R9 exports in {name}")
    if name == JOG_DLL and (b"test build R9" not in data or "L27-R9".encode("utf-16le") not in data):
        raise ValueError("Expected the R9 input DLL build identity")
    return data


def package_files():
    """Validate every release member in memory. No ZIP is written here."""
    parts = render_chain()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R9 sibling loader is incomplete")
    for name in r8.PUSH_REQUIRED + CHAIN_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R9 release function {name}")
    if _symbols(parts[CORE]) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("Unexpected R9 core DLL references")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        parts["native2022/" + name] = _module(name, symbols)
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = r8._windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = r8._windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R9\n"
        "The expected input INFO reply is C3D_JOG_19 / ACAD2022 / L27-R9.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR8=true\n"
        "dotnet build jog -c Release -p:JogR9=true\n"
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
    fixture = ROOT.parent / "C3DEX08_CHAIN.dxf"
    fixture.write_bytes(parts[fixture.name])
    fixture.chmod(0o644)
    if fixture.read_bytes() != parts[fixture.name]:
        raise ValueError("R9 standalone example differs from the archive")
    print(fixture)
    for name in (source.name, "C3DMOVE_R9.zip"):
        target = ROOT.parent / name
        copyfile(source, target)
        if target.read_bytes() != archive:
            raise ValueError(f"R9 release copy differs from {source}")
        target.chmod(0o644)
        print(target)


if __name__ == "__main__":
    package()
