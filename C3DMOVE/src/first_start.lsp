;;; First layer added in R19L. Two kinds of CMOVE find a record that this
;;; session has not decoded yet: the first one after a preparation command and
;;; the first one after U, UNDO, REDO or MREDO. Both encoded the decoded value
;;; again, only to compare the result with the record itself.
;;;
;;; What that comparison can refuse is little. The decoder takes each row in
;;; one form only, and the encoder writes the same form, with two exceptions: a
;;; pair that is a list in fact, which the encoder writes as a list, and a
;;; heading with another type of code. The decoder now notes that it met neither.
;;; Without that note the value is encoded and compared as before, so the same
;;; records are refused, at the same place and with the same reason.

;;; T when every row has a type the decoder may rely on. In the start and in
;;; the match below this also opens the note. C3D-G6B-UNPACK binds
;;; *r19l-strict* for one decoding.
(defun c3d-r19l-typed-p (rl-payload)
  (if (c3d-r19d-typed-p (cdr rl-payload))
    (progn
      (if (and (c3d-r19h-fast-p) (eq (type (caar rl-payload)) 'INT)) (setq *r19l-strict* T))
      T)))

;;; The encoder asks the same question before it writes a pair.
(defun c3d-r19l-pair (rl-pair)
  (if (numberp (vl-list-length rl-pair)) (setq *r19l-strict* nil))
  rl-pair)

;;; The value is what the encoder makes this record from. DECODE-EXACT counts it.
(defun c3d-r19l-exact (rl-value)
  (if (and (boundp '*r19l-strict*) *r19l-strict*)
    (progn (c3d-bi-time 'DECODE-EXACT nil) (c3d-r19h-exact rl-value)))
  rl-value)

;;; After U, UNDO, REDO or MREDO the first CMOVE matches the memory of this
;;; session with the drawing before the part is picked. That still walked each
;;; ledger row and each solid row in Lisp, and no value of C3DRESULT showed it.
;;; It now compares as the check after the click does. The ledger and the solids
;;; are checked as often as before. Each solid is read once per check, as in the
;;; commit, and no longer twice. OFF, and no proved record, make every ledger
;;; read take all of its types: the user approved one type check for the reads
;;; that follow, not for this match.
(defun c3d-r19l-reconcile ()
  (if (c3d-r19h-scope-p) (c3d-r19l-match) (c3d-g6b-reconcile)))

(defun c3d-r19l-match (/ *r19h-fast* *r19h-record* *r19b-io* *r19c-io* *r19e-still* *r19e-stored* *r19g-proved*
    *c3d-bi-timing* *c3d-bi-profile* rl-ms rl-result)
  (setq *r19h-fast* T *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T
        *c3d-bi-profile* '((TIMING . "INCLUSIVE")) rl-ms (getvar "MILLISECS")
        rl-result (c3d-g6b-reconcile)
        *r19l-reconcile* (list (c3d-g6af-elapsed rl-ms) *c3d-bi-profile*))
  rl-result)

;;; For C3DRESULT. Only a CMOVE that had to match the drawing shows the two rows.
(defun c3d-r19l-ms ()
  (if (and (boundp '*r19l-reconcile*) *r19l-reconcile*) (car *r19l-reconcile*) 0.0))

(defun c3d-r19l-report ()
  (if (and (boundp '*r19l-reconcile*) *r19l-reconcile*)
    (list (cons 'START-RECONCILE-MS (car *r19l-reconcile*)) (cons 'RECONCILE-IO (cadr *r19l-reconcile*)))))
