;;; R15. The layout check certifies the overlapping contact footprints.
;;; Profile = (length-A top-A pivot-A-Y pivot-C-Y offset top-C length-C
;;;            thickness-B ceiling-D). Positions = (angle-A B-Y angle-C D-Y).
;;; Angles are radians and slider coordinates are absolute WCS values.
(defun c3d-r15-ha (mx-p mx-a)
  (+ (nth 2 mx-p) (* (car mx-p) (sin mx-a)) (* (cadr mx-p) (cos mx-a))))

;;; The lowest point of the underside over B is on its left edge. Solve
;;; for the highest B underside, subtracting B's thickness only once.
(defun c3d-r15-bc (mx-p mx-c)
  (+ (- (float (nth 3 mx-p)) (nth 7 mx-p))
     (/ (- (* (nth 4 mx-p) (sin mx-c)) (nth 5 mx-p)) (cos mx-c))))

(defun c3d-r15-hc (mx-p mx-c)
  (+ (nth 3 mx-p) (* (nth 6 mx-p) (sin mx-c)) (* (nth 5 mx-p) (cos mx-c))))

;;; h' = L cos(a) - t sin(a), bc' = (offset - t sin(c))/cos(c)^2.
;;; Only invert strictly increasing profiles over the full permitted arc.
(defun c3d-r15g-shape (mx-p / mx-end mx-s mx-k)
  (setq mx-end (/ pi 3.0) mx-s (sin mx-end) mx-k (cos mx-end))
  (and (c3d-d6-list-p mx-p) (= (length mx-p) 9) (vl-every 'c3d-d6-number-p mx-p)
       (< 0.0 (car mx-p)) (> (cadr mx-p) 0.0) (> (nth 6 mx-p) 0.0)
       (> (nth 5 mx-p) 0.0) (> (nth 7 mx-p) 0.0)
       (> (- (* (car mx-p) mx-k) (* (cadr mx-p) mx-s)) 1.0e-5)
       (> (- (* (nth 6 mx-p) mx-k) (* (nth 5 mx-p) mx-s)) 1.0e-5)
       (> (- (nth 4 mx-p) (* (nth 5 mx-p) mx-s)) 1.0e-5)
       (<= (c3d-r15-ha mx-p 0.0) (c3d-r15-bc mx-p 0.0))
       (< (c3d-r15-hc mx-p 0.0) (nth 8 mx-p))
       (<= (nth 8 mx-p) (c3d-r15-hc mx-p mx-end))))

;;; BC must round upward to leave room for B. Inverting either tip height
;;; rounds downward to keep the tip below the contacted slider.
(defun c3d-r15g-inverse (mx-p mx-fn mx-y mx-above / mx-lo mx-hi mx-mid mx-h mx-n)
  (setq mx-lo 0.0 mx-hi (/ pi 3.0) mx-n 0)
  (cond
    ((<= mx-y (apply mx-fn (list mx-p mx-lo))) mx-lo)
    ((>= mx-y (apply mx-fn (list mx-p mx-hi))) mx-hi)
    (T
      (while (and (< mx-n 60) (< mx-lo (setq mx-mid (* 0.5 (+ mx-lo mx-hi))) mx-hi))
        (setq mx-h (apply mx-fn (list mx-p mx-mid)) mx-n (1+ mx-n))
        (cond ((< mx-h mx-y) (setq mx-lo mx-mid))
              ((> mx-h mx-y) (setq mx-hi mx-mid))
              (T (setq mx-lo mx-mid mx-hi mx-mid))))
      (if mx-above mx-hi mx-lo))))

;;; Project the fixed wall backward through all three support functions.
;;; At this simultaneous contact the limit is known for every driver.
(defun c3d-r15-upper (mx-p / mx-d mx-c mx-b)
  (if (c3d-r15g-shape mx-p)
    (progn
      (setq mx-d (nth 8 mx-p) mx-c (c3d-r15g-inverse mx-p 'c3d-r15-hc mx-d nil)
            mx-b (c3d-r15-bc mx-p mx-c))
      (if (<= mx-b (c3d-r15-ha mx-p (/ pi 3.0)))
        (list (c3d-r15g-inverse mx-p 'c3d-r15-ha mx-b nil) mx-b mx-c mx-d)))))

(defun c3d-r15-lower (mx-p)
  (if (c3d-r15-upper mx-p)
    (list 0.0 (c3d-r15-ha mx-p 0.0) 0.0 (c3d-r15-hc mx-p 0.0))))

(defun c3d-r15g-safe (mx-p mx-v / mx-a mx-b mx-c mx-d)
  (and (c3d-r15g-shape mx-p)
       (c3d-d6-list-p mx-v) (= (length mx-v) 4) (vl-every 'c3d-d6-number-p mx-v)
       (<= 0.0 (setq mx-a (car mx-v)) (/ pi 3.0))
       (<= 0.0 (setq mx-c (caddr mx-v)) (/ pi 3.0))
       (<= (c3d-r15-ha mx-p 0.0) (setq mx-b (cadr mx-v)))
       (<= (c3d-r15-hc mx-p 0.0) (setq mx-d (nth 3 mx-v)) (nth 8 mx-p))
       (<= (c3d-r15-ha mx-p mx-a) (+ mx-b 1.0e-12))
       (<= mx-b (+ (c3d-r15-bc mx-p mx-c) 1.0e-12))
       (<= (c3d-r15-hc mx-p mx-c) (+ mx-d 1.0e-12))))

(defun c3d-r15-safe (mx-p mx-v)
  ;; When A covers B's full arc, its reachable upper pose follows directly
  ;; from monotonicity. Otherwise check the actual angle at the wall.
  (and (c3d-r15g-safe mx-p mx-v)
       (or (>= (c3d-r15-ha mx-p (/ pi 3.0)) (c3d-r15-bc mx-p (/ pi 3.0)))
           (c3d-r15-upper mx-p))))

;;; A positive stroke only raises downstream values. A negative stroke
;;; only lowers upstream values. Compute the envelope from the initial
;;; positions at every driver value, including partial strokes.
(defun c3d-r15g-advance (mx-p mx-v mx-i mx-goal mx-forward mx-upper /
    mx-a mx-b mx-c mx-d mx-h)
  (setq mx-a (if (= mx-i 0) mx-goal (car mx-v))
        mx-b (if (= mx-i 1) mx-goal (cadr mx-v))
        mx-c (if (= mx-i 2) mx-goal (caddr mx-v))
        mx-d (if (= mx-i 3) mx-goal (nth 3 mx-v)))
  (if mx-forward
    (progn
      (if (and (= mx-i 0) (> (setq mx-h (c3d-r15-ha mx-p mx-a)) (+ mx-b 1.0e-12)))
        (setq mx-b mx-h))
      (if (and (<= mx-i 1) (> mx-b (+ (c3d-r15-bc mx-p mx-c) 1.0e-12)))
        (setq mx-c (min (caddr mx-upper) (c3d-r15g-inverse mx-p 'c3d-r15-bc mx-b T))))
      (if (and (<= mx-i 2) (> (setq mx-h (c3d-r15-hc mx-p mx-c)) (+ mx-d 1.0e-12)))
        (setq mx-d mx-h)))
    (progn
      (if (and (= mx-i 3) (> (c3d-r15-hc mx-p mx-c) (+ mx-d 1.0e-12)))
        (setq mx-c (c3d-r15g-inverse mx-p 'c3d-r15-hc mx-d nil)))
      (if (and (>= mx-i 2) (> mx-b (+ (setq mx-h (c3d-r15-bc mx-p mx-c)) 1.0e-12)))
        (setq mx-b mx-h))
      (if (and (>= mx-i 1) (> (c3d-r15-ha mx-p mx-a) (+ mx-b 1.0e-12)))
        (setq mx-a (c3d-r15g-inverse mx-p 'c3d-r15-ha mx-b nil)))))
  (list mx-a mx-b mx-c mx-d))

;;; Because all three laws are increasing, reaching the projected driver
;;; limit is equivalent to reaching the upper wall. Bisect that one scalar
;;; instead of nesting inversions at every trial of the entire chain.
(defun c3d-r15g-stop (mx-i mx-from mx-cap mx-delta / mx-lo mx-hi mx-mid mx-n mx-width)
  (setq mx-n 0 mx-lo mx-from
        mx-hi (if (>= mx-from mx-cap) mx-from
                (min (+ mx-cap 1.0) (max mx-cap (+ mx-from mx-delta)))))
  (while (and (< mx-n 60) (> (- mx-hi mx-lo) 1.0e-14)
              (< mx-lo (setq mx-mid (* 0.5 (+ mx-lo mx-hi))) mx-hi))
    (setq mx-n (1+ mx-n))
    (if (< mx-mid mx-cap) (setq mx-lo mx-mid) (setq mx-hi mx-mid)))
  (setq mx-width (- mx-hi mx-lo))
  (if (<= mx-width 1.0e-10)
    (list mx-lo
      (list (cons 'STATUS (if (> (- mx-lo mx-from) 1.0e-9) "CLIPPED" "AT_LIMIT"))
            '(METHOD . "MIXED_SUPPORT") (cons 'UNIT (if (member mx-i '(0 2)) "RAD" "MM"))
            (cons 'SAFE (- mx-lo mx-from)) (cons 'BLOCKED (- mx-hi mx-from))
            (cons 'WIDTH mx-width) '(TOLERANCE . 1.0e-10) (cons 'ITERATIONS mx-n)))))

(defun c3d-r15-solve (mx-p mx-v mx-i mx-delta /
    mx-upper mx-from mx-goal mx-forward mx-cap mx-limit mx-wall mx-hit mx-values
    mx-state mx-reason mx-distances mx-drive mx-follow mx-j mx-step)
  (setq mx-state "FREE" mx-values mx-v mx-follow 0.0 mx-drive 0.0)
  (cond
    ((not (setq mx-upper (c3d-r15-upper mx-p))) (setq mx-reason "INVALID_PROFILE"))
    ((not (and (eq (type mx-i) 'INT) (<= 0 mx-i 3) (c3d-d6-number-p mx-delta)))
      (setq mx-reason "INVALID_INPUT"))
    ((not (c3d-r15g-safe mx-p mx-v)) (setq mx-reason "UNSAFE_START"))
    ((= mx-delta 0.0) nil)
    (T
      (setq mx-from (float (nth mx-i mx-v)) mx-forward (> mx-delta 0.0)
            mx-cap (nth mx-i mx-upper)
            mx-limit (cond ((= mx-i 1) (c3d-r15-ha mx-p 0.0))
                           ((= mx-i 3) (c3d-r15-hc mx-p 0.0)) (T 0.0))
            mx-goal (+ mx-from mx-delta))
      (cond
        ((and mx-forward (or (>= mx-goal mx-cap) (>= mx-delta (- mx-cap mx-from))))
          (if (setq mx-hit (c3d-r15g-stop mx-i mx-from mx-cap mx-delta))
            (setq mx-state "STOP" mx-goal (car mx-hit) mx-wall (cadr mx-hit))
            (setq mx-reason "UNPROVEN_BRACKET")))
        ((and (not mx-forward) (or (<= mx-goal mx-limit) (<= mx-delta (- mx-limit mx-from))))
          (setq mx-state "LIMIT" mx-goal mx-limit)))
      (if (and (not mx-reason) (/= mx-goal mx-from))
        (setq mx-values (c3d-r15g-advance mx-p mx-v mx-i mx-goal mx-forward mx-upper)))
      (if (not (c3d-r15g-safe mx-p mx-values)) (setq mx-reason "UNSAFE_ENDPOINT"))))
  (if (not mx-reason)
    (progn
      (setq mx-distances (mapcar '- mx-values mx-v) mx-j 0)
      (foreach mx-step mx-distances
        (if (= mx-j mx-i) (setq mx-drive (abs mx-step))
          (setq mx-follow (+ mx-follow (abs mx-step))))
        (if (or (and (> mx-step 0.0) (< mx-delta 0.0)) (and (< mx-step 0.0) (> mx-delta 0.0)))
          (setq mx-reason "REVERSED_TRAVEL"))
        (setq mx-j (1+ mx-j)))
      (if (and (equal mx-state "FREE") (> mx-follow 0.0)) (setq mx-state "PUSH"))))
  (if mx-reason
    (setq mx-state "BLOCKED" mx-values mx-v mx-distances '(0.0 0.0 0.0 0.0)
          mx-drive 0.0 mx-follow 0.0 mx-wall nil))
  (list (cons 'STATUS mx-state) (cons 'VALUES mx-values) (cons 'DISTANCES mx-distances)
        (cons 'DRIVE mx-drive) (cons 'FOLLOW mx-follow)
        (cons 'BISECTION mx-wall) (cons 'BLOCK-REASON mx-reason)))
