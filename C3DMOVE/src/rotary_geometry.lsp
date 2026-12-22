;;; The caller verifies the upper vertex stays inside the slider footprint
;;; throughout the arc. Its horizontal offset from the pivot is h'(a).
;;; This derivative decreases on [0,pi/3] and must remain strictly positive.
(defun c3d-r14g-height (rt-p rt-a)
  (+ (caddr rt-p) (* (car rt-p) (sin rt-a)) (* (cadr rt-p) (cos rt-a))))

;;; CMOVE locally binds (length top pivot-y ceiling-y) from certified
;;; geometry. An absent binding selects the standalone example 13.
(defun c3d-r14g-profile (/ rt-p rt-end)
  (setq rt-p (if (and (boundp '*r14-profile*) *r14-profile*)
               *r14-profile* '(20.0 2.0 0.0 16.0))
        rt-end (/ pi 3.0))
  (if (and (c3d-d6-list-p rt-p) (= (length rt-p) 4)
           (vl-every 'c3d-d6-number-p rt-p)
           (<= (car rt-p) 10000.0) (> (car rt-p) 0.0) (> (cadr rt-p) 0.0)
           (> (- (* (car rt-p) (cos rt-end)) (* (cadr rt-p) (sin rt-end))) 1.0e-5)
           (< (c3d-r14g-height rt-p 0.0) (nth 3 rt-p))
           (<= (nth 3 rt-p) (c3d-r14g-height rt-p rt-end)))
    rt-p))

(defun c3d-r14-height (rt-a / rt-p)
  (if (and (setq rt-p (c3d-r14g-profile)) (c3d-d6-number-p rt-a))
    (c3d-r14g-height rt-p rt-a)))

(defun c3d-r14-safe (rt-a rt-y / rt-p)
  (and (setq rt-p (c3d-r14g-profile)) (c3d-d6-number-p rt-a) (c3d-d6-number-p rt-y)
       (<= 0.0 rt-a (/ pi 3.0)) (<= (c3d-r14g-height rt-p 0.0) rt-y (nth 3 rt-p))
       (<= (c3d-r14g-height rt-p rt-a) (+ rt-y 1.0e-12))))

;;; Absolute-coordinate bracket for h(a)=target or y=target.
;;; Keep the lower endpoint even for reverse transmission: the lever
;;; must never rise above the newly requested slider underside.
(defun c3d-r14g-root (rt-lo rt-hi rt-target rt-angular / rt-p rt-n rt-mid rt-tol)
  (setq rt-p (if rt-angular (c3d-r14g-profile)) rt-n 0
        rt-tol (if rt-angular 1.0e-15 1.0e-13))
  (if (>= (if rt-angular (c3d-r14g-height rt-p rt-lo) rt-lo) rt-target)
    (setq rt-hi rt-lo))
  ;; Adjacent representable WCS coordinates may have no midpoint.
  (while (and (> (- rt-hi rt-lo) rt-tol) (< rt-n 60)
              (< rt-lo (setq rt-mid (* 0.5 (+ rt-lo rt-hi))) rt-hi))
    (setq rt-n (1+ rt-n))
    (if (< (if rt-angular (c3d-r14g-height rt-p rt-mid) rt-mid) rt-target)
      (setq rt-lo rt-mid)
      (setq rt-hi rt-mid)))
  (list rt-lo rt-hi rt-n))

;;; SAFE and BLOCKED are driver increments. The Y bracket also reports
;;; the physical distance to the wall independently of the driver's units.
(defun c3d-r14g-stop (rt-root rt-a rt-y rt-angular /
    rt-p rt-from rt-lo rt-hi rt-low-y rt-high-y)
  (setq rt-from (if rt-angular rt-a rt-y) rt-lo (car rt-root) rt-hi (cadr rt-root)
        rt-p (c3d-r14g-profile)
        rt-low-y (if rt-angular (min (nth 3 rt-p) (max rt-y (c3d-r14g-height rt-p rt-lo))) rt-lo)
        rt-high-y (if rt-angular (max rt-y (c3d-r14g-height rt-p rt-hi)) rt-hi))
  (list (cons 'STATUS (if (> (- rt-lo rt-from) 1.0e-9) "CLIPPED" "AT_LIMIT"))
        '(METHOD . "ROTARY_SUPPORT") (cons 'UNIT (if rt-angular "RAD" "MM"))
        (cons 'SAFE (- rt-lo rt-from)) (cons 'BLOCKED (- rt-hi rt-from))
        (cons 'WIDTH (- rt-hi rt-lo)) (cons 'TOLERANCE (if rt-angular 1.0e-15 0.001))
        (cons 'SAFE-Y rt-low-y) (cons 'BLOCKED-Y rt-high-y)
        (cons 'WIDTH-MM (- rt-high-y rt-low-y)) (cons 'ITERATIONS (caddr rt-root))))

;;; A step follows the contact law throughout the stroke. For increasing
;;; angle y=max(y0,h(a)). For descending y use a=min(a0,h^-1(y)).
;;; Interpolating both coordinates independently could penetrate the face.
(defun c3d-r14-solve (rt-a rt-y rt-driver rt-delta /
    rt-p rt-low rt-high rt-lever rt-angle rt-pos rt-height rt-code rt-bisect rt-root
    rt-reason rt-da rt-dy)
  (setq rt-p (c3d-r14g-profile)
        rt-lever (equal rt-driver "LEVER") rt-angle rt-a rt-pos rt-y rt-code "FREE")
  (if rt-p (setq rt-low (c3d-r14g-height rt-p 0.0) rt-high (nth 3 rt-p)))
  (cond
    ((not rt-p) (setq rt-reason "INVALID_PROFILE"))
    ((not (and (or rt-lever (equal rt-driver "SLIDER"))
               (c3d-d6-number-p rt-delta) (c3d-d6-number-p rt-a) (c3d-d6-number-p rt-y)))
      (setq rt-reason "INVALID_INPUT"))
    ((not (c3d-r14-safe rt-a rt-y)) (setq rt-reason "UNSAFE_START"))
    ((= rt-delta 0.0) nil)
    ((and rt-lever (< rt-delta 0.0))
      (setq rt-angle (max 0.0 (+ rt-a rt-delta)))
      (if (= rt-angle 0.0) (setq rt-code "LIMIT")))
    (rt-lever
      (setq rt-angle (min (/ pi 3.0) (+ rt-a rt-delta))
            rt-height (c3d-r14g-height rt-p rt-angle))
      (cond
        ((>= rt-height rt-high)
          (setq rt-code "STOP" rt-root (c3d-r14g-root rt-a rt-angle rt-high T)
                rt-bisect (c3d-r14g-stop rt-root rt-a rt-y T)
                rt-angle (car rt-root) rt-pos (c3d-get 'SAFE-Y rt-bisect)))
        ((> rt-height (+ rt-y 1.0e-12)) (setq rt-code "PUSH" rt-pos rt-height))))
    ((> rt-delta 0.0)
      ;; A point one millimetre beyond the stop suffices to bracket any
      ;; overshoot, including a very large requested mouse increment.
      (setq rt-pos (min (+ rt-high 1.0) (+ (float rt-y) rt-delta)))
      (if (>= rt-pos rt-high)
        (setq rt-code "STOP" rt-root (c3d-r14g-root rt-y rt-pos rt-high nil)
              rt-bisect (c3d-r14g-stop rt-root rt-a rt-y nil) rt-pos (car rt-root))))
    (T
      (setq rt-pos (max rt-low (+ (float rt-y) rt-delta)))
      (cond
        ((= rt-pos rt-low) (setq rt-angle 0.0 rt-code "LIMIT"))
        ((> (c3d-r14g-height rt-p rt-a) (+ rt-pos 1.0e-12))
          (setq rt-code "PUSH" rt-angle (car (c3d-r14g-root 0.0 rt-a rt-pos T)))))))
  (if (and rt-bisect (> (c3d-get 'WIDTH-MM rt-bisect) 0.001))
    (setq rt-reason "UNPROVEN_BRACKET"))
  (if (and (not rt-reason) (not (c3d-r14-safe rt-angle rt-pos)))
    (setq rt-reason "UNSAFE_ENDPOINT"))
  (if rt-reason
    (setq rt-code "BLOCKED" rt-angle rt-a rt-pos rt-y rt-da 0.0 rt-dy 0.0 rt-bisect nil)
    (setq rt-da (abs (- rt-angle rt-a)) rt-dy (abs (- rt-pos rt-y))))
  (list (cons 'STATUS rt-code) (cons 'ANGLE rt-angle) (cons 'Y rt-pos)
        (cons 'DRIVE (if rt-lever rt-da rt-dy)) (cons 'FOLLOW (if rt-lever rt-dy rt-da))
        (cons 'BISECTION rt-bisect) (cons 'BLOCK-REASON rt-reason)))
