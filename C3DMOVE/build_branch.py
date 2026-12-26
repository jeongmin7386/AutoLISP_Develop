"""Render and package the R12 branch trial on the R11 relay release."""
import re
from shutil import copyfile
from struct import unpack_from

import build_relay as r11
from build import ROOT, replace_one
from build_chain import CHAIN_REQUIRED
from build_push import PUSH_REQUIRED, _windows
from build_wedge import WEDGE_REQUIRED
from samples.package import write_checked
from samples.package_push import _symbols

CORE = "C3D_Core_1_86_2_L27_R12.lsp"
LOADER = "C3D_Load_1_86_2_L27_R12.lsp"
PRODUCT = "1.86.2-COLLISION-R12"
PACKAGE = "C3DMOVE-L27-Jog2022-R12"
EXAMPLE = "C3DEX11_BRANCH.dxf"
FIXTURES = r11.FIXTURES + (EXAMPLE,)
GUIDE = "JOG_2022_R12.txt"
JOG_DLL = "C3D_JogInput_23.dll"
JOG_INFO = ("C3D_JOG_23", "ACAD2022", "L27-R12")
JOG_FUNCTIONS = {name.replace("_22", "_23") for name in r11.JOG_FUNCTIONS}
COLLISION_DLL = r11.COLLISION_DLL
COLLISION_FUNCTIONS = r11.COLLISION_FUNCTIONS
BRANCH_REQUIRED = ("c:C3DBRANCHPREP", "c:C3DBRANCHTEST", "c3d-r12-start", "c3d-r12-preview",
                   "c3d-r12-check", "c3d-r12-solve", "c3d-r12-verify-pair", "c3d-r12-result")


def _brand(data):
    # Keep the existing R11 relay API and collision module intact.
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    text = text.replace("R11", "R12").replace("*c3d-l27-r11-file*", "*c3d-l27-r12-file*")
    text = text.replace(r11.JOG_DLL, JOG_DLL).replace("INPUT-ABI=22", "INPUT-ABI=23")
    text = text.replace("DLL 22]", "DLL 23]").replace("DLL v22가", "DLL v23이")
    text = text.replace("R12은 AutoCAD", "R12는 AutoCAD")
    return re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_22\b", r"\1_23", text)


def _loader(previous, original, core):
    text = replace_one(_brand(previous), "build_relay.py", "build_branch.py")
    text = replace_one(text, '"C3DEX10_RELAY.DXF"', f'"C3DEX10_RELAY.DXF" "{EXAMPLE.upper()}"')
    text = replace_one(text, "c:C3DRELAYPREP c3d-r11-start",
                       f"c:C3DRELAYPREP {' '.join(BRANCH_REQUIRED)} c3d-r11-start")
    text = replace_one(text, "예제 10 준비 C3DRELAYPREP",
                       r"예제 10 준비 C3DRELAYPREP\n분기 밀기 검사 C3DBRANCHTEST / 예제 11 준비 C3DBRANCHPREP")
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
    raise ValueError("Unstable R12 loader size")


def render_branch():
    from branch_patch import wire_branch

    base = r11.render_relay()
    previous = base[r11.CORE]
    text = wire_branch(_brand(previous))
    if text.count('(list "C3D_JOG_23" jb-protocol "L27-R12")') != 1:
        raise ValueError("Expected the R12 input protocol")
    core = _windows(text)
    relay = re.compile(rb"^\(defun\s+(c3d-r11g?-[^\s()]+)", re.M | re.I)
    missing = set(relay.findall(previous)) - set(relay.findall(core))
    if missing:
        raise ValueError(f"Missing R11 relay functions {sorted(missing)}")
    if _symbols(core) != JOG_FUNCTIONS | COLLISION_FUNCTIONS:
        raise ValueError("Unexpected R12 core DLL references")
    return {CORE: core, LOADER: _loader(base[r11.LOADER], previous, core)}


def _module(name, symbols):
    data = (ROOT / ".build/out" / name).read_bytes()
    offset, = unpack_from("<I", data, 0x3C)
    if data[offset:offset+6] != b"PE\x00\x00\x64\x86" or _symbols(data) != symbols:
        raise ValueError(f"Expected x64 R12 exports in {name}")
    if name == JOG_DLL and (b"test build R12" not in data
                            or any(tag.encode("utf-16le") not in data for tag in JOG_INFO)):
        raise ValueError("Expected the R12 input DLL build identity")
    return data


def package_files():
    """Validate and return release members without writing an archive."""
    parts = render_branch()
    loader = parts[LOADER].decode("utf-8-sig")
    if (loader.count("(defun c3d-jm-adjacent ") != 1 or LOADER not in loader or CORE not in loader
            or f"(vl-file-size loc-file) {len(parts[LOADER])}" not in loader
            or f"(vl-file-size jl-path) {len(parts[CORE])}" not in loader
            or f"(= jl-count {len(parts[CORE].splitlines())})" not in loader
            or any(name.upper() not in loader for name in FIXTURES)):
        raise ValueError("R12 sibling loader is incomplete")
    for name in PUSH_REQUIRED + CHAIN_REQUIRED + WEDGE_REQUIRED + r11.RELAY_REQUIRED + BRANCH_REQUIRED:
        if parts[CORE].count(f"(defun {name} ".encode()) != 1 or name not in loader:
            raise ValueError(f"Missing R12 release function {name}")
    for name, symbols in ((JOG_DLL, JOG_FUNCTIONS), (COLLISION_DLL, COLLISION_FUNCTIONS)):
        parts["native2022/" + name] = _module(name, symbols)
    for name in FIXTURES:
        parts[name] = (ROOT / "samples" / name).read_bytes()
    parts["START_HERE.txt"] = _windows((ROOT / "samples" / GUIDE).read_text(encoding="utf-8-sig"))
    parts["MOTION_PLAN.md"] = (ROOT / "MOTION_PLAN.md").read_bytes()
    parts["Source/jog/README.md"] = (ROOT / "jog/README.md").read_bytes()
    parts["Source/BUILD.txt"] = _windows(
        "AutoCAD 2022 x64 / .NET Framework 4.8 / R12\n"
        f"The expected input INFO reply is {' / '.join(JOG_INFO)}.\n"
        "Run these commands from Source to rebuild the native modules.\n"
        "dotnet build native -c Release -p:CollisionR10=true\n"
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
    source = ROOT / "dist" / (PACKAGE + ".zip")
    source.parent.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    archive = source.read_bytes()
    fixture = ROOT.parent / EXAMPLE
    fixture.write_bytes(parts[EXAMPLE])
    fixture.chmod(0o644)
    if fixture.read_bytes() != parts[EXAMPLE]:
        raise ValueError("R12 standalone example differs from the archive")
    print(fixture)
    guide = ROOT.parent / "C3DMOVE_R12_START.txt"
    guide.write_bytes(parts["START_HERE.txt"])
    guide.chmod(0o644)
    print(guide)
    for name in (source.name, "C3DMOVE_R12.zip"):
        target = ROOT.parent / name
        copyfile(source, target)
        if target.read_bytes() != archive:
            raise ValueError(f"R12 release copy differs from {source}")
        target.chmod(0o644)
        print(target)


if __name__ == "__main__":
    package()
