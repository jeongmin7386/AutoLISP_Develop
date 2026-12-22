"""Wire the rotary/slider solver into the existing guarded CMOVE pipeline."""
from build import ROOT, replace_one


def wire_rotary(text):
    text = replace_one(text, "*r12-branch* *r12-guard*",
                       "*r12-branch* *r12-guard* *r14-pair* *r14-guard* *r14-profile*")
    text = replace_one(text, "  (c3d-r12-start)\n", "  (c3d-r14-start)\n")
    text = replace_one(text, "pv-packet (c3d-r12-preview ", "pv-packet (c3d-r14-preview ")
    text = replace_one(text, "(c3d-r12-verify-pair ci-a ci-b ci-margin ci-phase)",
                       """(c3d-r12-verify-pair ci-a ci-b ci-margin ci-phase)
                            (c3d-r14-verify-pair ci-a ci-b ci-margin ci-phase)""")
    # The same presenter owns all receipts and boundary displays. Scope the
    # analytic proof to its checks and the final independently re-read pose.
    for state in ("*c3d-pv-last*", "ci-source"):
        text = replace_one(text, f"(c3d-r12-check (c3d-get 'POSES {state})",
                           f"(c3d-r14-check (c3d-get 'POSES {state})")
    for state in ("*c3d-pv-last*", "pp-next"):
        text = replace_one(text, f"(c3d-r13-result pp-a pp-b {state}",
                           f"(c3d-r14-result pp-a pp-b {state}")
    start = "(defun c3d-ci-commit (ci-source ci-next / ci-poses ci-bound)"
    text = replace_one(text, start, start + "\n  (c3d-r14-commit-guard ci-source ci-next)")
    end = "      (c3d-ci-commit pv-source pv-next)\n      (c3d-r12-guard)"
    text = replace_one(text, end, end + "\n      (c3d-r14-guard)")
    text = replace_one(text, "슬라이더 접촉 시 연쇄·분기·합류 밀기", "슬라이더 연쇄·분기·합류 및 회전 레버 밀기")
    text = replace_one(text, "경사면 연쇄·분기·합류 밀기를 지원합니다.",
                       "경사면 연쇄·분기·합류 밀기를 지원합니다. 예제 13은 회전 레버와 슬라이더를 지원합니다.")
    files = ("src/rotary_geometry.lsp", "src/rotary_layout.lsp", "src/rotary.lsp", "src/rotary_demo.lsp",
             "samples/C3D_RotaryPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R14")'
    return replace_one(text, marker, code + "\n\n" + marker)
