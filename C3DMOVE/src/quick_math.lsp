;;; R19D numeric layer. Every function returns the same value as the definition
;;; it replaces, including NIL for malformed vectors. Operands are checked once
;;; and the arithmetic runs in built-in functions, in the same order.

(defun c3d-vector-p (value)
  (and (listp value) (equal (vl-list-length value) 3) (vl-every 'numberp value)))

(defun c3d-v+ (left right)
  (if (and (c3d-vector-p left) (c3d-vector-p right))
    (mapcar '+ (mapcar 'float left) right)))

(defun c3d-v- (left right)
  (if (and (c3d-vector-p left) (c3d-vector-p right))
    (mapcar '- (mapcar 'float left) right)))

(defun c3d-vscale (vector scalar)
  (if (and (c3d-vector-p vector) (numberp scalar))
    (progn
      (setq scalar (float scalar))
      (mapcar '* (list scalar scalar scalar) vector))))

(defun c3d-vdot (left right)
  (if (and (c3d-vector-p left) (c3d-vector-p right))
    (apply '+ (mapcar '* (mapcar 'float left) right))))

(defun c3d-vlength (vector / largest scaled)
  (if (c3d-vector-p vector)
    (progn
      (setq largest (apply 'max (mapcar 'abs (mapcar 'float vector))))
      (if (= largest 0.0) 0.0
        (progn
          ;; Divide each component directly; 1/largest can itself overflow.
          (setq scaled (mapcar '/ vector (list largest largest largest)))
          (* largest (sqrt (apply '+ (mapcar '* scaled scaled)))))))))

(defun c3d-vnormalize (vector / largest scaled size)
  (if (c3d-vector-p vector)
    (progn
      (setq largest (apply 'max (mapcar 'abs (mapcar 'float vector))))
      (if (> largest 0.0)
        (progn
          (setq scaled (mapcar '/ vector (list largest largest largest))
                size (sqrt (apply '+ (mapcar '* scaled scaled))))
          (if (> largest (/ *c3d-vector-tol* size))
            (mapcar '/ scaled (list size size size))))))))

(defun c3d-m6f2-finite-vector-p (value)
  ;; x-x is 0.0 only for a finite x, the rule of c3d-m6f2-finite-number-p.
  (and (c3d-vector-p value)
       (apply '= (cons 0.0 (mapcar '- value value)))))

(defun c3d-g6-mat3-p (m)
  (and (listp m) (= (length m) 3) (vl-every 'c3d-vector-p m)))

(defun c3d-g6-mat3-apply (m v)
  (if (and (c3d-vector-p v) (vl-every 'c3d-vector-p m))
    (mapcar '(lambda (row) (apply '+ (mapcar '* (mapcar 'float row) v))) m)
    (mapcar '(lambda (row) (c3d-vdot row v)) m)))

(defun c3d-g6-mat3-multiply (a b / bt)
  (setq bt (c3d-g6-mat3-transpose b))
  (if (and (vl-every 'c3d-vector-p a) (vl-every 'c3d-vector-p bt))
    (mapcar '(lambda (arow)
        (setq arow (mapcar 'float arow))
        (mapcar '(lambda (bcol) (apply '+ (mapcar '* arow bcol))) bt)) a)
    (mapcar '(lambda (arow) (mapcar '(lambda (bcol) (c3d-vdot arow bcol)) bt)) a)))

(defun c3d-g6-rotation-valid-p (m / r0 r1 r2 s1 s2 t1 t2)
  ;; Both checks required per spec 4: orthogonality alone admits
  ;; reflections (det=-1); det check alone admits shears.
  (if (c3d-g6-mat3-p m)
    (progn
      (setq r0 (mapcar 'float (car m)) r1 (mapcar 'float (cadr m)) r2 (mapcar 'float (caddr m))
            s1 (list (cadr r1) (caddr r1) (car r1)) s2 (list (cadr r2) (caddr r2) (car r2))
            t1 (list (caddr r1) (car r1) (cadr r1)) t2 (list (caddr r2) (car r2) (cadr r2)))
      ;; Column lengths, then the three column products, as in transpose(m)*m.
      ;; The original rule still decides whatever is not clearly inside it.
      (and (or (<= (apply 'max (mapcar 'abs (append
                 (mapcar '- (mapcar '+ (mapcar '* r0 r0) (mapcar '* r1 r1) (mapcar '* r2 r2)) '(1.0 1.0 1.0))
                 (mapcar '+ (mapcar '* r0 (list (cadr r0) (caddr r0) (car r0)))
                            (mapcar '* r1 s1) (mapcar '* r2 s2))))) *c3d-linear-tol*)
               (c3d-g6-mat3-orthogonal-p m))
           (< (abs (- (apply '+ (mapcar '* r0 (mapcar '- (mapcar '* s1 t2) (mapcar '* t1 s2)))) 1.0))
              *c3d-linear-tol*)))))

(defun c3d-d6-dot (d6-a d6-b)
  ;; Coerce before multiplication, including synthetic integer coordinates.
  (apply '+ (mapcar '* (mapcar 'float d6-a) d6-b)))

(defun c3d-d6-map-point (d6-matrix d6-point / d6-input)
  (setq d6-input (append d6-point '(1.0)))
  (mapcar '(lambda (d6-row) (apply '+ (mapcar '* (mapcar 'float d6-row) d6-input)))
    (list (car d6-matrix) (cadr d6-matrix) (caddr d6-matrix))))

(defun c3d-d6-map-box (d6-matrix d6-box / d6-rows d6-points d6-result d6-size d6-point d6-row d6-terms d6-pad)
  (setq d6-rows (mapcar '(lambda (d6-row) (mapcar 'float d6-row))
          (list (car d6-matrix) (cadr d6-matrix) (caddr d6-matrix)))
        d6-size 0.0)
  ;; Bound roundoff by intermediate terms, not just a cancellation-small result.
  (foreach d6-point (c3d-d6-corners d6-box)
    (setq d6-point (append d6-point '(1.0))
          d6-terms (mapcar '(lambda (d6-row) (mapcar '* d6-row d6-point)) d6-rows)
          d6-points (cons (mapcar '(lambda (d6-row) (apply '+ d6-row)) d6-terms) d6-points)
          d6-size (apply 'max (cons d6-size
            (mapcar '(lambda (d6-row) (apply '+ (mapcar 'abs d6-row))) d6-terms)))))
  (setq d6-result (c3d-d6-enclose (reverse d6-points))
        d6-pad (+ 1.0e-9 (* 1.0e-12 d6-size)))
  (if (c3d-d6-box-p d6-result) (c3d-d6-expand d6-result d6-pad)))

(defun c3d-d6-record-p (d6-data d6-keys)
  ;; The key lists are constants without repeats, so finding every key in a
  ;; list of the same length also excludes unknown and repeated keys.
  (and (c3d-d6-list-p d6-data) (= (length d6-data) (length d6-keys))
       (vl-every 'listp d6-data)
       (vl-every '(lambda (d6-key) (assoc d6-key d6-data)) d6-keys)))

;;; Same rows as before. The base pose, target displacement and target box of
;;; one body are computed once and shared by its placement and its sweep.
(defun c3d-ci-rows (ci-bodies ci-from ci-to ci-sweep-p /
    ci-body ci-part ci-a ci-b ci-base ci-map ci-placed ci-changed ci-row ci-moving ci-static)
  (foreach ci-body ci-bodies
    (setq ci-part (c3d-get 'PART ci-body)
          ci-a (if ci-part (cdr (assoc ci-part ci-from)))
          ci-b (if ci-part (cdr (assoc ci-part ci-to))))
    (if (and ci-part (not (and ci-a ci-b))) (c3d-d6c-fail "COLLISION_MISSING_POSE"))
    (setq ci-changed (not (equal ci-a ci-b)) ci-placed ci-body ci-map nil)
    (if ci-part
      (progn
        (setq ci-base (c3d-ci-geometry-base ci-body)
              ci-map (c3d-ci-displacement ci-base ci-b))
        (if ci-map
          (setq ci-placed (c3d-put 'BOX (c3d-ci-map-bounds (c3d-get 'BOX ci-body) ci-map)
            (c3d-put 'CHAIN (append (c3d-get 'CHAIN ci-body) (list ci-map)) ci-body))))))
    (setq ci-row (list ci-placed ci-changed
            (if (and ci-sweep-p ci-changed)
              (c3d-r19d-sweep ci-body ci-base ci-a ci-b ci-map (c3d-get 'BOX ci-placed))
              (c3d-get 'BOX ci-placed))))
    (if ci-changed (setq ci-moving (cons ci-row ci-moving))
      (setq ci-static (cons ci-row ci-static))))
  ;; Stop the outer pair scan at the first stationary row.
  (append (reverse ci-moving) (reverse ci-static)))

(defun c3d-r19d-sweep (ci-body ci-base ci-from ci-to ci-right ci-target / ci-left ci-box ci-out ci-r0 ci-r1)
  (setq ci-left (c3d-ci-displacement ci-base ci-from)
        ci-box (c3d-get 'BOX ci-body)
        ci-out (c3d-d6-enclose (append (c3d-ci-map-bounds ci-box ci-left) ci-target))
        ci-r0 (c3d-get 'ROTATION ci-from) ci-r1 (c3d-get 'ROTATION ci-to))
  (if (not (equal ci-r0 ci-r1))
    (setq ci-out (c3d-d6-expand ci-out (c3d-ci-arc-pad ci-box ci-left ci-right ci-r0 ci-r1))))
  (if (not (c3d-d6-box-p ci-out)) (c3d-d6c-fail "COLLISION_SWEEP_BOUNDS"))
  ci-out)
