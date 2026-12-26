"""Extend the proven R11 presenter and CI guard with the R12 contact tree."""
from build import ROOT, replace_one


def wire_branch(text):
    text = replace_one(text, "*r11-relay* *r11-verified*",
                       "*r11-relay* *r11-verified* *r12-branch* *r12-guard*")
    text = replace_one(text, "  (c3d-r11-start)\n", "  (c3d-r12-start)\n")
    text = replace_one(text, "pv-packet (c3d-r11-preview ", "pv-packet (c3d-r12-preview ")
    text = replace_one(text, "평행축 밀기와 서로 다른 축의 경사면 연쇄 밀기를 지원합니다.",
                       "평행축 밀기와 경사면 연쇄·분기 밀기를 지원합니다.")
    text = replace_one(text, "RELAY READY / 슬라이더", "RELAY / BRANCH READY / 슬라이더")
    text = replace_one(text, "경사면 접촉 순서대로 밀고 후퇴하면 분리됩니다.",
                       "여러 부품에 동시 전달 가능 / 후퇴하면 분리됩니다.")
    text = replace_one(text, "(c3d-r11-verify-pair ci-a ci-b ci-margin ci-phase)",
                       "(c3d-r12-verify-pair ci-a ci-b ci-margin ci-phase)")
    # Guard both sides of the collision check. Its legacy Off path skips
    # model checks, even if the last preview used an active contact tree.
    begin = "(defun c3d-ci-commit (ci-source ci-next / ci-poses ci-bound)"
    text = replace_one(text, begin, begin + "\n  (c3d-r12-guard)")
    end = "      (c3d-ci-commit pv-source pv-next)"
    text = replace_one(text, end, end + "\n      (c3d-r12-guard)")
    for source in ("*c3d-pv-last*", "ci-source"):
        text = replace_one(text, f"(c3d-r11-check (c3d-get 'POSES {source})",
                           f"(c3d-r12-check (c3d-get 'POSES {source})")
    # The serial retry shortens upstream motion more than downstream motion.
    # Siblings should share a depth even when the drawing order is reversed.
    text = replace_one(text, "(setq rl-rank (c3d-g6-index-of rl-idx rl-order)",
                       "(setq rl-rank (c3d-r12-level rl-idx rl-order (c3d-get 'PARENTS rl-step))")
    text = replace_one(text, "슬라이더 접촉 시 연쇄·경사면 밀기", "슬라이더 접촉 시 연쇄·분기 밀기")
    for state in ("*c3d-pv-last*", "pp-next"):
        text = replace_one(text, f"(c3d-r9-result pp-a pp-b {state}",
                           f"(c3d-r12-result pp-a pp-b {state}")
    files = ("src/branch_geometry.lsp", "src/branch.lsp", "src/branch_demo.lsp",
             "samples/C3D_BranchPrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R12")'
    return replace_one(text, marker, code + "\n\n" + marker)
