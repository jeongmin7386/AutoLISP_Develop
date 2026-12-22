"""Attach direct lever contacts to the common frame and commit checks."""
from build import ROOT, replace_one


def wire_lever(text):
    locals15 = "*r15-group* *r15-guard*"
    text = replace_one(text, locals15, locals15 + " *r16-group* *r16-guard*")
    for call in ("  (c3d-r15-start)\n", "pv-packet (c3d-r15-preview ",
                 "(c3d-r15-check (c3d-get 'POSES *c3d-pv-last*)",
                 "(c3d-r15-check (c3d-get 'POSES ci-source)",
                 "(c3d-r15-result pp-a pp-b *c3d-pv-last*",
                 "(c3d-r15-result pp-a pp-b pp-next"):
        text = replace_one(text, call, call.replace("r15-", "r16-"))
    proof = "(c3d-r15-verify-pair ci-a ci-b ci-margin ci-phase)"
    text = replace_one(text, proof, proof + "\n                            " + proof.replace("r15-", "r16-"))
    guard = "  (c3d-r15-commit-guard ci-source ci-next)"
    text = replace_one(text, guard, "  (c3d-r16-commit-guard ci-source ci-next)\n" + guard)
    end = "      (c3d-r14-guard)\n      (c3d-r15-guard)"
    text = replace_one(text, end, end + "\n      (c3d-r16-guard)")
    text = replace_one(text, "예제 13은 레버와 슬라이더, 14는 회전·직선 4부품 연쇄 밀기를 지원합니다.",
                       "예제 13은 레버와 슬라이더, 14는 회전·직선 연쇄, 15는 레버 3개의 직접 접촉을 지원합니다.")
    files = ("src/lever_geometry.lsp", "src/lever_layout.lsp", "src/lever.lsp",
             "src/lever_demo.lsp", "samples/C3D_LeverPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R16")'
    return replace_one(text, marker, code + "\n\n" + marker)
