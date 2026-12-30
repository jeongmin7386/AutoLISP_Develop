;;; Click layer added in R19I. After the accepted click, and after every orbit,
;;; the complete drawing is read and checked once more. This check still walked
;;; each ledger row and each solid row in Lisp. It now compares as a commit does.
;;; No read is left out. OFF is the state of a commit that rolls back: nothing
;;; proved earlier is relied on, so the ledger that is read takes all its types.
(defun c3d-r19i-check (ri-key / *r19b-io* *r19c-io* *r19e-still* *r19e-stored* *r19g-proved*
    *c3d-bi-timing* *c3d-bi-profile* ri-ms)
  (setq *r19b-io* T *r19c-io* T *r19e-still* 'OFF *c3d-bi-timing* T
        *c3d-bi-profile* '((TIMING . "INCLUSIVE")) ri-ms (getvar "MILLISECS"))
  (c3d-g6u-verify)
  (if (eq ri-key 'CLICK) (setq *r19i-check* (list (c3d-g6af-elapsed ri-ms) *c3d-bi-profile*)))
  T)

;;; The first read of a CMOVE is compared with the last record this session
;;; proved. The comparison keeps the type table of its second argument. That is
;;; the new record here, the one this CMOVE then holds on to until its commit.
(defun c3d-r19i-first (ri-raw / ri-old)
  (if (and (c3d-r19h-fast-p) (setq ri-old *c3d-g6b-record-cache*)
           (c3d-g6n-flat-equal-p (car ri-old) ri-raw))
    (setq *c3d-g6b-record-cache* (list ri-raw (cadr ri-old))))
  (c3d-g6b-record ri-raw))

;;; For C3DRESULT: the wait from the accepted click to the finished commit.
;;; CLICK-CHECK-MS is its first part and COMMIT-TOTAL-MS its last. Closing the
;;; input and the preview lies between them.
(defun c3d-r19i-report ()
  (if (and (boundp '*r19i-click*) *r19i-click* (boundp '*r19i-check*) *r19i-check*)
    (setq *c3d-if-profile* (append *c3d-if-profile* (list
      (cons 'CLICK-TOTAL-MS (c3d-g6af-elapsed *r19i-click*))
      (cons 'CLICK-CHECK-MS (car *r19i-check*))
      (cons 'CLICK-IO (cadr *r19i-check*))))))
  T)
