"""R19P: of two full reads without a write of the commit in between, only the later one stays.

Input is the assembled R19O core with LF line endings. The other hooks keep results that the commit
worked out twice: the types of the rows it has encoded and the value they decode to.
"""
from build import ROOT, replace_one

# Guards that a full guard follows before the next write.
AHEAD = (
    # The commit reads its source next, after the input has been closed.
    ("  (c3d-r19i-check 'CLICK) '(T))", "  '(T))"),
    # Behind the interference check. CHECK of the transaction reads next.
    ("      (c3d-ci-recheck ci-bound)\n      (c3d-g6u-verify))))",
     "      (c3d-ci-recheck ci-bound)\n      (c3d-r19p-ahead 'ALL 'c3d-g6u-verify nil))))"),
    # Behind UNDO BEGIN, and the three of APPLY that stood on it. Each entity write has its own full guard.
    ("      (if (car gm-r) (c3d-g6-motion-observe *g6m-backend* gm-frame gm-open gm-last) gm-r))\n    ((eq gm-stage 'APPLY)",
     "      (if (car gm-r)\n        (c3d-r19p-ahead 'ALL 'c3d-g6-motion-observe (list *g6m-backend* gm-frame gm-open gm-last)) gm-r))\n"
     "    ((eq gm-stage 'APPLY)"),
    ("        (setq gm-r (c3d-r19e-keep 'c3d-g6-motion-observe (list *g6m-backend* gm-frame gm-open gm-last))))",
     "        (setq gm-r (c3d-r19p-ahead 'ALL 'c3d-g6-motion-observe (list *g6m-backend* gm-frame gm-open gm-last))))"),
    ("      (c3d-r19e-keep 'c3d-g6b-frame-check (list gn-frame))\n"
     "      (if (not (c3d-get 'OPEN *c3d-g6b-context*)) (c3d-g6n-fail \"NATIVE_APPLY_WITHOUT_UNDO\"))",
     "      (c3d-r19p-ahead 'ALL 'c3d-g6b-frame-check (list gn-frame))\n"
     "      (if (not (c3d-get 'OPEN *c3d-g6b-context*)) (c3d-g6n-fail \"NATIVE_APPLY_WITHOUT_UNDO\"))"),
    ("  ;; its own full guard.\n  (c3d-r19e-keep 'c3d-g6b-guard nil)",
     "  ;; its own full guard.\n  (c3d-r19p-ahead 'ALL 'c3d-g6b-guard nil)"),
    # Behind the stored record. The transforms prepared here are published only behind the full guard below.
    ("  (setq gb-now (c3d-g6b-guard))\n  (setq gb-sync ", "  (setq gb-now (c3d-r19p-ahead 'SOLIDS 'c3d-g6b-guard nil))\n  (setq gb-sync "),
)

GUARD = (
    (";;; NIL: no usable guard. OFF: a rollback or block began, so every later guard\n"
     ";;; of this commit is full. Otherwise (raw bodies outside open result).\n",
     ";;; NIL: no usable guard. OFF: a rollback or block began, so every later guard\n"
     ";;; of this commit is full. Otherwise (raw bodies outside open result) of the last\n"
     ";;; full guard, with T as a sixth entry once something outside was called.\n"),
    ("  (if (c3d-r19e-commit-p) (setq *r19e-still* nil))\n  T)\n\n(defun c3d-r19e-stop ()",
     "  (if (and (c3d-r19e-commit-p) (boundp '*r19e-still*) *r19e-still* (not (nth 5 *r19e-still*)))\n"
     "    (setq *r19e-still* (append *r19e-still* '(T))))\n  T)\n\n(defun c3d-r19e-stop ()"),
    (";;; Marks one of the seven places. The mark ends with the call.\n",
     ";;; Marks a guard right behind a full one, with no outside call in between. The\n"
     ";;; mark ends with the call.\n"),
    ("       (boundp '*r19e-still*) *r19e-still*\n       (eq (nth 0 *r19e-still*)",
     "       (boundp '*r19e-still*) *r19e-still* (not (nth 5 *r19e-still*))\n       (eq (nth 0 *r19e-still*)"),
    ("  ;; every guard. Only the second full read of an untouched drawing is left out.\n"
     "  (if (c3d-r19e-still-p)\n    (progn (c3d-bi-time 'GUARD-SAME bi-ms) (nth 4 *r19e-still*))\n    (progn\n"
     "      ;; A guard that fails below leaves nothing to stand on.\n      (c3d-r19e-moved)\n",
     "  ;; every guard. Left out is only a full read right behind another one, or one\n"
     "  ;; that another one follows before the next write.\n"
     "  (if (setq gb-all (c3d-r19p-kept))\n    (progn (c3d-bi-time 'GUARD-SAME bi-ms) gb-all)\n    (progn\n"
     "      ;; A guard that fails below leaves nothing to stand on.\n      (c3d-r19p-none)\n"),
)

# Before the write of the record, three reads of it followed each other. The last one stays, directly in front of it.
LEDGER = (
    (";;; Read the old envelope once for the three extension decisions. The store\n"
     ";;; still performs both raw compare-and-swaps and independent write readback.\n",
     ";;; Read the old envelope once for the three extension decisions. The store\n"
     ";;; still compares the record directly in front of its write and reads it back.\n"),
    ("    ri-before (c3d-g6b-raw))\n",
     "    ri-before (if (c3d-r19p-publish-p) (c3d-get 'RAW *c3d-g6b-context*) (c3d-g6b-raw)))\n"),
    ("  (setq bi-ms (c3d-bi-clock) bi-result (progn\n"
     "  (if (not (c3d-g6n-flat-equal-p gn-before (c3d-g6b-raw))) (c3d-g6n-fail \"STORE_CAS_CHANGED\"))\n",
     "  (setq bi-ms (c3d-bi-clock) bi-result (progn\n"
     "  (if (not (or (c3d-r19p-publish-p) (c3d-g6n-flat-equal-p gn-before (c3d-g6b-raw))))\n"
     "    (c3d-g6n-fail \"STORE_CAS_CHANGED\"))\n"),
)

OWN = (
    ("(defun c3d-r19g-splice (gn-x / rg-row rg-item rg-own)", "(defun c3d-r19g-splice (gn-x / rg-row rg-item rg-own rg-older)"),
    ("      (setq *g6n-stream* (append rg-own *g6n-stream*))\n      T)))",
     "      (setq rg-older *g6n-stream* *g6n-stream* (append rg-own rg-older))\n"
     "      (c3d-r19p-mark gn-x rg-own rg-older)\n      T)))"),
    ("(defun c3d-g6n-pack (gn-value / *g6n-stream* gn-scoped gn-payload)",
     "(defun c3d-g6n-pack (gn-value / *g6n-stream* *r19p-marks* gn-scoped gn-payload)"),
    ("      (if gn-scoped (setq *c3d-rp-pack-cache* (list gn-value gn-payload)))\n",
     "      (if gn-scoped (setq *c3d-rp-pack-cache* (list gn-value gn-payload)))\n"
     "      (if (and gn-scoped (c3d-r19p-publish-p)) (c3d-r19p-own gn-value gn-payload))\n"),
    ("      (setq gb-value (c3d-g6n-unpack (c3d-g6n-payload gb-raw)))\n"
     "      (if (and gb-raw (eq (type gb-doc) 'ENAME))",
     "      (setq gb-value (if (c3d-r19p-own-p gb-raw)\n"
     "        (progn (c3d-bi-time 'DECODE-SAME nil) (cadr *r19e-stored*))\n"
     "        (c3d-g6n-unpack (c3d-g6n-payload gb-raw))))\n"
     "      (if (and gb-raw (eq (type gb-doc) 'ENAME))"),
    ("LEDGER-READ COMPARE DECODE DECODE-EXACT GUARD", "LEDGER-READ COMPARE DECODE DECODE-EXACT DECODE-SAME GUARD"),
    ("    *r19e-still* *r19e-stored* *r19g-proved*\n    rc-all rc-source rc-result)",
     "    *r19e-still* *r19e-stored* *r19g-proved* *r19p-own*\n    rc-all rc-source rc-result)"),
)

# The check after a turn of the view stays. Nothing reads its times, and the click has no check of its own any more.
CLICK = (
    ("added in R19O. After the accepted click, and after every orbit,\n"
     ";;; the complete drawing is read and checked once more. This check still walked\n",
     "added in R19O. After every orbit, and at first after the accepted\n"
     ";;; click, the complete drawing is read and checked once more. This check walked\n"),
    ("(defun c3d-r19i-check (ri-key / *r19b-io* *r19c-io* *r19e-still* *r19e-stored* *r19g-proved*\n"
     "    *c3d-bi-timing* *c3d-bi-profile* ri-ms)\n"
     "  (setq *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T\n"
     "        *c3d-bi-profile* '((TIMING . \"INCLUSIVE\")) ri-ms (getvar \"MILLISECS\"))\n"
     "  (c3d-g6u-verify)\n"
     "  (if (eq ri-key 'CLICK) (setq *r19i-check* (list (c3d-g6af-elapsed ri-ms) *c3d-bi-profile*)))\n  T)",
     "(defun c3d-r19i-check (/ *r19b-io* *r19c-io* *r19e-still* *r19e-stored* *r19g-proved*)\n"
     "  (setq *r19b-io* T *r19c-io* T *r19e-still* 'OFF)\n"
     "  (c3d-g6u-verify)\n  T)"),
    ("  (c3d-r19i-check 'ORBIT)\n", "  (c3d-r19i-check)\n"),
    (";;; CLICK-CHECK-MS is its first part and COMMIT-TOTAL-MS its last. Closing the\n"
     ";;; input and the preview lies between them.\n",
     ";;; COMMIT-TOTAL-MS is its last part. Closing the input and the preview lies\n;;; before that.\n"),
    ("  (if (and (boundp '*r19i-click*) *r19i-click* (boundp '*r19i-check*) *r19i-check*)\n"
     "    (setq *c3d-if-profile* (append *c3d-if-profile* (list\n"
     "      (cons 'CLICK-TOTAL-MS (c3d-g6af-elapsed *r19i-click*))\n"
     "      (cons 'CLICK-CHECK-MS (car *r19i-check*))\n"
     "      (cons 'CLICK-IO (cadr *r19i-check*))))))\n",
     "  (if (and (boundp '*r19i-click*) *r19i-click*)\n"
     "    (setq *c3d-if-profile* (append *c3d-if-profile* (list\n"
     "      (cons 'CLICK-TOTAL-MS (c3d-g6af-elapsed *r19i-click*))))))\n"),
    ("rc-drive-ms *r19i-click* *r19i-check* jm-start", "rc-drive-ms *r19i-click* jm-start"),
    (";;; It now compares as the check after the click does. The ledger and the solids\n",
     ";;; It now compares as the check after an orbit does. The ledger and the solids\n"),
    (";;; so the check after the click finds the types already collected.\n",
     ";;; so the commit finds the types already collected.\n"),
    (";;; row in Lisp. It now compares as the check after the click does. No read and\n",
     ";;; row in Lisp. It now compares as the check after an orbit does. No read and\n"),
)


def wire_lean(text):
    for old, new in AHEAD + GUARD + LEDGER + OWN + CLICK:
        text = replace_one(text, old, new)
    layer = (ROOT / "src/lean_commit.lsp").read_text(encoding="utf-8")
    hook = ";;; Cancel layer added in "
    return replace_one(text, hook, layer + "\n" + hook)
