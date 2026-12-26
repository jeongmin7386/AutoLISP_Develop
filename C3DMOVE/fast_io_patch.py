"""Use typed DXF projections only inside the scoped profile commit."""
from build import ROOT, replace_one


def wire_fast_io(text):
    helpers = (ROOT / "src" / "fast_io.lsp").read_text(encoding="utf-8-sig").strip()
    anchor = "(defun c3d-g6n-flat-equal-p (gn-left gn-right / gn-ok gn-a gn-b gn-type)"
    text = replace_one(text, anchor, helpers + "\n\n" + anchor)
    branch = "    ((and gn-ok (eq gn-left gn-right)) T)"
    text = replace_one(text, branch, branch + """
    ((and gn-ok (boundp '*r19c-io*) (eq *r19c-io* T) (>= (length gn-left) 32))
      (c3d-r19c-rows-p gn-left gn-right))""")
    capture = """  (setq *pd-nodes* 0 gn-def (c3d-pd-block-tree (cdr (assoc 2 gn-raw)) nil))"""
    return replace_one(text, capture, capture + """
  (if (and (boundp '*r19c-io*) (eq *r19c-io* T)
           (boundp '*c3d-g6b-context*) *c3d-g6b-context*)
    (setq gn-def (c3d-r19c-definition gn-id gn-handle gn-e gn-def)))""")
