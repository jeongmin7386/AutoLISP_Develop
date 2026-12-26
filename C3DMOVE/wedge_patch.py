"""Add an inclined-pair branch to the guarded R9 preview and commit."""
from build import ROOT, replace_one


def wire_wedge(text):
    text = replace_one(text, "*r8-verified* *r9-chain* *r9-verified*",
                       "*r8-verified* *r9-chain* *r9-verified* *r10-wedge* *r10-verified*")
    text = replace_one(text, "  (c3d-r9-start)\n", "  (c3d-r10-start)\n")
    text = replace_one(text, "pv-packet (c3d-r9-preview ", "pv-packet (c3d-r10-preview ")
    text = replace_one(text, "슬라이더 접촉 시 연쇄 밀기", "슬라이더 접촉 시 연쇄·경사면 밀기")
    text = replace_one(text, "평행한 독립 WORLD 슬라이더 2~16개를 지원합니다.",
                       "평행 슬라이더 2~16개 또는 서로 다른 축의 경사면 슬라이더 2개를 지원합니다.")
    # Share the existing single-leaf WORLD binding checks. The R8/R9
    # branches still require a verified box, with no ramp fallback.
    text = replace_one(text, "(defun c3d-r8-axis-body (pa-part pa-model pa-poses / pa-j",
        """(defun c3d-r8-axis-body (pa-part pa-model pa-poses)
  (c3d-r10-axis-body pa-part pa-model pa-poses nil))

(defun c3d-r10-axis-body (pa-part pa-model pa-poses pa-incline / pa-ramp pa-j""")
    text = replace_one(text, '(equal "BOX" (C3D_CI22_BOX_7 pa-id))',
        """(or (equal "BOX" (C3D_CI22_BOX_7 pa-id))
               (and pa-incline (setq pa-ramp (c3d-r10-ramp pa-id))))""")
    text = replace_one(text, "(append (list (cons 'RAW-BOX (cdr pa-row))",
        """(append (if pa-ramp (list (cons 'RAMP pa-ramp)))
                (list (cons 'RAW-BOX (cdr pa-row))""")
    # A ramp pair's AABBs may overlap even at rest. For that precise
    # pair only, use the verified normal gap instead of either AABB gap.
    text = replace_one(text, """(and ci-strict (= ci-margin 0.0)
                        (member ci-phase '("PREVIEW" "COMMIT"))
                        (c3d-r9-verify-pair ci-a ci-b))""", """(and ci-strict (member ci-phase '("PREVIEW" "COMMIT"))
                        (or (and (= ci-margin 0.0) (c3d-r9-verify-pair ci-a ci-b))
                            (c3d-r10-verify-pair ci-a ci-b ci-margin ci-phase)))""")
    for source in ("*c3d-pv-last*", "ci-source"):
        text = replace_one(text, f"(c3d-r9-check (c3d-get 'POSES {source})",
                           f"(c3d-r10-check (c3d-get 'POSES {source})")
    text = replace_one(text, """'(BOUND-SOURCE . "SWEPT_AABB") (cons 'CLEARANCE *ci-margin*)
          (cons 'PAIR (c3d-get 'PAIR pr-hit))""", """(cons 'BOUND-SOURCE (c3d-get 'METHOD pr-hit)) (cons 'CLEARANCE *ci-margin*)
          (cons 'PAIR (c3d-get 'PAIR pr-hit))""")
    files = ("src/wedge_geometry.lsp", "src/wedge.lsp", "src/wedge_demo.lsp",
             "samples/C3D_WedgePrep_L27.lsp")
    code = "\n\n".join((ROOT / f).read_text(encoding="utf-8-sig").rstrip() for f in files)
    marker = '(setq *c3d-jb-loaded-product* "1.86.2-COLLISION-R10")'
    return replace_one(text, marker, code + "\n\n" + marker)
