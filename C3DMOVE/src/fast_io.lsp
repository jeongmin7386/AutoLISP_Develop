;;; Retain only the types and nested values of an immutable reference list.
;;; Each invocation still compares the complete fresh data, including the
;;; Xrecord header. EQUAL by itself would accept INT/REAL substitutions.
(defun c3d-r19c-row-types (rc-rows / rc-codes rc-tails rc-types)
  (if (and (vl-every 'listp rc-rows)
           (vl-every 'numberp (setq rc-codes (mapcar 'car rc-rows)))
           (vl-every '(lambda (rc-kind) (member rc-kind '(INT REAL STR ENAME LIST)))
             (setq rc-types (mapcar 'type (setq rc-tails (mapcar 'cdr rc-rows))))))
    (list (mapcar 'type rc-codes) rc-types
      (if (member 'LIST rc-types) (vl-remove-if 'atom rc-tails)))))

(defun c3d-r19c-row-match (rc-live rc-types / rc-tails rc-nested)
  (and (equal (car rc-types) (mapcar 'type (mapcar 'car rc-live)))
       (equal (cadr rc-types) (mapcar 'type (setq rc-tails (mapcar 'cdr rc-live))))
       (or (not (caddr rc-types))
           (and (= (length (caddr rc-types))
                   (length (setq rc-nested (vl-remove-if 'atom rc-tails))))
                (vl-every 'c3d-au1-same-p rc-nested (caddr rc-types))))))

;;; A cache hit requires object identity, never just equal-looking values.
;;; The reference can be on either side in the two CAS comparisons. No
;;; success, failure, ownership or CAD query is retained between guards.
(defun c3d-r19c-rows-p (rc-a rc-b / rc-cache rc-item rc-types rc-live)
  (if (and (= (length rc-a) (length rc-b)) (equal rc-a rc-b))
    (progn
      (if (boundp '*r19c-io-cache*) (setq rc-cache *r19c-io-cache*))
      (while (and rc-cache (not rc-types))
        (setq rc-item (car rc-cache) rc-cache (cdr rc-cache))
        (cond ((eq rc-b (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-a))
              ((eq rc-a (car rc-item)) (setq rc-types (cadr rc-item) rc-live rc-b))))
      (cond
        (rc-types (c3d-r19c-row-match rc-live rc-types))
        ((setq rc-types (c3d-r19c-row-types rc-b))
          (if (< (length *r19c-io-cache*) 8)
            (setq *r19c-io-cache* (cons (list rc-b rc-types) *r19c-io-cache*)))
          (c3d-r19c-row-match rc-a rc-types))
        (T (vl-every 'c3d-r19b-io-row-p rc-a rc-b))))))

;;; Compare the complete portable block tree. A child consists of its DXF
;;; rows and, for an INSERT, its recursively captured block definition.
(defun c3d-r19c-child-p (rc-a rc-b)
  (and (c3d-d6-list-p rc-a) (c3d-d6-list-p rc-b)
       (= 2 (length rc-a) (length rc-b))
       (c3d-g6n-flat-equal-p (car rc-a) (car rc-b))
       (or (and (not (cadr rc-a)) (not (cadr rc-b)))
           (c3d-r19c-tree-p (cadr rc-a) (cadr rc-b)))))

(defun c3d-r19c-tree-p (rc-a rc-b)
  (and (c3d-d6-list-p rc-a) (c3d-d6-list-p rc-b)
       (= 3 (length rc-a) (length rc-b))
       (c3d-au1-same-p (car rc-a) (car rc-b))
       (c3d-au1-same-p (cadr rc-a) (cadr rc-b))
       (c3d-d6-list-p (caddr rc-a)) (c3d-d6-list-p (caddr rc-b))
       (= (length (caddr rc-a)) (length (caddr rc-b)))
       (vl-every 'c3d-r19c-child-p (caddr rc-a) (caddr rc-b))))

;;; The caller has already read the entire live tree and resolved its ENAME
;;; pointers. Reuse only the existing definition value, never the insert,
;;; its pose, the source record or a previous authorization.
(defun c3d-r19c-definition (rc-id rc-handle rc-entity rc-live / rc-old rc-ref)
  (setq rc-old (c3d-g6-data-find rc-id (c3d-get 'BODIES *c3d-g6b-context*)))
  (if (not rc-old)
    (setq rc-old (c3d-g6-data-find rc-id (c3d-get 'OUTSIDE *c3d-g6b-context*))))
  (if (and rc-old (eq rc-entity (c3d-get 'ENTITY rc-old))
           (equal rc-handle (c3d-get 'HANDLE rc-old))
           (setq rc-ref (c3d-get 'DEFINITION rc-old))
           (c3d-r19c-tree-p rc-live rc-ref))
    rc-ref rc-live))
