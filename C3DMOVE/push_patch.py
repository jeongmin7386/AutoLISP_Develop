"""Patch the R8 build, preserving R7's one-part solver and write transaction."""
from textwrap import indent

from build import ROOT, replace_one


def wire_push(text):
    code = "\n".join((ROOT / "src" / name).read_text(encoding="utf-8")
                     for name in ("push_geometry.lsp", "push.lsp", "push_demo.lsp"))
    mark = ";;; Return (actual-snapshot native-receipt optional-boundary-direction)."
    text = replace_one(text, mark, code + "\n" + mark)
    text = replace_one(text, "*ci-hold* *ci-accepted* *ci-model-pair*",
                       "*ci-hold* *ci-accepted* *ci-model-pair* *r8-pair* *r8-detail* *r8-verified*")
    text = replace_one(text, '(c3d-ci-begin)\n  (setq jm-doc',
                       '(c3d-ci-begin)\n  (c3d-r8-start)\n  (setq jm-doc')
    text = replace_one(text, "pv-packet (c3d-r7-preview pv-next pv-part pv-local pv-request pv-plan)",
                       "pv-packet (c3d-r8-preview pv-next pv-part pv-local pv-request pv-plan)")
    # A free push has no blocking normal. Still return the exact accepted
    # two-part poses and q rather than the original single-part proposal.
    start = text.index('  (if (and (caddr pv-packet)')
    end = text.index('  (setq *c3d-if-profile*', start)
    text = replace_one(text, text[start:end], """  (if (and (caddr pv-packet) (not (equal (car pv-show) "STOP")))
    (setq pv-r (c3d-put 'BOUNDARY-DIRECTION (caddr pv-packet) pv-r)))
  (if (equal (car pv-show) "PREVIEW_SHOWN")
    (setq pv-plan (c3d-put 'POSES (c3d-get 'POSES pv-next)
      (c3d-put 'COORDINATES (c3d-get 'COORDINATES pv-next) pv-plan))))
""")
    # Count every pair. A proven separating axis replaces the padded sweep
    # only for the two identified slider leaves, never for a third body.
    start = text.index("          (if (= ci-gap 0.0)", text.index("(defun c3d-ci-assess "))
    end = text.index("\n  ;; Only an actual solid intersection", start)
    checks = text[start:end]
    if not checks.endswith("(c3d-get 'PATH ci-b))))))))"):
        raise ValueError("R7 pair assessment changed")
    text = replace_one(text, checks, """          (if (not (and ci-strict (= ci-margin 0.0)
                        (member ci-phase '("PREVIEW" "COMMIT"))
                        (boundp '*r8-verified*) *r8-verified*
                        (c3d-r8-match *r8-verified* ci-a ci-b)))
            (progn
""" + indent(checks, "    ") + "))")
    text = replace_one(text, """(setq *ci-check* (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies*
        (c3d-get 'POSES ci-source) ci-poses "COMMIT"))""",
        """(setq *ci-check* (c3d-r8-check (c3d-get 'POSES ci-source) ci-poses "COMMIT"))""")
    text = replace_one(text, "MODE COLLISION COLLISION-HOLD PATH-ENGINE",
                       "MODE COLLISION PUSH COLLISION-HOLD PATH-ENGINE")
    text = replace_one(text, "(cons 'COLLISION-HOLD *ci-hold*)",
                       "(cons 'PUSH *r8-detail*) (cons 'COLLISION-HOLD *ci-hold*)")
    text = replace_one(text, "관계가 없는 그룹은 구동 중 현재 자세를 유지합니다.",
                       "독립 그룹은 C3DPUSH로 접촉 밀기를 켠 경우에만 함께 움직입니다.")
    text = replace_one(text, "단일 WORLD 슬라이더의 정지 경계를 이분법으로 탐색합니다.",
                       "단일 슬라이더와 밀기 대상의 정지 경계를 이분법으로 탐색합니다.")
    return text
