"""R19H: the reads between CMOVE and the first frame use the comparisons of a commit.

Input is the assembled R19G core with LF line endings. No read is left out.
"""
from build import ROOT, replace_one

HOOKS = (
    # The scope lives in c3d-ik-core and ends just before the first event.
    ("ik-local ik-ref ik-start *c3d-ik-request* *c3d-if-topology*)\n  (if (c3d-g6u-present-p)\n",
     "ik-local ik-ref ik-start *c3d-ik-request* *c3d-if-topology*\n"
     "    *r19h-scope* *r19h-record* *r19h-io* *r19h-ms* *r19c-io-cache* *r19d-live*)\n"
     "  (setq *r19h-scope* T)\n  (if (c3d-g6u-present-p)\n"),
    ("""  (c3d-pv-start)
  (if *r19b-prime-ms*
""", """  (c3d-pv-start)
  (setq *r19h-scope* nil)
  (if *r19b-prime-ms*
"""),
    # SOURCE, OPEN and the three VERIFY reads behind DRIVE-START-MS.
    ("(setq gu-raw (c3d-g6b-raw) gu-record (c3d-g6b-record gu-raw))",
     "(setq gu-r (c3d-r19h-run 'SOURCE 'c3d-r19h-source nil) gu-raw (car gu-r) gu-record (cadr gu-r))"),
    ("ik-start (c3d-g6u-start ik-source ik-ref)", "ik-start (c3d-r19h-run 'OPEN 'c3d-g6u-start (list ik-source ik-ref))"),
    ("gu-r (c3d-g6-motion-observe 'c3d-g6b-io nil gu-last gu-last))\n  (if (not (equal gu-r '(T))) (c3d-d6c-fail (cdr gu-r))) '(T))",
     "gu-r (c3d-r19h-run 'VERIFY 'c3d-g6-motion-observe (list 'c3d-g6b-io nil gu-last gu-last)))\n"
     "  (if (not (equal gu-r '(T))) (c3d-d6c-fail (cdr gu-r))) '(T))"),
    ("  (c3d-bi-time 'LEDGER-READ bi-ms)\n  gn-raw)", "  (c3d-bi-time 'LEDGER-READ bi-ms)\n  (c3d-r19h-same gn-raw))"),
    # One encoding per decoded value.
    ("""(defun c3d-r19e-exact-p (re-data re-raw)
  (or (and (c3d-r19e-stored-p re-raw) (equal re-data (cadr *r19e-stored*)))
      (c3d-g6n-flat-equal-p (c3d-g6n-pack re-data) (c3d-g6n-payload re-raw))))""",
     """(defun c3d-r19e-exact-p (re-data re-raw)
  (or (c3d-r19h-exact-p re-data re-raw)
      (and (or (and (c3d-r19e-stored-p re-raw) (equal re-data (cadr *r19e-stored*)))
               (c3d-g6n-flat-equal-p (c3d-g6n-pack re-data) (c3d-g6n-payload re-raw)))
           (c3d-r19h-exact re-data))))"""),
    ("        (c3d-au1-same-p (c3d-take 4 gb-row) (c3d-take 4 gb-other))\n",
     "        (c3d-au1-same-p (c3d-take 3 gb-row) (c3d-take 3 gb-other))\n"
     "        (c3d-r19h-definition-p (nth 3 gb-other) (nth 3 gb-row))\n"),
    ("(cons 'DRIVE-START-MS rc-drive-ms)) (c3d-r19c-means)",
     "(cons 'DRIVE-START-MS rc-drive-ms)) (c3d-r19h-report rc-drive-ms) (c3d-r19c-means)"),
    ("(setq *r19g-defs* nil)\n", "(setq *r19g-defs* nil)\n(setq *r19h-exact* nil)\n"),
)


def wire_start(text):
    for old, new in HOOKS:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/start_drive.lsp").read_text(encoding="utf-8")
    # The layer stands before the first function that calls it.
    return replace_one(text, "(defun c3d-g6n-flat-equal-p ", layer + "\n(defun c3d-g6n-flat-equal-p ")
