"""Package the complete R12A Lisp revision with the verified R12 binaries."""
import re

import build_branch as r12
from build import replace_one
from build_push import _windows
from samples.package import DIST, write_checked

CORE = "C3D_Core_1_86_2_L27_R12A.lsp"
LOADER = "C3D_Load_1_86_2_L27_R12A.lsp"
PRODUCT = "1.86.2-COLLISION-R12A"
PACKAGE = "C3DMOVE_R12A"


def _brand(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    return re.sub(r"R12(?![A-Z0-9])", "R12A", text)


def _scripts(base):
    original, loader = base[r12.CORE], base[r12.LOADER]
    # The product changes but C3D_JogInput_23.dll still reports L27-R12.
    text = replace_one(_brand(original), '(list "C3D_JOG_23" jb-protocol "L27-R12A")',
                       '(list "C3D_JOG_23" jb-protocol "L27-R12")')
    core = _windows(text)
    lines = core.splitlines()
    if (lines[1] != f";;; C3D-PACKAGE {PRODUCT} LOADER=27 INPUT-ABI=23".encode()
            or lines[-1] != f";;; C3D-PACKAGE-END {PRODUCT} LOADER=27".encode()
            or len(lines) != len(original.splitlines())):
        raise ValueError("Unexpected R12A core markers or line count")

    text = replace_one(_brand(loader), "build_branch.py", "build_branch_fix.py")
    text = replace_one(text, "*c3d-l27-r12-file*", "*c3d-l27-r12a-file*")
    text = replace_one(text, f"(vl-file-size jl-path) {len(original)}",
                       f"(vl-file-size jl-path) {len(core)}")
    # The loader checks its own byte count when resolving the APPLOAD folder.
    template = replace_one(text, f"(vl-file-size loc-file) {len(loader)}",
                           "(vl-file-size loc-file) @SIZE@")
    size = len(loader)
    for _ in range(3):
        result = _windows(template.replace("@SIZE@", str(size)))
        if len(result) == size:
            return {CORE: core, LOADER: result}
        size = len(result)
    raise ValueError("Unstable R12A loader size")


def _guide(data):
    text = replace_one(_brand(data), "입력 모듈 태그는 L27-R12A입니다.",
                       "입력 모듈 태그는 기존과 같은 L27-R12입니다.")
    text = replace_one(text, "처음 실행", """R12A 수정 사항

접촉 전이나 후퇴 중인 부품의 접촉 정보가 비어 있을 때 검사가 중단되던
문제를 수정했습니다. 검사 중 오류가 발생하면 항목 번호와 계산 단계가
표시됩니다. 이 통합판에는 수정 내용이 포함되어 있습니다.

처음 실행""")
    return _windows(text)


def package_files():
    """Get a fresh full release from the patched sources without writing files."""
    base = r12.package_files()
    scripts = {name for name in base if name.lower().endswith(".lsp")}
    if scripts != {r12.CORE, r12.LOADER}:
        raise ValueError("Expected only the integrated R12 core and loader")
    files = _scripts(base)
    files.update((name, data) for name, data in base.items() if name not in scripts)
    files["START_HERE.txt"] = _guide(base["START_HERE.txt"])
    return files


def package():
    parts = package_files()
    DIST.mkdir(exist_ok=True)
    write_checked(PACKAGE, parts)
    return DIST / (PACKAGE + ".zip")


if __name__ == "__main__":
    package()
