;;; R17. A round eccentric rotates about +Z. The follower moves on the
;;; pivot's vertical line. Y is the flat underside or the roller centre.
;;; The caller verifies the actual face coverage, Z spans and stop geometry.
(defun c3d-r17g-height (cg-p cg-a / cg-e cg-r cg-x)
  (setq cg-e (cadr cg-p) cg-r (caddr cg-p))
  (if (equal (car cg-p) "ROLLER")
    (setq cg-r (+ (float cg-r) (nth 3 cg-p))
          cg-x (* cg-e (cos cg-a))
          cg-r (sqrt (* (- cg-r cg-x) (+ cg-r cg-x)))))
  (+ (nth 4 cg-p) (* cg-e (sin cg-a)) cg-r))

;;; (kind eccentricity cam-radius roller-radius pivot-y ceiling-y).
;;; A missing binding is the standalone flat example. Never substitute
;;; example geometry for an invalid supplied profile.
(defun c3d-r17g-profile (/ cg-p)
  (setq cg-p (if (and (boundp '*r17-profile*) *r17-profile*)
               *r17-profile* '("FLAT" 4.0 10.0 0.0 0.0 13.0)))
  (if (and (c3d-d6-list-p cg-p) (= 6 (length cg-p))
           (vl-every 'c3d-d6-number-p (cdr cg-p))
           (< 0.0 (cadr cg-p) (caddr cg-p))
           (or (and (equal (car cg-p) "FLAT") (= (nth 3 cg-p) 0.0))
               (and (equal (car cg-p) "ROLLER") (> (nth 3 cg-p) 0.0)))
           (< (c3d-r17g-height cg-p 0.0) (nth 5 cg-p))
           (<= (nth 5 cg-p) (c3d-r17g-height cg-p (/ pi 2.0))))
    cg-p))

(defun c3d-r17-height (cg-a / cg-p)
  (if (and (setq cg-p (c3d-r17g-profile)) (c3d-d6-number-p cg-a))
    (c3d-r17g-height cg-p cg-a)))

;;; For two cylinders the signed surface gap follows the line of centres,
;;; which is generally inclined. Y minus the lift is only a vertical gap.
(defun c3d-r17g-gap (cg-p cg-a cg-y / cg-x cg-dy)
  (if (equal (car cg-p) "FLAT")
    (- cg-y (c3d-r17g-height cg-p cg-a))
    (progn
      (setq cg-x (* (cadr cg-p) (cos cg-a))
            cg-dy (- (float cg-y) (nth 4 cg-p) (* (cadr cg-p) (sin cg-a))))
      (- (sqrt (+ (* cg-x cg-x) (* cg-dy cg-dy))) (caddr cg-p) (nth 3 cg-p)))))

(defun c3d-r17-gap (cg-a cg-y / cg-p)
  (if (and (setq cg-p (c3d-r17g-profile)) (c3d-d6-number-p cg-a) (c3d-d6-number-p cg-y))
    (c3d-r17g-gap cg-p cg-a cg-y)))

(defun c3d-r17g-safe (cg-p cg-a cg-y)
  (and cg-p (c3d-d6-number-p cg-a) (c3d-d6-number-p cg-y)
       (<= 0.0 cg-a (/ pi 2.0)) (<= (c3d-r17g-height cg-p 0.0) cg-y (nth 5 cg-p))
       (<= (c3d-r17g-height cg-p cg-a) (+ cg-y 1.0e-12))
       (>= (c3d-r17g-gap cg-p cg-a cg-y) -1.0e-12)))

(defun c3d-r17-safe (cg-a cg-y)
  (c3d-r17g-safe (c3d-r17g-profile) cg-a cg-y))

;;; Lift increases throughout the quarter-turn: the cam centre rises
;;; while the roller's horizontal offset decreases. At the exact peak
;;; sin(a) rounds to 1 slightly early, so compare angles there directly.
(defun c3d-r17g-root (cg-p cg-lo cg-hi cg-y cg-angular / cg-tol cg-peak cg-i cg-mid)
  (setq cg-tol (if cg-angular 1.0e-15 1.0e-13)
        cg-peak (and cg-angular (= cg-y (c3d-r17g-height cg-p (/ pi 2.0)))) cg-i 0)
  (if (>= (if cg-angular (c3d-r17g-height cg-p cg-lo) cg-lo) cg-y)
    (setq cg-hi cg-lo))
  (while (and (< cg-i 60) (> (- cg-hi cg-lo) cg-tol)
              (< cg-lo (setq cg-mid (* 0.5 (+ cg-lo cg-hi))) cg-hi))
    (setq cg-i (1+ cg-i))
    (if (cond (cg-peak (< cg-mid (/ pi 2.0)))
              (cg-angular (< (c3d-r17g-height cg-p cg-mid) cg-y))
              (T (< cg-mid cg-y)))
      (setq cg-lo cg-mid)
      (setq cg-hi cg-mid)))
  (list cg-lo cg-hi cg-i))

(defun c3d-r17-lower ()
  (c3d-r17-height 0.0))

(defun c3d-r17-upper (/ cg-p)
  (if (setq cg-p (c3d-r17g-profile))
    (cadr (c3d-r17g-root cg-p 0.0 (/ pi 2.0) (nth 5 cg-p) T))))

;;; The angular bracket and the follower's actual WCS bracket are both
;;; retained. Marker construction uses the latter even for cam input.
(defun c3d-r17g-stop (cg-p cg-root cg-a cg-y cg-angular /
    cg-from cg-lo cg-hi cg-low-y cg-high-y)
  (setq cg-from (if cg-angular cg-a cg-y) cg-lo (car cg-root) cg-hi (cadr cg-root)
        cg-low-y (if cg-angular (min (nth 5 cg-p) (max cg-y (c3d-r17g-height cg-p cg-lo))) cg-lo)
        cg-high-y (if cg-angular (max cg-y (c3d-r17g-height cg-p cg-hi)) cg-hi))
  (list (cons 'STATUS (if (> (- cg-lo cg-from) 1.0e-9) "CLIPPED" "AT_LIMIT"))
        '(METHOD . "CAM_SUPPORT") (cons 'UNIT (if cg-angular "RAD" "MM"))
        (cons 'SAFE (- cg-lo cg-from)) (cons 'BLOCKED (- cg-hi cg-from))
        (cons 'WIDTH (- cg-hi cg-lo)) '(TOLERANCE . 1.0e-10)
        (cons 'SAFE-Y cg-low-y) (cons 'BLOCKED-Y cg-high-y)
        (cons 'WIDTH-MM (- cg-high-y cg-low-y)) (cons 'ITERATIONS (caddr cg-root))))

;;; Only closing motion can push. Rising cam motion follows max(y0,h(a)).
;;; Descending follower motion follows min(a0,inverse-h(y)); retain the
;;; lower angle of the inverse bracket to avoid penetration.
(defun c3d-r17-solve (cg-a cg-y cg-driver cg-delta /
    cg-p cg-low cg-high cg-cam cg-end cg-pos cg-h cg-code cg-stop cg-root
    cg-reason cg-da cg-dy)
  (setq cg-p (c3d-r17g-profile) cg-cam (equal cg-driver "CAM")
        cg-end cg-a cg-pos cg-y cg-code "FREE")
  (if cg-p (setq cg-low (c3d-r17g-height cg-p 0.0) cg-high (nth 5 cg-p)))
  (cond
    ((not cg-p) (setq cg-reason "INVALID_PROFILE"))
    ((not (and (or cg-cam (equal cg-driver "FOLLOWER"))
               (c3d-d6-number-p cg-delta) (c3d-d6-number-p cg-a) (c3d-d6-number-p cg-y)))
      (setq cg-reason "INVALID_INPUT"))
    ((not (c3d-r17g-safe cg-p cg-a cg-y)) (setq cg-reason "UNSAFE_START"))
    ((= cg-delta 0.0) nil)
    ((and cg-cam (< cg-delta 0.0))
      (setq cg-end (max 0.0 (+ (float cg-a) cg-delta)))
      (if (= cg-end 0.0) (setq cg-code "LIMIT")))
    (cg-cam
      (setq cg-end (min (/ pi 2.0) (+ (float cg-a) cg-delta))
            cg-h (c3d-r17g-height cg-p cg-end))
      (cond
        ((>= cg-h cg-high)
          (setq cg-code "STOP" cg-root (c3d-r17g-root cg-p cg-a cg-end cg-high T)
                cg-stop (c3d-r17g-stop cg-p cg-root cg-a cg-y T)
                cg-end (car cg-root) cg-pos (c3d-get 'SAFE-Y cg-stop)))
        ((> cg-h (+ cg-y 1.0e-12)) (setq cg-code "PUSH" cg-pos cg-h))))
    ((> cg-delta 0.0)
      (setq cg-pos (min (+ cg-high 1.0) (+ (float cg-y) cg-delta)))
      (if (>= cg-pos cg-high)
        (setq cg-code "STOP" cg-root (c3d-r17g-root cg-p cg-y cg-pos cg-high nil)
              cg-stop (c3d-r17g-stop cg-p cg-root cg-a cg-y nil) cg-pos (car cg-root))))
    (T
      (setq cg-pos (max cg-low (+ (float cg-y) cg-delta)))
      (cond
        ((= cg-pos cg-low) (setq cg-end 0.0 cg-code "LIMIT"))
        ((> (c3d-r17g-height cg-p cg-a) (+ cg-pos 1.0e-12))
          (setq cg-code "PUSH" cg-end (car (c3d-r17g-root cg-p 0.0 cg-a cg-pos T)))))))
  (if (and cg-stop (or (> (c3d-get 'WIDTH cg-stop) (c3d-get 'TOLERANCE cg-stop))
                       (> (c3d-get 'WIDTH-MM cg-stop) 1.0e-8)))
    (setq cg-reason "UNPROVEN_BRACKET"))
  (if (and (not cg-reason) (not (c3d-r17g-safe cg-p cg-end cg-pos)))
    (setq cg-reason "UNSAFE_ENDPOINT"))
  (if cg-reason
    (setq cg-code "BLOCKED" cg-end cg-a cg-pos cg-y cg-da 0.0 cg-dy 0.0 cg-stop nil)
    (setq cg-da (abs (- cg-end cg-a)) cg-dy (abs (- cg-pos cg-y))))
  (list (cons 'STATUS cg-code) (cons 'ANGLE cg-end) (cons 'Y cg-pos)
        (cons 'DRIVE (if cg-cam cg-da cg-dy)) (cons 'FOLLOW (if cg-cam cg-dy cg-da))
        (cons 'BISECTION cg-stop) (cons 'BLOCK-REASON cg-reason)))
