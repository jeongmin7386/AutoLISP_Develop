"""Route the R12A branch presenter through a graph of supported contacts."""
from build import ROOT, replace_one


def wire_merge(text):
    # Parallel box groups can also have multiple independent paths.
    marker = "  (if *r11-relay*\n    (setq *r12-branch*"
    text = replace_one(text, marker, """  (if (c3d-r13-parallel-p)
    (setq *r11-relay* *r9-chain* *r9-chain* nil))
""" + marker)
    text = replace_one(text, "(if (c3d-r12-active) (c3d-r12-run br-next br-part)",
                       "(if (c3d-r12-active) (c3d-r13-run br-next br-part)")
    for state in ("*c3d-pv-last*", "pp-next"):
        text = replace_one(text, f"(c3d-r12-result pp-a pp-b {state}",
                           f"(c3d-r13-result pp-a pp-b {state}")
    text = replace_one(text, "RELAY / BRANCH READY / 슬라이더", "RELAY / BRANCH / MERGE READY / 슬라이더")
    text = replace_one(text, "여러 부품에 동시 전달 가능 / 후퇴하면 분리됩니다.",
                       "분기·합류 밀기 / 후퇴하면 분리됩니다.")
    text = replace_one(text, "경사면 연쇄·분기 밀기를 지원합니다.", "경사면 연쇄·분기·합류 밀기를 지원합니다.")
    text = replace_one(text, "슬라이더 접촉 시 연쇄·분기 밀기", "슬라이더 접촉 시 연쇄·분기·합류 밀기")
    text = replace_one(text, '(strcat "PUSH_" pp-status)',
                       '(c3d-r13-hold-text pp-status (c3d-get \'BLOCK-REASON pp-step))')
    # Exercise the current solver in the previous example's regression command.
    text = replace_one(text, "(c3d-r12-solve bd-parts", "(c3d-r13-solve bd-parts")
    text = replace_one(text, "한 부품에 두 경로가 동시에 닿으면 보류", "두 경로가 함께 한 부품을 밀기")
    text = replace_one(text, '''bd-x 15.0 0.0 nil nil "BLOCKED" '(0.0 0.0 0.0 0.0 0.0 0.0) nil)''',
                       '''bd-x 15.0 0.0 nil nil "PUSH" '(15.0 2.5 -2.5 1.5 1.5 0.5) 2)''')
    # A shared child may have parents at different depths. Roundoff
    # retries must leave room for every upstream part, including the deepest.
    text = replace_one(text, "(c3d-r12-level rl-idx rl-order (c3d-get 'PARENTS rl-step))",
                       "(c3d-r13-level rl-idx rl-order rl-step)")
    files = ("src/merge_geometry.lsp", "src/merge.lsp", "src/merge_demo.lsp",
             "samples/C3D_MergePrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R13")'
    return replace_one(text, marker, code + "\n\n" + marker)
