"""R19G: ledger types proved once per record, solid definitions encoded once per session.

Input is the assembled R19F core with LF line endings.
"""
from build import replace_one
from quick_patch import replace_functions

HOOKS = (
    # The first full guard of a commit compared every type of the record it read.
    ("""(c3d-g6n-fail "BIND_LEDGER_CHANGED"))
      (setq gb-record (c3d-g6b-record (c3d-get 'RAW *c3d-g6b-context*)))
""", """(c3d-g6n-fail "BIND_LEDGER_CHANGED"))
      (c3d-r19g-prove (c3d-get 'RAW *c3d-g6b-context*))
      (setq gb-record (c3d-g6b-record (c3d-get 'RAW *c3d-g6b-context*)))
"""),
    # Called only after header and payload of the stored record matched with types.
    ("""(defun c3d-r19e-stored (re-raw re-payload)
""", """(defun c3d-r19e-stored (re-raw re-payload)
  (c3d-r19g-prove re-raw)
"""),
    ("(c3d-g6b-canonical (reverse gb-raw)) (c3d-g6b-canonical (c3d-get 'DEFINITION gb-body))",
     "(c3d-g6b-canonical (reverse gb-raw)) (c3d-r19g-definition (c3d-get 'DEFINITION gb-body))"),
    # A definition stands at depth 3 of the envelope. Its parents have already put
    # tokens on the stream; c3d-r19g-alone starts from none and passes by.
    ("""    ((listp gn-x)
      ;; Numeric length proves a proper list and is its exact encoded count.
""", """    ((and (= gn-depth 3) *g6n-stream* (listp gn-x) (c3d-r19g-splice gn-x)))
    ((listp gn-x)
      ;; Numeric length proves a proper list and is its exact encoded count.
"""),
    ("(setq *c3d-rp-pack-active* nil *c3d-rp-pack-cache* nil)\n",
     "(setq *c3d-rp-pack-active* nil *c3d-rp-pack-cache* nil)\n(setq *r19g-defs* nil)\n"),
    ("        LEDGER-READ COMPARE DECODE GUARD GUARD-SAME)",
     "        LEDGER-READ COMPARE DECODE GUARD GUARD-SAME RECORD-TYPES ENCODE-SAME)"),
    ("    *r19e-still* *r19e-stored*\n", "    *r19e-still* *r19e-stored* *r19g-proved*\n"),
)


def wire_once(text):
    text = replace_functions(text, "once_commit.lsp")
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    return text
