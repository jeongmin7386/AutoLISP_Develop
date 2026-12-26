;;; R7. Conservative linear travel in drawing units. Each test encloses
;;; the complete prefix, even when both endpoints lie outside an obstacle.
;;; No CAD reads, modeler, drawing or display operations in the geometry.
(defun c3d-r7-box (rb-body rb-from rb-to / rb-base rb-box rb-p rb-u rb-v rb-size rb-pad)
  (setq rb-base (c3d-ci-geometry-base rb-body) rb-box (c3d-get 'BOX rb-body))
  (if (and rb-base (equal (c3d-get 'ROTATION rb-base) (c3d-get 'ROTATION rb-from)))
    (progn
      ;; c3d-d6-map-box pads by the largest absolute sum of row terms.
      ;; For translation, use its worst case over the entire line. Keeping
      ;; this fixed makes the prefix gap monotone as travel increases.
      (setq rb-p (c3d-get 'POSITION rb-base)
            rb-u (c3d-v- (c3d-get 'POSITION rb-from) rb-p)
            rb-v (c3d-v- (c3d-get 'POSITION rb-to) rb-p)
            rb-size (apply 'max (mapcar
              '(lambda (xa xb xu xv) (+ (max (abs xa) (abs xb)) (max (abs xu) (abs xv))))
              (car rb-box) (cadr rb-box) rb-u rb-v))
            rb-pad (+ 1.0e-9 (* 1.0e-12 rb-size))
            rb-box (c3d-d6-expand (c3d-d6-shift rb-box rb-u) rb-pad))
      (if (c3d-d6-box-p rb-box) rb-box))))

(defun c3d-r7-envelope (rb-box rb-delta / rb-end)
  (setq rb-end (c3d-d6-shift rb-box rb-delta))
  (list (mapcar 'min (car rb-box) (car rb-end))
        (mapcar 'max (cadr rb-box) (cadr rb-end))))

;;; A candidate is (start-box static-box (moving-path static-path)).
(defun c3d-r7-hit (rh-list rh-delta rh-gap / rh-p rh-hit)
  (while (and rh-list (not rh-hit))
    (setq rh-p (car rh-list) rh-list (cdr rh-list))
    (if (<= (c3d-d6-gap (c3d-r7-envelope (car rh-p) rh-delta) (cadr rh-p)) rh-gap)
      (setq rh-hit rh-p)))
  rh-hit)

;;; Region of the failing upper bracket, not the original far endpoint.
(defun c3d-r7-region (rr-hit rr-delta rr-margin / rr-start rr-wall rr-pair rr-sweep rr-end)
  (setq rr-start (car rr-hit) rr-wall (cadr rr-hit) rr-pair (caddr rr-hit)
        rr-sweep (c3d-r7-envelope rr-start rr-delta)
        rr-end (c3d-d6-shift rr-start rr-delta))
  (c3d-alert-region
    (list '(STATUS . "BOUND_HOLD") (cons 'PAIR rr-pair) (cons 'CLEARANCE rr-margin))
    (list
      (list (list (cons 'PATH (car rr-pair)) (cons 'BOX rr-end)) T rr-sweep)
      (list (list (cons 'PATH (cadr rr-pair)) (cons 'BOX rr-wall)) nil rr-wall))))

(defun c3d-r7-bisect (rb-bodies rb-part rb-from rb-to rb-margin rb-live /
    rb-a rb-b rb-step rb-len rb-tol rb-code rb-start rb-movers rb-walls rb-body rb-box rb-m
    rb-w rb-full rb-jobs rb-job rb-pair rb-hi-hit rb-mid-hit rb-count rb-n rb-low rb-high rb-mid)
  (setq rb-tol 0.001 rb-low 0.0 rb-high 1.0 rb-n 0 rb-count 0
        rb-start (if rb-live (getvar "MILLISECS"))
        rb-a (cdr (assoc rb-part rb-from)) rb-b (cdr (assoc rb-part rb-to)))
  (if (not (and rb-part rb-bodies (= (length rb-from) 1) (= (length rb-to) 1)
                (c3d-g6-screw-pose-p rb-a) (c3d-g6-screw-pose-p rb-b)
                (equal (c3d-get 'ROTATION rb-a) (c3d-get 'ROTATION rb-b))
                (c3d-d6-number-p rb-margin) (>= rb-margin 0.0)))
    (setq rb-code "UNSUPPORTED")
    (progn
      (setq rb-step (c3d-v- (c3d-get 'POSITION rb-b) (c3d-get 'POSITION rb-a))
            rb-len (c3d-vlength rb-step))
      (foreach rb-body rb-bodies
        (cond
          ((not (and (c3d-get 'PATH rb-body) (c3d-get 'OWNER rb-body)
                     (c3d-d6-box-p (c3d-get 'BOX rb-body)))) (setq rb-code "UNSUPPORTED"))
          ((and (equal rb-part (c3d-get 'PART rb-body)) (c3d-get 'MOVING rb-body)
                (setq rb-box (c3d-r7-box rb-body rb-a rb-b)))
            (setq rb-movers (cons (cons rb-box rb-body) rb-movers)))
          ((or (c3d-get 'PART rb-body) (c3d-get 'MOVING rb-body))
            (setq rb-code "UNSUPPORTED"))
          (T (setq rb-walls (cons rb-body rb-walls)))))
      (if (not rb-movers) (setq rb-code "UNSUPPORTED"))))
  ;; Zero displacement has no changed rows in the general preview gate.
  ;; Prove the lower endpoint explicitly before admitting any partial step.
  (while (and rb-movers (not rb-code))
    (setq rb-m (car rb-movers) rb-movers (cdr rb-movers)
          rb-full (c3d-r7-envelope (car rb-m) rb-step) rb-jobs rb-walls)
    (while (and rb-jobs (not rb-code))
      (setq rb-w (car rb-jobs) rb-jobs (cdr rb-jobs) rb-box (c3d-get 'BOX rb-w)
            rb-count (1+ rb-count))
      (cond
        ((> rb-count 4096) (setq rb-code "LIMIT"))
        ((equal (c3d-get 'OWNER (cdr rb-m)) (c3d-get 'OWNER rb-w)) (setq rb-code "UNSUPPORTED"))
        ((<= (c3d-d6-gap rb-full rb-box) rb-margin)
          (setq rb-pair (list (c3d-get 'PATH (cdr rb-m)) (c3d-get 'PATH rb-w))
                rb-job (cons (list (car rb-m) rb-box rb-pair) rb-job))
          (if (<= (c3d-d6-gap (car rb-m) rb-box) rb-margin)
            (setq rb-code "START_BLOCKED"))))))
  (if (and (not rb-code) (null rb-job)) (setq rb-code "CLEAR"))
  (setq rb-hi-hit (car rb-job))
  (while (and (not rb-code) (> (* rb-len (- rb-high rb-low)) rb-tol))
    (cond
      ((or (>= rb-n 24) (> (* (1+ rb-n) (length rb-job)) 8192)
           (and rb-live (> (c3d-g6af-elapsed rb-start) 150.0))) (setq rb-code "LIMIT"))
      ((and rb-live (= (rem rb-n 4) 0) (not (c3d-jm-permit))) (setq rb-code "STOP"))
      (T
        (setq rb-mid (* 0.5 (+ rb-low rb-high)) rb-n (1+ rb-n)
              rb-mid-hit (c3d-r7-hit rb-job (c3d-vscale rb-step rb-mid) rb-margin))
        (if rb-mid-hit (setq rb-high rb-mid rb-hi-hit rb-mid-hit) (setq rb-low rb-mid)))))
  (if (and (not rb-code) rb-live (> (c3d-g6af-elapsed rb-start) 150.0))
    (setq rb-code "LIMIT"))
  (if rb-code
    (list (cons 'STATUS rb-code) (cons 'ITERATIONS rb-n) (cons 'TOLERANCE rb-tol)
          (cons 'SAFE (if (equal rb-code "CLEAR") rb-len 0.0))
          (cons 'PAIR (if (equal rb-code "START_BLOCKED") rb-pair)))
    (list (cons 'STATUS (if (> (* rb-low rb-len) 1.0e-7) "CLIPPED" "AT_LIMIT"))
          '(METHOD . "SWEPT_AABB") (cons 'FRACTION rb-low)
          (cons 'SAFE (* rb-len rb-low)) (cons 'BLOCKED (* rb-len rb-high))
          (cons 'WIDTH (* rb-len (- rb-high rb-low))) (cons 'TOLERANCE rb-tol)
          (cons 'ITERATIONS rb-n) (cons 'CANDIDATES (length rb-job))
          (cons 'PAIR (caddr rb-hi-hit))
          (cons 'REGION (c3d-r7-region rb-hi-hit (c3d-vscale rb-step rb-high) rb-margin)))))
