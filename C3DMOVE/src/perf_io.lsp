;;; One child read (including XDATA) supplies both its kind and its portable
;;; record. Each guard still traverses every live definition from the root.
(defun c3d-r19b-io-raw (ri-data / ri-row ri-rows)
  (foreach ri-row ri-data
    (if (/= (car ri-row) -1)
      (setq ri-rows (cons (c3d-pd-portable ri-row) ri-rows))))
  (reverse ri-rows))

;;; The block table's -2 points to the first entity. Use its already-read
;;; handle only on exact ENAME identity. Other pointers are resolved normally.
(defun c3d-r19b-io-first (ri-def ri-id ri-data / ri-link ri-handle)
  (if (and (eq (type ri-id) 'ENAME) (eq ri-id (cdr (assoc -1 ri-data)))
           (eq ri-id (cdr (setq ri-link (assoc -2 ri-def))))
           (c3d-pd-handle-p (setq ri-handle (cdr (assoc 5 ri-data)))))
    (subst (cons -2 (list 'HANDLE ri-handle)) ri-link ri-def)
    ri-def))

;;; VL-EVERY walks both proper lists in lockstep after an explicit size check.
;;; EQUAL alone would equate integer and real values. Preserve typed DXF codes
;;; and values and retain the original deep test for nested or unusual rows.
(defun c3d-r19b-io-row-p (ri-a ri-b / ri-type)
  (if (and (listp ri-a) ri-a (eq (type (car ri-a)) 'INT)
           (member (setq ri-type (type (cdr ri-a))) '(INT REAL STR ENAME)))
    (and (listp ri-b) ri-b (eq (type (car ri-b)) 'INT)
         (eq ri-type (type (cdr ri-b))) (equal ri-a ri-b))
    (c3d-au1-same-p ri-a ri-b)))

;;; Only the immediately preceding publication guard supplies the bodies.
;;; Rebuild the proof, canonical session and all applicable typed extensions.
;;; Read the old envelope once for the three extension decisions. The store
;;; still performs both raw compare-and-swaps and independent write readback.
(defun c3d-r19b-io-pack (gb-record ri-capture / gb-bodies ri-env ri-before ri-old ri-ms ri-payload)
  (setq ri-ms (c3d-bi-clock) gb-bodies (c3d-get 'ALL-BODIES ri-capture))
  (if (not gb-bodies) (c3d-g6n-fail "BIND_REGISTRY"))
  (setq ri-env
    ;; @BASE_FIELDS@
    ri-before (c3d-g6b-raw))
  (if (not (and ri-before (c3d-g6n-flat-equal-p ri-before (c3d-get 'RAW *c3d-g6b-context*))))
    (c3d-g6n-fail "BIND_LEDGER_CHANGED"))
  (setq ri-old (c3d-g6b-unpack ri-before))
  (if (>= (length ri-old) 8)
    (setq ri-env (append ri-env (list (c3d-g6x-typed *c3d-session*)))))
  (if (>= (length ri-old) 9)
    (setq ri-env (append ri-env (list (list "C3D_G6_DETACH_STACK_V1" (c3d-g6z-stack ri-old))))))
  (if (= (length ri-old) 10)
    (setq ri-env (append ri-env (list (list "C3D_G6_SESSION_V1" (c3d-g6q-session *c3d-session* nil))))))
  (setq ri-payload (c3d-g6n-pack ri-env))
  (c3d-bi-time 'PACK ri-ms)
  ri-payload)
