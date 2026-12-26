;;; R18. A spring-loaded follower stays in contact through the entire
;;; revolution. The profile has the same six fields as R17, but the fixed
;;; stop must clear the highest follower position over the whole period.
(defun c3d-r18-profile (/ sg-p)
  (setq sg-p (if (and (boundp '*r17-profile*) *r17-profile*)
               *r17-profile* '("FLAT" 5.0 10.0 0.0 0.0 19.0)))
  (if (and (c3d-d6-list-p sg-p) (= (length sg-p) 6)
           (vl-every 'c3d-d6-number-p (cdr sg-p))
           (< 0.0 (cadr sg-p) (caddr sg-p))
           (or (and (equal (car sg-p) "FLAT") (= (nth 3 sg-p) 0.0))
               (and (equal (car sg-p) "ROLLER") (> (nth 3 sg-p) 0.0)))
           (> (nth 5 sg-p) (+ (c3d-r17g-height sg-p (/ pi 2.0)) 1.0e-7)))
    sg-p))

(defun c3d-r18g-angle-p (sg-a)
  (and (c3d-d6-number-p sg-a) (<= -1.0e6 sg-a 1.0e6)))

;;; Normalize only for branch selection and reporting. ANGLE itself and
;;; the rolling displacement retain the signed number of revolutions.
(defun c3d-r18-phase (sg-a / sg-turn sg-x sg-eps)
  (if (c3d-r18g-angle-p sg-a)
    (progn
      (setq sg-turn (* 2.0 pi) sg-x (rem (float sg-a) sg-turn)
            sg-eps (* 3.0e-16 (abs sg-a)))
      (if (< sg-x 0.0) (setq sg-x (+ sg-turn sg-x)))
      (if (or (<= sg-x sg-eps) (>= sg-x (- sg-turn sg-eps))) 0.0 sg-x))))

(defun c3d-r18g-safe (sg-p sg-a sg-y)
  (and sg-p (c3d-r18g-angle-p sg-a) (c3d-d6-number-p sg-y)
       (< sg-y (nth 5 sg-p))
       (equal sg-y (c3d-r17g-height sg-p sg-a) 1.0e-9)
       (equal 0.0 (c3d-r17g-gap sg-p sg-a sg-y) 1.0e-9)))

(defun c3d-r18-safe (sg-a sg-y)
  (c3d-r18g-safe (c3d-r18-profile) sg-a sg-y))

;;; No-slip angle of the roller relative to its orientation at cam zero.
;;; beta = asin(e cos(a)/D), D=R+r. Integrating tangential velocity gives
;;; r*spin = D*(beta(a)-beta(0)) - R*a. The roller is external to the cam.
(defun c3d-r18g-beta (sg-d sg-x)
  (atan sg-x (sqrt (* (- sg-d sg-x) (+ sg-d sg-x)))))

(defun c3d-r18g-spin (sg-p sg-a / sg-d sg-e)
  (if (and sg-p (equal (car sg-p) "ROLLER") (c3d-r18g-angle-p sg-a))
    (progn
      (setq sg-d (+ (float (caddr sg-p)) (nth 3 sg-p)) sg-e (cadr sg-p))
      (/ (- (* sg-d (- (c3d-r18g-beta sg-d (* sg-e (cos sg-a)))
                        (c3d-r18g-beta sg-d sg-e)))
            (* (caddr sg-p) sg-a))
         (nth 3 sg-p)))))

(defun c3d-r18-spin (sg-a)
  (c3d-r18g-spin (c3d-r18-profile) sg-a))

;;; Principal angle on [-pi/2,pi/2]. For a roller, u = Y - pivotY,
;;; sin(a)=(u^2-(D-e)(D+e))/(2ue). Factor the cosine numerator to avoid
;;; subtracting nearly equal squares at the top and bottom of travel.
(defun c3d-r18g-principal (sg-p sg-y sg-lo sg-hi /
    sg-e sg-d sg-u sg-s sg-c)
  (cond
    ((<= sg-y sg-lo) (* -0.5 pi))
    ((>= sg-y sg-hi) (* 0.5 pi))
    (T
      (setq sg-e (cadr sg-p) sg-d (+ (float (caddr sg-p)) (nth 3 sg-p))
            sg-u (- (float sg-y) (nth 4 sg-p))
            sg-s (- sg-u sg-d)
            sg-c (* (- sg-y sg-lo) (- sg-hi sg-y)))
      (if (equal (car sg-p) "ROLLER")
        (setq sg-s (- (* sg-u sg-u) (* (- sg-d sg-e) (+ sg-d sg-e)))
              sg-c (* sg-c (+ sg-u sg-d sg-e) (- (+ sg-u sg-d) sg-e))))
      (atan sg-s (sqrt sg-c)))))

;;; Preserve the current monotone half-turn. At an extremum the inverse
;;; has two possible continuations. Use the increasing-angle continuation:
;;; from the top enter the falling branch, from the bottom the rising one.
(defun c3d-r18g-inverse (sg-p sg-a sg-y sg-lo sg-hi /
    sg-x sg-base sg-theta sg-eps)
  (setq sg-x (c3d-r18-phase sg-a) sg-base (- sg-a sg-x)
        sg-theta (c3d-r18g-principal sg-p sg-y sg-lo sg-hi)
        sg-eps (* 3.0e-16 (abs sg-a)))
  (cond
    ((< sg-x (- (* 0.5 pi) sg-eps)) (+ sg-base sg-theta))
    ((< sg-x (- (* 1.5 pi) sg-eps)) (+ sg-base (- pi sg-theta)))
    (T (+ sg-base (* 2.0 pi) sg-theta))))

(defun c3d-r18-solve (sg-a sg-y sg-driver sg-delta /
    sg-p sg-cam sg-angle sg-pos sg-low sg-high sg-code sg-reason sg-da sg-dy)
  (setq sg-p (c3d-r18-profile) sg-cam (equal sg-driver "CAM")
        sg-angle sg-a sg-pos sg-y sg-code "TRACK")
  (cond
    ((not sg-p) (setq sg-reason "INVALID_PROFILE"))
    ((not (and (or sg-cam (equal sg-driver "FOLLOWER")) (c3d-d6-number-p sg-delta)
               (c3d-d6-number-p sg-a) (c3d-d6-number-p sg-y)))
      (setq sg-reason "INVALID_INPUT"))
    ((not (c3d-r18g-safe sg-p sg-a sg-y)) (setq sg-reason "UNSAFE_START"))
    ((= sg-delta 0.0) nil)
    (sg-cam
      (setq sg-angle (+ (float sg-a) sg-delta))
      (if (c3d-r18g-angle-p sg-angle)
        (setq sg-pos (c3d-r17g-height sg-p sg-angle))
        (setq sg-reason "UNSAFE_ENDPOINT")))
    (T
      (setq sg-low (c3d-r17g-height sg-p (* -0.5 pi))
            sg-high (c3d-r17g-height sg-p (* 0.5 pi))
            sg-pos (+ (float sg-y) sg-delta))
      (cond
        ((and (> sg-delta 0.0) (or (>= sg-pos sg-high) (>= sg-delta (- sg-high sg-y))))
          (setq sg-pos (max sg-y sg-high) sg-code "LIMIT"))
        ((and (< sg-delta 0.0) (or (<= sg-pos sg-low) (<= sg-delta (- sg-low sg-y))))
          (setq sg-pos (min sg-y sg-low) sg-code "LIMIT")))
      (if (/= sg-pos sg-y)
        (setq sg-angle (c3d-r18g-inverse sg-p sg-a sg-pos sg-low sg-high)))))
  (if (and (not sg-reason) (not (c3d-r18g-safe sg-p sg-angle sg-pos)))
    (setq sg-reason "UNSAFE_ENDPOINT"))
  (if sg-reason
    (setq sg-code "BLOCKED" sg-angle sg-a sg-pos sg-y sg-da 0.0 sg-dy 0.0)
    (progn
      (setq sg-da (abs (- sg-angle sg-a)) sg-dy (abs (- sg-pos sg-y)))
      (if (and (not (equal sg-code "LIMIT")) (> sg-dy 1.0e-9))
        (setq sg-code (if (> sg-pos sg-y) "PUSH" "RETURN")))))
  (list (cons 'STATUS sg-code) (cons 'ANGLE sg-angle) (cons 'Y sg-pos)
        (cons 'DRIVE (if sg-cam sg-da sg-dy)) (cons 'FOLLOW (if sg-cam sg-dy sg-da))
        (cons 'SPIN (c3d-r18g-spin sg-p sg-angle))
        (cons 'BISECTION nil) (cons 'BLOCK-REASON sg-reason)))
