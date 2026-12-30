"""R19J: the last check after Esc or a refusal compares as fast as a commit.

Input is the assembled R19I core with LF line endings. No read and no type check is left out.
"""
from build import ROOT, replace_one

HOOKS = (
    # The one read that shows a cancelled or refused drag wrote nothing.
    ("        gu-r (c3d-g6u-observe-unwritten gu-last))\n", "        gu-r (c3d-r19j-unwritten gu-last gu-cancel))\n"),
    # A break by Esc after the reading counts like one during the reading.
    ("  (setq gz-first (c3d-g6-motion-observe 'c3d-g6b-io nil gz-last gz-last)\n", "  (setq gz-first (c3d-r19j-look gz-last)\n"),
    ("      gz-next (c3d-g6-motion-observe 'c3d-g6b-io nil gz-last gz-last)\n", "      gz-next (c3d-r19j-look gz-last)\n"),
    # A refusal for the codes of the ledger never rests on a caught error.
    ("  (and (if (eq (car rc-types) T) (c3d-r19g-ints-p (mapcar 'car rc-live))\n",
     "  (and (if (eq (car rc-types) T) (c3d-r19j-ints-p (mapcar 'car rc-live))\n"),
    # The wait of the user: from the end of the drag to the end of that check.
    ("    jm-error (if (not (car jm-r)) (cdr jm-r))\n",
     "    *r19j-stop* (getvar \"MILLISECS\") jm-error (if (not (car jm-r)) (cdr jm-r))\n"),
    ("    *r19h-scope* *r19h-record* *r19h-io* *r19h-ms* *r19c-io-cache* *r19d-live*)\n",
     "    *r19h-scope* *r19h-record* *r19h-io* *r19h-ms* *r19c-io-cache* *r19d-live* *r19j-stop* *r19j-check*)\n"),
    ("      (c3d-g6u-run ik-start))))\n", "      (c3d-r19j-report (c3d-g6u-run ik-start)))))\n"),
)


def wire_cancel(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/cancel_check.lsp").read_text(encoding="utf-8")
    hook = ";;; Click layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
