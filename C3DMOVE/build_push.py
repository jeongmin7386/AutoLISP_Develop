"""Render the R8 push trial without modifying the R7 release."""
import re

import build_orbit as r7
from build import ROOT, replace_one

CORE = "C3D_Core_1_86_2_L27_R8.lsp"
LOADER = "C3D_Load_1_86_2_L27_R8.lsp"
PRODUCT = "1.86.2-COLLISION-R8"
JOG_DLL = "C3D_JogInput_18.dll"
JOG_FUNCTIONS = {name.replace("_17", "_18") for name in r7.JOG_FUNCTIONS}
COLLISION_DLL = "C3D_Collision_6.dll"
COLLISION_FUNCTIONS = {f"C3D_CI22_{op}_6" for op in
                       ("SCAN", "SELECTED", "PAIR", "TEST", "PREVIEW", "PROOF", "BOX")}
PUSH_REQUIRED = ("c:C3DPUSH", "c:C3DPUSHPREP", "c:C3DPUSHTEST",
                 "c3d-r8-start", "c3d-r8-preview", "c3d-r8-check", "c3d-r8-solve")


def _windows(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig")


def _brand(text):
    # The inherited c3d-r7-* bisection functions retain their Lisp names.
    text = text.replace("R7", "R8").replace("*c3d-l27-r7-file*", "*c3d-l27-r8-file*")
    text = text.replace(r7.COLLISION_DLL, COLLISION_DLL).replace(r7.JOG_DLL, JOG_DLL)
    text = text.replace("INPUT-ABI=17", "INPUT-ABI=18").replace("DLL 17]", "DLL 18]")
    text = text.replace("DLL v17", "DLL v18")
    text = re.sub(r"\b(C3D_(?:JOG|PV)(?:_[A-Z]+)?)_17\b", r"\1_18", text)
    return re.sub(r"\b(C3D_CI22_[A-Z]+)_5\b", r"\1_6", text)


def _core(source):
    from push_patch import wire_push

    text = wire_push(source)
    prep = (ROOT / "samples/C3D_PushPrep_L27.lsp").read_text(encoding="utf-8-sig")
    marker = f'(setq *c3d-jb-loaded-product* "{r7.PRODUCT}")'
    text = replace_one(text, marker, prep.rstrip() + "\n\n" + marker)
    text = _brand(text)
    if text.count('(list "C3D_JOG_18" jb-protocol "L27-R8")') != 1:
        raise ValueError("Expected the R8 input protocol")
    text = replace_one(text, "C3D_CI22_PREVIEW_6 C3D_CI22_PROOF_6)",
                       "C3D_CI22_PREVIEW_6 C3D_CI22_PROOF_6 C3D_CI22_BOX_6)")
    for fn in PUSH_REQUIRED:
        if text.count(f"(defun {fn} ") != 1:
            raise ValueError(f"Expected one definition for {fn}")
    return _windows(text)


def _loader(previous, original, core):
    text = _brand(previous.decode("utf-8-sig").replace("\r\n", "\n"))
    text = replace_one(text, "build_orbit.py", "build_push.py")
    text = replace_one(text, '"C3DEX06_COVER.DXF"', '"C3DEX06_COVER.DXF" "C3DEX07_PUSH.DXF"')
    text = replace_one(text, "c:C3DBISECTTEST c3d-r7-bisect",
                       f"c:C3DBISECTTEST {' '.join(PUSH_REQUIRED)} c3d-r7-bisect")
    text = replace_one(text, "예제 01·06 이동 준비 C3DMOVEPREP",
                       r"예제 01·06 이동 준비 C3DMOVEPREP\n밀기 검사 C3DPUSHTEST / 예제 07 밀기 준비 C3DPUSHPREP / 밀기 설정 C3DPUSH")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    old_count, new_count = len(original.splitlines()), len(core.splitlines())
    for op in ("<=", "="):
        text = replace_one(text, f"({op} jl-count {old_count})", f"({op} jl-count {new_count})")
    # Keep the sibling lookup's own byte check in sync after changing hints.
    template = replace_one(text, f"(vl-file-size loc-file) {len(previous)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(previous)
    for _ in range(3):
        result = _windows(template.replace("@SIZE@", str(size)))
        if size == len(result):
            return result
        size = len(result)
    raise ValueError("Unstable R8 loader size")


def render_push():
    previous = r7.render_orbit()
    original = previous[r7.CORE]
    core = _core(original.decode("utf-8-sig").replace("\r\n", "\n"))
    return {CORE: core, LOADER: _loader(previous[r7.LOADER], original, core)}
