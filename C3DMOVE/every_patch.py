"""R19K: every mechanism confirms through the single publication of the profile cam.

Input is the assembled R19J core with LF line endings. No check is added or left
out in that publication; the seven approved places stay the same code places.
"""
from build import ROOT, replace_one

HOOKS = (
    # The one call that confirms a drag.
    ("""  (if *r19b-prime-ms*
    (setq jm-r (c3d-r19c-commit))
    (progn (c3d-pv-commit) (setq jm-r (c3d-g6u-end nil))))
""", "  (setq jm-r (c3d-r19c-commit))\n"),
    # *r19c-single* is bound by that commit alone. The kind of mechanism is no
    # part of the frame: its checks ran before and compare every mate again.
    ("""  (and (boundp '*r19c-single*) *r19c-single*
       (c3d-r19-active)
""", """  (and (boundp '*r19c-single*) *r19c-single*
"""),
    ('(c3d-r19c-stats "PROFILE_NO_CHANGE" rc-all)', '(c3d-r19c-stats (c3d-r19k-path "NO_CHANGE") rc-all)'),
    ('(c3d-r19c-stats "PROFILE_SINGLE_PUBLISH" rc-all)', '(c3d-r19c-stats (c3d-r19k-path "SINGLE_PUBLISH") rc-all)'),
    (";;; Replaces STEP + FINISH for a confirmed PROFILE cam. An unmoved click keeps\n",
     ";;; Replaces STEP + FINISH for every confirmed drag. An unmoved click keeps\n"),
    # Boxes, ramps, levers and cylinders are proved by the DLL as well.
    (";;; Called before every write, UNDO command, COM or DLL call of a commit.\n",
     """;;; Called before every write, UNDO command and COM call of a commit. The shape
;;; proofs of the collision DLL all run before CHECK, and CHECK is always full.
"""),
    # Start and preview values for every mechanism, in the same order as before.
    ("""  (if *r19b-prime-ms*
    (setq *r19c-tally* '(0 0.0 0.0 0.0 0.0) *r19c-show-ms* 0.0
          rc-drive-ms (c3d-g6af-elapsed rc-drive-ms)))
""", """  (setq *r19c-tally* '(0 0.0 0.0 0.0 0.0) *r19c-show-ms* 0.0
        rc-drive-ms (c3d-g6af-elapsed rc-drive-ms))
"""),
    ("""  (if *r19b-prime-ms*
    (setq *c3d-if-profile* (append *c3d-if-profile* (list
      (cons 'PROFILE-PRIME-MS *r19b-prime-ms*) (cons 'PREVIEW-SAMPLEAT *r19b-fast*)
      (cons 'PREVIEW-TRACK *r19b-full*) (cons 'PREVIEW-REUSE *r19b-hits*)
      (cons 'DRIVE-START-MS rc-drive-ms)) (c3d-r19h-report rc-drive-ms) (c3d-r19c-means) (c3d-r19c-model))))
""", "  (setq *c3d-if-profile* (append *c3d-if-profile* (c3d-r19k-report rc-drive-ms)))\n"),
)


def wire_every(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/every_commit.lsp").read_text(encoding="utf-8")
    hook = "(defun c3d-r19c-stats "
    return replace_one(text, hook, layer + "\n" + hook)
