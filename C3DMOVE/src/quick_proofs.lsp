;;; One immutable list keeps the part of its proof that reads nothing but that
;;; list and the tolerances. EQ identifies the list; an equal-looking copy is
;;; proved again. A failure is never stored, and nothing is stored outside the
;;; CMOVE scope that binds *r19d-proofs*. Poses, coordinates, CAD data,
;;; ownership, input and recovery decisions never enter this table.
(defun c3d-r19d-proved-p (rd-data rd-mark / rd-rows)
  (if (and (boundp '*r19d-active*) *r19d-active*)
    (progn
      (setq rd-rows *r19d-proofs*)
      (while (and rd-rows (not (eq rd-data (caar rd-rows)))) (setq rd-rows (cdr rd-rows)))
      (and rd-rows (member rd-mark (cddar rd-rows))
           (equal (cadar rd-rows) (c3d-m6f4-tolerances)) T))))

(defun c3d-r19d-prove (rd-data rd-mark / rd-tolerances rd-row rd-old rd-out)
  (if (and (boundp '*r19d-active*) *r19d-active*)
    (progn
      (setq rd-tolerances (c3d-m6f4-tolerances))
      (foreach rd-row *r19d-proofs*
        (if (eq rd-data (car rd-row)) (setq rd-old rd-row)
          (if (< (length rd-out) 7) (setq rd-out (cons rd-row rd-out)))))
      (setq rd-old (if (and rd-old (equal (cadr rd-old) rd-tolerances)) (cddr rd-old))
            *r19d-proofs* (cons (cons rd-data (cons rd-tolerances (cons rd-mark rd-old)))
                                (reverse rd-out))))))

(defun c3d-g6-assembly-schema-reason (ge-model / ge-reason)
  (if (not (c3d-r19d-proved-p ge-model 'SCHEMA))
    (if (null (setq ge-reason (c3d-r19d-schema-reason ge-model)))
      (c3d-r19d-prove ge-model 'SCHEMA)))
  ge-reason)

(defun c3d-mate-data-reason (database / reason)
  (if (not (c3d-r19d-proved-p database 'DATA))
    (if (null (setq reason (c3d-r19d-data-reason database)))
      (c3d-r19d-prove database 'DATA)))
  reason)
