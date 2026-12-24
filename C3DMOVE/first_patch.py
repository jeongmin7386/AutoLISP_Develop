"""R19L: the first start decodes a record once and does not encode it again.

Input is the assembled R19K core with LF line endings. The ledger and the solids are checked as
often as before. The decoder takes every type of a record that it decodes; R19K took them once
more when it compared that record with its own encoding.
"""
from build import ROOT, replace_one

HOOKS = (
    # The decoder notes the only two forms that the encoder would write otherwise.
    ("      (cons gn-x (c3d-r19d-decode (1+ gn-depth))))\n",
     "      (c3d-r19l-pair (cons gn-x (c3d-r19d-decode (1+ gn-depth)))))\n"),
    ("(c3d-r19d-typed-p *g6n-stream*)", "(c3d-r19l-typed-p gn-payload)"),
    ("(defun c3d-g6b-unpack (gb-raw / gb-doc gb-value *r19e-typed*)",
     "(defun c3d-g6b-unpack (gb-raw / gb-doc gb-value *r19e-typed* *r19l-strict*)"),
    ("        (setq *c3d-g6b-unpack-cache* (list gb-doc gb-raw gb-value)))\n      gb-value)))",
     "        (setq *c3d-g6b-unpack-cache* (list gb-doc gb-raw gb-value)))\n      (c3d-r19l-exact gb-value))))"),
    # The match with the drawing after a native Undo or Redo. Other commands keep theirs.
    ("(setq gu-r (c3d-g6b-reconcile))", "(setq gu-r (c3d-r19l-reconcile))"),
    ("*r19j-stop* *r19j-check*)\n", "*r19j-stop* *r19j-check*\n    *r19l-reconcile*)\n"),
    # The wait of the user before the first frame holds that match as well.
    ("""    (list (cons 'START-TOTAL-MS (+ rh-source rh-open rh-drive)) (cons 'START-SOURCE-MS rh-source)
      (cons 'START-OPEN-MS rh-open) (cons 'START-VERIFY-MS (c3d-get 'VERIFY *r19h-ms*))
      (cons 'START-IO *r19h-io*))))
""", """    (append (list (cons 'START-TOTAL-MS (+ (c3d-r19l-ms) rh-source rh-open rh-drive)) (cons 'START-SOURCE-MS rh-source)
      (cons 'START-OPEN-MS rh-open) (cons 'START-VERIFY-MS (c3d-get 'VERIFY *r19h-ms*))
      (cons 'START-IO *r19h-io*)) (c3d-r19l-report))))
"""),
    ("LEDGER-READ COMPARE DECODE GUARD GUARD-SAME RECORD-TYPES ENCODE-SAME)",
     "LEDGER-READ COMPARE DECODE DECODE-EXACT GUARD GUARD-SAME RECORD-TYPES ENCODE-SAME)"),
    (";;; types match the last record this session proved, or when its own encoding\n"
     ";;; gives the same record again.",
     ";;; types match the last record this session proved, or when it is exactly what\n"
     ";;; the encoder writes for its value."),
    (";;; The decoded value whose encoding was last found identical to its record.\n",
     ";;; The decoded value whose record was last found to be exactly its encoding.\n"),
)


def wire_first(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/first_start.lsp").read_text(encoding="utf-8")
    hook = ";;; Cancel layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
