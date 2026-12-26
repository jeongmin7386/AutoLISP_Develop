"""Install the mixed train without changing any previous topology or native ABI."""
from build import ROOT, replace_one


def wire_mixed(text):
    locals14 = "*r14-pair* *r14-guard* *r14-profile*"
    text = replace_one(text, locals14, locals14 + " *r15-group* *r15-guard*")
    for call in ("  (c3d-r14-start)\n", "pv-packet (c3d-r14-preview ",
                 "(c3d-r14-check (c3d-get 'POSES *c3d-pv-last*)",
                 "(c3d-r14-check (c3d-get 'POSES ci-source)",
                 "(c3d-r14-result pp-a pp-b *c3d-pv-last*",
                 "(c3d-r14-result pp-a pp-b pp-next"):
        text = replace_one(text, call, call.replace("r14-", "r15-"))
    proof = "(c3d-r14-verify-pair ci-a ci-b ci-margin ci-phase)"
    text = replace_one(text, proof, proof + "\n                            " + proof.replace("r14-", "r15-"))
    guard = "  (c3d-r14-commit-guard ci-source ci-next)"
    text = replace_one(text, guard, "  (c3d-r15-commit-guard ci-source ci-next)\n" + guard)
    end = "      (c3d-ci-commit pv-source pv-next)\n      (c3d-r12-guard)\n      (c3d-r14-guard)"
    text = replace_one(text, end, end + "\n      (c3d-r15-guard)")
    text = replace_one(text, "예제 13은 회전 레버와 슬라이더를 지원합니다.",
                       "예제 13은 레버와 슬라이더, 14는 회전·직선 4부품 연쇄 밀기를 지원합니다.")
    files = ("src/mixed_geometry.lsp", "src/mixed_layout.lsp", "src/mixed.lsp",
             "src/mixed_demo.lsp", "samples/C3D_MixedPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R15")'
    return replace_one(text, marker, code + "\n\n" + marker)
