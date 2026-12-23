;;; Commit layer added in R19G, from times that C3DTIMING took in AutoCAD 2022.
;;; One comparison of the 75,672 ledger rows cost 82 ms: 2 for the values and 68
;;; for the TYPE of every code and value. 97 percent of the 430 ms encoder went
;;; into solid definitions, which a move never changes.

;;; T only when every group code is an integer. BITWISE NOT refuses a real
;;; number, also a whole one, and costs a fifth of TYPE. Should this AutoCAD
;;; accept a real there, nothing is proved and each type is taken as before.
(defun c3d-r19g-ints-p (rg-codes)
  (and rg-codes
       (vl-catch-all-error-p (vl-catch-all-apply '~ (list 90.0)))
       (eq T (vl-catch-all-apply 'vl-every (list '~ rg-codes)))))

(defun c3d-r19c-row-types (rc-rows / rc-codes rc-tails rc-types rc-rest rc-kind)
  (if (and (vl-every 'listp rc-rows)
           (vl-every 'numberp (setq rc-codes (mapcar 'car rc-rows))))
    (progn
      (setq rc-types (mapcar 'type (setq rc-tails (mapcar 'cdr rc-rows))) rc-rest rc-types)
      (foreach rc-kind '(STR INT REAL ENAME LIST) (setq rc-rest (vl-remove rc-kind rc-rest)))
      (if (null rc-rest)
        ;; T stands for integer codes throughout.
        (list (if (c3d-r19g-ints-p rc-codes) T (mapcar 'type rc-codes)) rc-types
          (if (member 'LIST rc-types) (vl-remove-if 'atom rc-tails)))))))

(defun c3d-r19c-row-match (rc-live rc-types / rc-tails rc-nested)
  (and (if (eq (car rc-types) T) (c3d-r19g-ints-p (mapcar 'car rc-live))
         (equal (car rc-types) (mapcar 'type (mapcar 'car rc-live))))
       (equal (cadr rc-types) (mapcar 'type (setq rc-tails (mapcar 'cdr rc-live))))
       (or (not (caddr rc-types))
           (and (= (length (caddr rc-types))
                   (length (setq rc-nested (vl-remove-if 'atom rc-tails))))
                (vl-every 'c3d-au1-same-p rc-nested (caddr rc-types))))))

;;; The one ledger record whose codes, values and types this commit has proved in
;;; full: the first one it read, then the one it stored. AutoCAD fixes the type
;;; of a value by its group code, so later reads of that record must repeat every
;;; code and value but not every type. Solids keep the full comparison. Bound by
;;; c3d-r19c-commit; a rollback or block ends it.
(defun c3d-r19g-proved-p (rg-a rg-b)
  (and (c3d-r19e-commit-p) (boundp '*r19g-proved*) *r19g-proved*
       (or (eq rg-a *r19g-proved*) (eq rg-b *r19g-proved*))))

(defun c3d-r19g-prove (rg-raw)
  (if (and rg-raw (c3d-r19e-commit-p) (not (c3d-r19g-proved-p rg-raw rg-raw)))
    (progn (setq *r19g-proved* rg-raw) (c3d-bi-time 'RECORD-TYPES nil)))
  T)

(defun c3d-r19c-rows-p (rc-a rc-b / rc-cache rc-item rc-types rc-live)
  (if (and (= (length rc-a) (length rc-b)) (equal rc-a rc-b))
    (if (c3d-r19g-proved-p rc-a rc-b) T
      (progn
        (if (boundp '*r19c-io-cache*) (setq rc-cache *r19c-io-cache*))
        (while (and rc-cache (not rc-types))
          (setq rc-item (car rc-cache) rc-cache (cdr rc-cache))
          (cond ((eq rc-b (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-a))
                ((eq rc-a (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-b))))
        (cond
          (rc-types (c3d-r19c-row-match rc-live rc-types))
          ((setq rc-types (c3d-r19c-row-types rc-b))
            ;; Newest first; the oldest of eight references makes room.
            (setq *r19c-io-cache* (cons (list rc-b rc-types)
              (if (< (length *r19c-io-cache*) 8) *r19c-io-cache*
                (reverse (cdr (reverse *r19c-io-cache*))))))
            (c3d-r19c-row-match rc-a rc-types))
          (T (vl-every 'c3d-r19b-io-row-p rc-a rc-b)))))))

;;; Finished work on block definitions, for this session: (definition canonical
;;; stream) with the newest first, one per block name and at most eight. Both
;;; results depend on nothing but the definition, which holds handles and no
;;; entity names. It is read from the drawing as before and must match with
;;; types, or be the same object, to be used again.
(defun c3d-r19g-definition (rg-def / rg-row rg-item rg-rest)
  (if (not (and rg-def (listp rg-def))) (c3d-g6b-canonical rg-def)
    (progn
      (foreach rg-item *r19g-defs*
        (if (equal (caar rg-item) (car rg-def))
          (if (or (eq (car rg-item) rg-def) (c3d-r19c-tree-p (car rg-item) rg-def))
            (setq rg-row (cons rg-def (cdr rg-item))))
          (if (< (length rg-rest) 7) (setq rg-rest (cons rg-item rg-rest)))))
      (if (not rg-row) (setq rg-row (list rg-def (c3d-g6b-canonical rg-def) nil)))
      (setq *r19g-defs* (cons rg-row (reverse rg-rest)))
      (cadr rg-row))))

;;; One definition encoded on an empty stream, as the encoder leaves it: newest
;;; token first.
(defun c3d-r19g-alone (gn-x / *g6n-stream*)
  (c3d-g6n-encode-node gn-x 3)
  *g6n-stream*)

;;; Puts the tokens of a known definition on the stream. Only the identical
;;; canonical object counts, never an equal one. NIL: encode it as usual.
(defun c3d-r19g-splice (gn-x / rg-row rg-item rg-own)
  (foreach rg-item *r19g-defs* (if (eq gn-x (cadr rg-item)) (setq rg-row rg-item)))
  (if rg-row
    (progn
      (if (setq rg-own (caddr rg-row)) (c3d-bi-time 'ENCODE-SAME nil)
        (setq rg-own (c3d-r19g-alone gn-x)
              *r19g-defs* (mapcar '(lambda (rg-item)
                (if (eq rg-item rg-row) (list (car rg-row) gn-x rg-own) rg-item)) *r19g-defs*)))
      (setq *g6n-stream* (append rg-own *g6n-stream*))
      T)))
