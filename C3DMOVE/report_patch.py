"""R19M: C3DRESULT keeps the start and preview values when AutoCAD raises its own cancel after Esc.

Input is the assembled R19L core with LF line endings. Only the display changes. The line that
writes the values down stays where it is, and the check of the drawing after Esc is not touched.
"""
from build import ROOT, replace_one

HOOKS = (
    # C3D-G6U-RUN catches the error, so what the report needs must outlive C3D-IK-EVENTS.
    ("    *r19b-key* *r19b-points* *r19b-radius* *r19b-last* *r19b-fast* *r19b-full*\n"
     "    *r19b-hits* *r19b-prime-ms* *r19c-tally* *r19c-show-ms* *r19d-active* *r19d-proofs* rc-drive-ms",
     "    *r19b-key* *r19b-points* *r19b-radius* *r19b-last* *r19d-active* *r19d-proofs* rc-drive-ms"),
    ("  gu-r gu-reason gu-recovery gu-geometry-recovery gu-close gu-status *c3d-jm-token*)\n",
     "  *r19b-fast* *r19b-full* *r19b-hits* *r19b-prime-ms* *r19c-tally* *r19c-show-ms* *r19m-drive-ms*\n"
     "  gu-r gu-reason gu-recovery gu-geometry-recovery gu-close gu-status *c3d-jm-token*)\n"),
    ("        rc-drive-ms (c3d-g6af-elapsed rc-drive-ms))\n",
     "        rc-drive-ms (c3d-g6af-elapsed rc-drive-ms) *r19m-drive-ms* rc-drive-ms)\n"),
    # The end of the drag, if AutoCAD broke off before C3D-IK-EVENTS noted it. Otherwise no call is made here.
    ("  (if (not (equal gu-r '(T)))\n    (progn (setq gu-reason (cond (*dc-error*)",
     "  (if (not (equal gu-r '(T)))\n    (progn (if *r19m-drive-ms* (cond (*r19j-stop*) (T (setq *r19j-stop* (getvar \"MILLISECS\")))))\n"
     "      (setq gu-reason (cond (*dc-error*)"),
    # After the check, and only where the drag has failed. A commit does not come here.
    ("      (setq gu-recovery (if (car gu-recovery) (cdr gu-recovery) (cons nil (cdr gu-recovery)))))\n"
     "    (setq gu-recovery '(NOT_NEEDED)))\n",
     "      (setq gu-recovery (if (car gu-recovery) (cdr gu-recovery) (cons nil (cdr gu-recovery))))\n"
     "      (vl-catch-all-apply 'c3d-r19m-report nil))\n"
     "    (setq gu-recovery '(NOT_NEEDED)))\n"),
)


def wire_report(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/late_report.lsp").read_text(encoding="utf-8")
    hook = ";;; Cancel layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
