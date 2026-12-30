"""Integrate n-body translations with the existing single-frame publish gates."""
from build import ROOT, replace_one


def wire_chain(text):
    # R8 already protects every single-part and two-part move. Both branches
    # still use the exact same SHOW, ALERT, BOUNDARY, CONFIRM and commit gates.
    text = replace_one(text, "*r8-pair* *r8-detail* *r8-verified*",
                       "*r8-pair* *r8-detail* *r8-verified* *r9-chain* *r9-verified*")
    text = replace_one(text, "  (c3d-r8-start)\n", "  (c3d-r9-start)\n")
    text = replace_one(text, "pv-packet (c3d-r8-preview ", "pv-packet (c3d-r9-preview ")
    text = replace_one(text, "두 슬라이더 접촉 시 밀기", "슬라이더 접촉 시 연쇄 밀기")
    text = replace_one(text, "독립 WORLD 슬라이더 2개가 필요합니다.",
                       "평행한 독립 WORLD 슬라이더 2~16개를 지원합니다.")
    # Only certified moving leaves can share faces. Keep every other pair
    # in the ordinary swept-bound and narrow-phase checks.
    text = replace_one(text, """                        (boundp '*r8-verified*) *r8-verified*
                        (c3d-r8-match *r8-verified* ci-a ci-b)""",
                       """                        (c3d-r9-verify-pair ci-a ci-b)""")
    for source in ("*c3d-pv-last*", "ci-source"):
        text = replace_one(text, f"(c3d-r8-check (c3d-get 'POSES {source})",
                           f"(c3d-r9-check (c3d-get 'POSES {source})")
    text = replace_one(text, "(c3d-put 'DRIVE 0.0 (c3d-put 'FOLLOW 0.0 pp-step))",
                       "(c3d-r9-idle-step pp-step)")
    for state in ("*c3d-pv-last*", "pp-next"):
        text = replace_one(text, f"(c3d-r8-result pp-a pp-b {state}",
                           f"(c3d-r9-result pp-a pp-b {state}")
    files = ("src/chain_geometry.lsp", "src/chain.lsp", "src/chain_demo.lsp",
             "samples/C3D_ChainPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R9")'
    return replace_one(text, marker, code + "\n\n" + marker)
