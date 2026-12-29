"""R19O: the match after a native Undo or Redo takes the types of the stored record once, from its first read.

Input is the assembled R19N core with LF line endings. Every read stays, and every read must repeat all codes
and values of the first one.
"""
from build import ROOT, replace_one

HOOKS = (
    # One call after the first read of the match has been decoded and has passed.
    ("  (if (c3d-r19h-fast-p) (setq *r19h-record* gx-raw))\n", "  (c3d-r19o-typed gx-raw)\n"),
    # Two older comments name the rule that this release changes.
    (";;; commit, and no longer twice. OFF, and no proved record, make every ledger\n"
     ";;; read take all of its types: the user approved one type check for the reads\n"
     ";;; that follow, not for this match.\n",
     ";;; commit, and no longer twice. OFF, and no proved record, make the first\n"
     ";;; ledger read take all of its types. C3D-R19O-TYPED ends that behind it.\n"),
    (";;; and hands it out when nothing differs, as in the start; here the types are\n"
     ";;; part of every comparison. No read and no comparison is left out. A read that\n"
     ";;; differs goes on as it is and is refused where it was refused before.\n",
     ";;; and hands it out when nothing differs, as in the start. No read and no\n"
     ";;; comparison is left out. A read that differs goes on as it is and is refused\n"
     ";;; where it was refused before.\n"),
)


def wire_typed(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/typed_once.lsp").read_text(encoding="utf-8")
    hook = ";;; Cancel layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
