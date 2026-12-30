"""Build the APPLOAD-only patch for drawings already running 1.86.2 R12."""
from build import ROOT
from build_branch import PRODUCT
from build_push import _windows
from samples.package import DIST

NAME = "C3D_BranchFix_R12A.lsp"


def render():
    # Share the solver and virtual command with the full R12A release.
    # The product gate prevents installing R12 definitions over another core.
    source = "\n\n".join((ROOT / "src" / file).read_text(encoding="utf-8-sig").rstrip()
                         for file in ("branch_geometry.lsp", "branch_demo.lsp"))
    return _windows(f''';;; C3DMOVE L27 R12A / APPLOAD after the original R12 in this drawing.
;;; No DLL reload, drawing changes, or changes to the base product identifier.
(if (and (boundp '*c3d-jb-loaded-product*)
         (equal *c3d-jb-loaded-product* "{PRODUCT}"))
  (progn
{source}

    (princ "\\n[C3D R12A] 현재 도면에 분기 밀기 패치를 적용했습니다. C3DBRANCHTEST를 실행하세요."))
  (princ "\\n[C3D R12A] 패치 미적용 / R12 로더가 실행된 도면에서만 사용하세요. R12A 통합판에는 이미 포함되어 있습니다."))
(princ)
''')


if __name__ == "__main__":
    DIST.mkdir(exist_ok=True)
    (DIST / NAME).write_bytes(render())
