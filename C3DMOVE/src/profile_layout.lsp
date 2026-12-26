;;; The scalar output of TRACK is relative to the pin, not to the WCS.
;;; Unwrap one ResultBuffer list level, and preserve native diagnostics.
(defun c3d-r19-reply (pk-v)
  (if (and (c3d-d6-list-p pk-v) (= (length pk-v) 1)) (setq pk-v (car pk-v)))
  (if (and (eq (type pk-v) 'STR) (equal (substr pk-v 1 10) "CI22_ERROR"))
    (c3d-d6c-fail pk-v))
  pk-v)

;;; TRACK, Y, Xc, Yc, Nx, Ny, spin, minimum Y, maximum Y, outer radius.
;;; The contact radius and normal must reconstruct the actual roller centre.
(defun c3d-r19-track (pk-loop pk-r pk-a / pk-m pk-h pk-x pk-y pk-u pk-v)
  (if (and (c3d-r18g-angle-p pk-a) (c3d-d6-number-p pk-r) (>= pk-r 0.0)
           (setq pk-m (c3d-r19-reply (C3D_CI22_TRACK_11 pk-loop (float pk-r) (float pk-a))))
           (c3d-d6-list-p pk-m) (= 10 (length pk-m)) (equal "TRACK" (car pk-m))
           (vl-every 'c3d-d6-number-p (cdr pk-m))
           (setq pk-h (cadr pk-m) pk-x (caddr pk-m) pk-y (nth 3 pk-m)
                 pk-u (nth 4 pk-m) pk-v (nth 5 pk-m))
           (> pk-v 0.0) (equal 1.0 (+ (* pk-u pk-u) (* pk-v pk-v)) 1.0e-9)
           (< pk-r (nth 7 pk-m) (nth 8 pk-m))
           (equal (+ pk-r (nth 9 pk-m)) (nth 8 pk-m) 1.0e-8)
           (<= (- (nth 7 pk-m) 1.0e-8) pk-h (+ (nth 8 pk-m) 1.0e-8))
           (<= (sqrt (+ (* pk-x pk-x) (* pk-y pk-y))) (+ (nth 9 pk-m) 1.0e-8))
           (equal pk-h (+ pk-y (* pk-r pk-v)) 1.0e-8)
           (if (> pk-r 0.0)
             (equal 0.0 (+ pk-x (* pk-r pk-u)) 1.0e-8)
             (and (= 0.0 pk-u (nth 6 pk-m)) (= 1.0 pk-v))))
    pk-m))

;;; Undo the actual drawing angle to retain the zero-angle reference on
;;; subsequent CMOVE calls. The two cap rings have been matched by PRISM.
(defun c3d-r19-ring (pk-cam pk-box pk-pin pk-a / pk-row pk-c pk-s pk-lo pk-hi pk-x pk-y pk-pts)
  (setq pk-row (c3d-r19-reply (C3D_CI22_PRISM_11 (c3d-get 'ID pk-cam)))
        pk-c (cos pk-a) pk-s (sin pk-a) pk-lo (car pk-box) pk-hi (cadr pk-box))
  (if (and (c3d-d6-list-p pk-row) (<= 15 (length pk-row) 723)
           (equal "PRISM" (car pk-row))
           (equal (cadr pk-row) (caddr pk-lo) 1.0e-7)
           (equal (caddr pk-row) (caddr pk-hi) 1.0e-7)
           (setq pk-pts (cdddr pk-row))
           (vl-every '(lambda (pk-p)
             (and (c3d-d6-vector-p pk-p) (= 0.0 (caddr pk-p))
               (<= (- (car pk-lo) 1.0e-7) (car pk-p) (+ (car pk-hi) 1.0e-7))
               (<= (- (cadr pk-lo) 1.0e-7) (cadr pk-p) (+ (cadr pk-hi) 1.0e-7)))) pk-pts))
    (mapcar '(lambda (pk-p)
      (setq pk-x (- (car pk-p) (car pk-pin)) pk-y (- (cadr pk-p) (cadr pk-pin)))
      (list (+ (* pk-x pk-c) (* pk-y pk-s)) (- (* pk-y pk-c) (* pk-x pk-s)) 0.0)) pk-pts)))

;;; PROFILE = (kind outerRadius minHeight rollerRadius pinY limit ring maxHeight).
;;; The entire polar sweep is covered by the plate. For a roller, contact
;;; is restricted to the outward boundary of the convex offset curve.
(defun c3d-r19-dimensions (pk-a pk-b pk-w pk-scan pk-pivot pk-base pk-angle pk-y /
    pk-ba pk-bb pk-bw pk-ab pk-ring pk-shape pk-r pk-x pk-y0 pk-h pk-zero pk-max
    pk-seat pk-limit pk-profile)
  (if (and pk-a pk-b pk-w (= 3 (length (c3d-get 'BODIES pk-scan)))
           (c3d-r15-unique (mapcar '(lambda (pk-one) (c3d-get 'OWNER pk-one))
                                   (list pk-a pk-b pk-w)))
           (c3d-d6-vector-p pk-pivot) (c3d-d6-vector-p pk-base)
           (equal (caddr pk-pivot) (caddr pk-base) 1.0e-8)
           (c3d-r18g-angle-p pk-angle) (c3d-d6-number-p pk-y)
           (setq pk-ba (c3d-r14-raw pk-a pk-scan))
           (setq pk-bb (c3d-r14-raw pk-b pk-scan))
           (setq pk-bw (c3d-r14-raw pk-w pk-scan))
           (c3d-r14-wide (setq pk-ab (c3d-r14-span pk-ba pk-bb 2)))
           (setq pk-ring (c3d-r19-ring pk-a pk-ba pk-pivot pk-angle))
           (equal "BOX" (C3D_CI22_BOX_11 (c3d-get 'ID pk-w)))
           (setq pk-shape (c3d-r17-follower pk-b pk-bb pk-bw pk-pivot pk-base 0.0 pk-y))
           (setq pk-r (cadr pk-shape) pk-x (car pk-pivot) pk-y0 (cadr pk-pivot)
                 pk-h (c3d-r19-track pk-ring pk-r pk-angle))
           (setq pk-zero (if (= 0.0 pk-angle) pk-h (c3d-r19-track pk-ring pk-r 0.0)))
           (equal (cadr pk-base) (+ pk-y0 (cadr pk-zero)) 1.0e-8)
           (equal pk-y (+ pk-y0 (cadr pk-h)) 1.0e-8)
           (setq pk-max (nth 9 pk-h) pk-seat (cadar pk-bw) pk-limit (- pk-seat (caddr pk-shape)))
           (< (caar pk-bw) pk-x (caadr pk-bw))
           (or (> pk-r 0.0)
               (and (<= (caar pk-bb) (- pk-x pk-max)) (>= (caadr pk-bb) (+ pk-x pk-max))))
           (< (+ pk-y0 (nth 8 pk-h) 1.0e-7) pk-limit))
    (progn
      (setq pk-profile (list (car pk-shape) pk-max (nth 7 pk-h) pk-r pk-y0 pk-limit
                             pk-ring (nth 8 pk-h)))
      (list '(SPRING . T) '(POLYGON . T) (cons 'PROFILE pk-profile) (cons 'SHAPE pk-shape)
            (cons 'BOXES (list pk-ba pk-bb pk-bw)) (cons 'THICKNESS (caddr pk-shape))
            (cons 'STOP-Y pk-seat) (cons 'STOP-X (nth 3 pk-shape)) (cons 'STOP-Z (nth 4 pk-shape))
            (cons 'CONTACT-Z (* 0.5 (+ (car pk-ab) (cadr pk-ab))))))))
