;;; R16. Three rectangular levers turning about parallel positive Z axes.
;;; Profile = (LA tA LB tB LC tC dxAB dyAB dxBC dyBC wall-rise).
;;; Each local XY rectangle extends from (-t,-t) to (L,t).
(defun c3d-r16g-profile-p (lg-p)
  (and (c3d-d6-list-p lg-p) (= (length lg-p) 11)
       (vl-every '(lambda (lg-x) (and (c3d-d6-number-p lg-x) (> lg-x 0.0))) lg-p)))

(defun c3d-r16g-angles-p (lg-v)
  (and (c3d-d6-list-p lg-v) (= (length lg-v) 3)
       (vl-every '(lambda (lg-x) (and (c3d-d6-number-p lg-x) (<= 0.0 lg-x (/ pi 3.0)))) lg-v)))

;;; One adjacent pair = (L t next-L next-t dx dy), starting at 0 or 2.
(defun c3d-r16g-edge (lg-p lg-i)
  (mapcar '(lambda (lg-k) (nth (+ lg-k lg-i) lg-p)) '(0 1 2 3 6 7)))

(defun c3d-r16g-square (lg-x)
  (* (float lg-x) lg-x))

;;; In the following arm's frame the supporting corner switches to the
;;; upper heel when its angle exceeds the preceding arm's angle.
(defun c3d-r16g-gap (lg-e lg-a lg-b / lg-r)
  (setq lg-r (- lg-a lg-b))
  (- (* (nth 5 lg-e) (cos lg-b)) (* (nth 4 lg-e) (sin lg-b)) (nth 3 lg-e)
     (* (if (< lg-r 0.0) (- (cadr lg-e)) (car lg-e)) (sin lg-r))
     (* (cadr lg-e) (cos lg-r))))

(defun c3d-r16-gaps (lg-p lg-v)
  (if (and (c3d-r16g-profile-p lg-p) (c3d-r16g-angles-p lg-v))
    (list (c3d-r16g-gap (c3d-r16g-edge lg-p 0) (car lg-v) (cadr lg-v))
          (c3d-r16g-gap (c3d-r16g-edge lg-p 2) (cadr lg-v) (caddr lg-v))
          (- (nth 10 lg-p) (* (nth 4 lg-p) (sin (caddr lg-v)))
                           (* (nth 5 lg-p) (cos (caddr lg-v)))))))

;;; Rising branch of L sin(r) + t cos(r) = h, using atan2 for asin.
(defun c3d-r16g-rise (lg-l lg-t lg-h / lg-x2)
  (if (and (> lg-h lg-t)
           (> (setq lg-x2 (- (+ (c3d-r16g-square lg-l) (c3d-r16g-square lg-t))
                              (c3d-r16g-square lg-h))) 0.0))
    (- (atan lg-h (sqrt lg-x2)) (atan lg-t lg-l))))

(defun c3d-r16g-reverse (lg-e lg-b / lg-r)
  (if (setq lg-r (c3d-r16g-rise (car lg-e) (cadr lg-e)
                   (- (* (nth 5 lg-e) (cos lg-b)) (* (nth 4 lg-e) (sin lg-b)) (nth 3 lg-e))))
    (+ lg-b lg-r)))

;;; At contact let h=dy cos(b)-dx sin(b)-next-t. The upper arm's local
;;; abscissa u is sqrt(L^2+t^2-h^2) - dx cos(b) - dy sin(b).
;;; The bound on L cos(a) - t sin(a) makes u positive and u'(b)<0.
;;; Checking u(0)<next-L therefore certifies the whole finite face.
(defun c3d-r16g-cap (lg-e lg-b / lg-l lg-t lg-next lg-dx lg-dy lg-a lg-x2)
  (setq lg-l (car lg-e) lg-t (cadr lg-e) lg-next (nth 3 lg-e)
        lg-dx (nth 4 lg-e) lg-dy (nth 5 lg-e))
  (if (and
        ;; Even the heel's maximum projection is clear for a <= b.
        (> (- (* lg-dy (cos lg-b)) (* lg-dx (sin lg-b)) lg-next) (* (sqrt 2.0) lg-t))
        (setq lg-a (c3d-r16g-reverse lg-e lg-b))
        (< lg-b lg-a) (<= lg-a (/ pi 3.0))
        ;; For a >= b, the normal gap decreases with a and increases with b.
        (> (- (* lg-l (cos lg-a)) (* lg-t (sin lg-a)))
           (sqrt (+ (c3d-r16g-square lg-dx) (c3d-r16g-square lg-dy))))
        (> (setq lg-x2 (- (+ (c3d-r16g-square lg-l) (c3d-r16g-square lg-t))
                           (c3d-r16g-square (- (float lg-dy) lg-next)))) 0.0)
        (< 0.0 (- (sqrt lg-x2) lg-dx) (caddr lg-e)))
    lg-a))

;;; Project the wall through B-C then A-B to get all three driver caps.
(defun c3d-r16-upper (lg-p / lg-a lg-b lg-c)
  (if (and (c3d-r16g-profile-p lg-p)
           (setq lg-c (c3d-r16g-rise (nth 4 lg-p) (nth 5 lg-p) (nth 10 lg-p)))
           (< 0.0 lg-c) (<= lg-c (/ pi 3.0))
           (> (* (nth 4 lg-p) (cos lg-c)) (* (nth 5 lg-p) (sin lg-c)))
           (setq lg-b (c3d-r16g-cap (c3d-r16g-edge lg-p 2) lg-c))
           (setq lg-a (c3d-r16g-cap (c3d-r16g-edge lg-p 0) lg-b)))
    (list lg-a lg-b lg-c)))

(defun c3d-r16g-safe (lg-p lg-v lg-max / lg-g)
  (and lg-max (setq lg-g (c3d-r16-gaps lg-p lg-v))
       (vl-every '(lambda (lg-x lg-y) (<= lg-x (+ lg-y 1.0e-13))) lg-v lg-max)
       (vl-every '(lambda (lg-d) (>= lg-d -1.0e-12)) lg-g)))

(defun c3d-r16-safe (lg-p lg-v)
  (c3d-r16g-safe lg-p lg-v (c3d-r16-upper lg-p)))

;;; The lower tip relative to the upper pivot is (x,y). Rotate the upper
;;; arm until its lower face supports the tip at a positive local X.
(defun c3d-r16g-forward (lg-e lg-a / lg-x lg-y lg-t lg-u2)
  (setq lg-x (- (* (car lg-e) (cos lg-a)) (* (cadr lg-e) (sin lg-a)) (nth 4 lg-e))
        lg-y (- (+ (* (car lg-e) (sin lg-a)) (* (cadr lg-e) (cos lg-a))) (nth 5 lg-e))
        lg-t (nth 3 lg-e)
        lg-u2 (- (+ (c3d-r16g-square lg-x) (c3d-r16g-square lg-y)) (c3d-r16g-square lg-t)))
  (if (and (> lg-x 0.0) (> lg-u2 0.0))
    (+ (atan lg-y lg-x) (atan lg-t (sqrt lg-u2)))))

;;; Hold the neighbour still until its old pose loses separation. The
;;; preceding and following sides are independent during withdrawal.
(defun c3d-r16g-step (lg-e lg-a lg-b lg-positive lg-cap / lg-contact)
  (cond
    ((>= (c3d-r16g-gap lg-e lg-a lg-b) -1.0e-12) (if lg-positive lg-b lg-a))
    (lg-positive
      (if (setq lg-contact (c3d-r16g-forward lg-e lg-a))
        (max lg-b (min lg-contact lg-cap))))
    ((setq lg-contact (c3d-r16g-reverse lg-e lg-b)) (min lg-a lg-contact))))

(defun c3d-r16g-advance (lg-p lg-v lg-max lg-i lg-goal lg-positive / lg-a lg-b lg-c)
  (setq lg-a (if (= lg-i 0) lg-goal (car lg-v))
        lg-b (if (= lg-i 1) lg-goal (cadr lg-v))
        lg-c (if (= lg-i 2) lg-goal (caddr lg-v)))
  (if lg-positive
    (progn
      (if (= lg-i 0)
        (setq lg-b (c3d-r16g-step (c3d-r16g-edge lg-p 0) lg-a lg-b T (cadr lg-max))))
      (if (and lg-b (< lg-i 2))
        (setq lg-c (c3d-r16g-step (c3d-r16g-edge lg-p 2) lg-b lg-c T (caddr lg-max)))))
    (progn
      (if (= lg-i 2)
        (setq lg-b (c3d-r16g-step (c3d-r16g-edge lg-p 2) lg-b lg-c nil nil)))
      (if (and lg-b (> lg-i 0))
        (setq lg-a (c3d-r16g-step (c3d-r16g-edge lg-p 0) lg-a lg-b nil nil)))))
  (if (and lg-a lg-b lg-c) (list lg-a lg-b lg-c)))

;;; The validated contact maps are increasing. Bisect the angular interval
;;; up to the known first wall contact and retain its safe lower endpoint.
(defun c3d-r16g-stop (lg-from lg-cap / lg-lo lg-hi lg-mid lg-steps)
  (setq lg-lo lg-from lg-hi (max lg-from lg-cap) lg-steps 0)
  (while (and (< lg-steps 60) (> (- lg-hi lg-lo) 1.0e-15)
              (< lg-lo (setq lg-mid (* 0.5 (+ lg-lo lg-hi))) lg-hi))
    (setq lg-steps (1+ lg-steps))
    (if (< lg-mid lg-cap) (setq lg-lo lg-mid) (setq lg-hi lg-mid)))
  (list lg-lo
    (list (cons 'STATUS (if (> (- lg-lo lg-from) 1.0e-9) "CLIPPED" "AT_LIMIT"))
          '(METHOD . "LEVER_SUPPORT") '(UNIT . "RAD")
          (cons 'SAFE (- lg-lo lg-from)) (cons 'BLOCKED (- lg-hi lg-from))
          (cons 'WIDTH (- lg-hi lg-lo)) '(TOLERANCE . 1.0e-10) (cons 'ITERATIONS lg-steps))))

(defun c3d-r16-solve (lg-p lg-v lg-i lg-delta /
    lg-max lg-from lg-goal lg-cap lg-code lg-out lg-drive lg-follow lg-hit lg-wall
    lg-moves lg-j lg-step lg-reason)
  (setq lg-code "FREE" lg-out lg-v lg-drive 0.0 lg-follow 0.0)
  (cond
    ((not (setq lg-max (c3d-r16-upper lg-p))) (setq lg-reason "INVALID_PROFILE"))
    ((not (and (eq (type lg-i) 'INT) (<= 0 lg-i 2) (c3d-d6-number-p lg-delta)))
      (setq lg-reason "INVALID_INPUT"))
    ((not (c3d-r16g-safe lg-p lg-v lg-max)) (setq lg-reason "UNSAFE_START"))
    ((= lg-delta 0.0) nil)
    (T
      (setq lg-from (float (nth lg-i lg-v)) lg-goal (+ lg-from lg-delta)
            lg-cap (nth lg-i lg-max))
      (cond
        ((and (> lg-delta 0.0) (or (>= lg-goal lg-cap) (>= lg-delta (- lg-cap lg-from))))
          (setq lg-hit (c3d-r16g-stop lg-from lg-cap) lg-goal (car lg-hit)
                lg-wall (cadr lg-hit) lg-code "STOP"))
        ((<= lg-goal 0.0) (setq lg-goal 0.0 lg-code "LIMIT")))
      (if (/= lg-goal lg-from)
        (setq lg-out (c3d-r16g-advance lg-p lg-v lg-max lg-i lg-goal (> lg-delta 0.0))))
      (if (not (c3d-r16g-safe lg-p lg-out lg-max)) (setq lg-reason "UNSAFE_ENDPOINT"))))
  (if (not lg-reason)
    (progn
      (setq lg-moves (mapcar '- lg-out lg-v) lg-j 0)
      (foreach lg-step lg-moves
        (if (= lg-j lg-i) (setq lg-drive (abs lg-step))
          (setq lg-follow (+ lg-follow (abs lg-step))))
        (if (< (* lg-step lg-delta) 0.0) (setq lg-reason "REVERSED_TRAVEL"))
        (setq lg-j (1+ lg-j)))
      (if (and (equal lg-code "FREE") (> lg-follow 0.0)) (setq lg-code "PUSH"))))
  (if lg-reason
    (setq lg-code "BLOCKED" lg-out lg-v lg-moves '(0.0 0.0 0.0)
          lg-drive 0.0 lg-follow 0.0 lg-wall nil))
  (list (cons 'STATUS lg-code) (cons 'VALUES lg-out) (cons 'DISTANCES lg-moves)
        (cons 'DRIVE lg-drive) (cons 'FOLLOW lg-follow)
        (cons 'BISECTION lg-wall) (cons 'BLOCK-REASON lg-reason)))
