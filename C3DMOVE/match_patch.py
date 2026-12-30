"""R19N: the match after a native Undo or Redo collects the types of one record once.

Input is the assembled R19M core with LF line endings. Every read stays, and every read of the
match is still compared with all of its codes, values and types.
"""
from build import ROOT, replace_one

HOOKS = (
    # The match holds one record: the last one decoded, then the one that has passed.
    ("  (setq *r19h-fast* T *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T\n"
     "        *c3d-bi-profile* '((TIMING . \"INCLUSIVE\")) rl-ms (getvar \"MILLISECS\")\n",
     "  (setq *r19h-fast* T *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T\n"
     "        *r19h-record* (c3d-r19n-held)\n"
     "        *c3d-bi-profile* '((TIMING . \"INCLUSIVE\")) rl-ms (getvar \"MILLISECS\")\n"),
    ("  (setq gx-raw (c3d-g6b-raw) gx-envelope (c3d-g6b-envelope gx-raw))\n"
     "  (if (and (or (>= (length gx-envelope) 8)",
     "  (setq gx-raw (c3d-g6b-raw) gx-envelope (c3d-g6b-envelope gx-raw))\n"
     "  (if (c3d-r19h-fast-p) (setq *r19h-record* gx-raw))\n"
     "  (if (and (or (>= (length gx-envelope) 8)"),
    # The start goes on with the record of the match. A start without a match has none.
    ("  (if (c3d-r19h-fast-p) (setq *r19h-record* nil *r19g-proved* nil))\n",
     "  (if (c3d-r19h-fast-p) (setq *r19h-record* (if *r19l-reconcile* (c3d-r19n-held)) *r19g-proved* nil))\n"),
)


def wire_match(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/match_once.lsp").read_text(encoding="utf-8")
    hook = ";;; Cancel layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
