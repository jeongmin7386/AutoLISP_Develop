;;; Cancel layer added in R19J. After Esc, and after a refusal before the first
;;; write, the complete drawing is read once more. Only this read lets a command
;;; say that it changed nothing. It still walked each ledger row and each solid
;;; row in Lisp. It now compares as the check after the click does. No read and
;;; no type is left out.
(defun c3d-r19j-observe (rj-last / *r19b-io* *r19c-io* *r19e-still* *r19e-stored* *r19g-proved*
    *c3d-bi-timing* *c3d-bi-profile* rj-ms rj-result)
  (setq *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T
        *c3d-bi-profile* '((TIMING . "INCLUSIVE")) rj-ms (getvar "MILLISECS")
        rj-result (c3d-g6u-observe-unwritten rj-last))
  (list rj-result (c3d-g6af-elapsed rj-ms) *c3d-bi-profile*))

;;; RJ-CANCEL is NIL after a click that moved nothing. In a commit that click has
;;; the comparison and the counts of the commit already. Commands other than
;;; CMOVE keep the old comparison.
(defun c3d-r19j-unwritten (rj-last rj-cancel / rj-seen)
  (if (or (not (and (boundp '*c3d-ik-request*) *c3d-ik-request*))
          (and (boundp '*r19c-io*) (eq *r19c-io* T)))
    (c3d-g6u-observe-unwritten rj-last)
    (progn
      (setq rj-seen (c3d-r19j-observe rj-last))
      (if rj-cancel (setq *r19j-check* (cdr rj-seen)))
      (car rj-seen))))

;;; Esc, pressed again or held, can also break off this check. The reading caught
;;; that and was repeated once; a break in the comparison of poses and mates that
;;; follows ended the command without its proof. Both now count as an exception,
;;; and C3D-G6U-OBSERVE-UNWRITTEN repeats the check under its old conditions.
(defun c3d-r19j-look (rj-last / rj-seen)
  (setq rj-seen (c3d-g6n-call 'c3d-g6-motion-observe (list 'c3d-g6b-io nil rj-last rj-last)))
  (if (car rj-seen) (cdr rj-seen)
    (progn
      (setq *c3d-g6m-last-read* (list '(KIND . "EXCEPTION") (cons 'REASON (substr (cdr rj-seen) 1 256))
        '(DETAIL . "COMPARISON")))
      rj-seen)))

;;; The quick test of the group codes catches its own error. Esc can break off
;;; that very call, and the break then looks like a code of another type. Before
;;; anything is refused for its codes, TYPE decides.
(defun c3d-r19j-ints-p (rj-codes)
  (or (c3d-r19g-ints-p rj-codes)
      (and rj-codes (null (vl-remove 'INT (mapcar 'type rj-codes))))))

;;; For C3DRESULT: the wait from the end of the drag to the proof that nothing
;;; was written. CANCEL-CHECK-MS is that read; closing the input and the preview
;;; lies before it. The result of the command passes through.
(defun c3d-r19j-report (rj-result)
  (if *r19j-check*
    (setq *c3d-if-profile* (append *c3d-if-profile*
      (if *r19j-stop* (list (cons 'CANCEL-TOTAL-MS (c3d-g6af-elapsed *r19j-stop*))))
      (list (cons 'CANCEL-CHECK-MS (car *r19j-check*)) (cons 'CANCEL-IO (cadr *r19j-check*))))))
  rj-result)
