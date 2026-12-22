;;; Dimensions and support planes come from a fresh scan, never from a
;;; drawing name, colour, saved marker or a presumed contact normal.
(defun c3d-r14-leaf (rl-owner rl-scan / rl-b rl-found)
  (foreach rl-b (c3d-get 'BODIES rl-scan)
    (if (equal rl-owner (c3d-get 'OWNER rl-b)) (setq rl-found rl-b)))
  rl-found)

(defun c3d-r14-raw (rl-b rl-scan / rl-id rl-row)
  (setq rl-id (c3d-get 'ID rl-b))
  (if (and rl-id (equal (c3d-get 'PATH rl-b) (list rl-id))
           (setq rl-row (assoc rl-id (cddr (c3d-get 'RAW rl-scan))))
           (c3d-d6-box-p (cdr rl-row))
           (equal (c3d-get 'BOX rl-b) (cdr rl-row) 1.0e-5))
    (cdr rl-row)))

(defun c3d-r14-span (rl-a rl-b rl-i)
  (list (max (nth rl-i (car rl-a)) (nth rl-i (car rl-b)))
        (min (nth rl-i (cadr rl-a)) (nth rl-i (cadr rl-b)))))

(defun c3d-r14-wide (rl-range)
  (> (- (cadr rl-range) (car rl-range)) 1.0e-6))

(defun c3d-r14-local (rl-l rl-angle rl-pivot / rl-reply)
  (setq rl-reply (C3D_CI22_LEVER_8 (c3d-get 'ID rl-l) (float rl-angle) rl-pivot))
  (if (and (c3d-d6-list-p rl-reply) (= 1 (length rl-reply)))
    (setq rl-reply (car rl-reply)))
  (if (and (c3d-d6-list-p rl-reply) (equal (car rl-reply) "PROFILE")
           (c3d-d6-box-p (cdr rl-reply)))
    (cdr rl-reply)))

;;; The swept support point is inside the footprint for the full positive
;;; 60 degree arc. Relative height is monotone there. The stationary stop
;;; intersects the guide in X and Z and must be above the plate.
(defun c3d-r14-dimensions (rl-l rl-s rl-w rl-scan rl-pivot rl-base rl-angle rl-y /
    *r14-profile* rl-local rl-a rl-b rl-c rl-lw rl-map rl-size rl-tip rl-x rl-z rl-az
    rl-ceiling rl-end rl-offset rl-origin)
  (if (and rl-l rl-s rl-w (= 3 (length (c3d-get 'BODIES rl-scan)))
           (c3d-d6-vector-p rl-pivot) (c3d-d6-vector-p rl-base)
           (equal (caddr rl-pivot) (caddr rl-base) 1.0e-8)
           (<= 0.0 rl-angle (/ pi 3.0))
           (setq rl-a (c3d-r14-raw rl-l rl-scan))
           (setq rl-b (c3d-r14-raw rl-s rl-scan))
           (setq rl-c (c3d-r14-raw rl-w rl-scan))
           (setq rl-origin (list (car rl-base) rl-y (caddr rl-base)))
           (equal rl-origin (car rl-b) 1.0e-8)
           (setq rl-local (c3d-r14-local rl-l rl-angle rl-pivot))
           (<= (caar rl-local) 0.0) (<= (cadar rl-local) 0.0)
           (setq rl-map (c3d-g6-pose-to-affine-matrix
                    (c3d-g6-pose rl-pivot (c3d-r14-rotation rl-angle))))
           (setq rl-lw (c3d-d6-map-box rl-map rl-local))
           (equal rl-a rl-lw 1.0e-8)
           (c3d-r14-wide (setq rl-az (c3d-r14-span rl-a rl-b 2)))
           (c3d-r14-wide (setq rl-x (c3d-r14-span rl-b rl-c 0)))
           (c3d-r14-wide (setq rl-z (c3d-r14-span rl-b rl-c 2)))
           (equal "BOX" (C3D_CI22_BOX_8 (c3d-get 'ID rl-s)))
           (equal "BOX" (C3D_CI22_BOX_8 (c3d-get 'ID rl-w))))
    (progn
      (setq rl-size (- (cadr (cadr rl-b)) (cadar rl-b))
            rl-ceiling (- (cadar rl-c) rl-size)
            rl-tip (cadr rl-local) rl-end (/ pi 3.0)
            rl-offset (- (* (car rl-tip) (cos rl-end)) (* (cadr rl-tip) (sin rl-end)))
            *r14-profile* (list (car rl-tip) (cadr rl-tip) (cadr rl-pivot) rl-ceiling))
      (if (and (c3d-r14g-profile) (c3d-r14-safe rl-angle rl-y)
               (<= (caar rl-b) (+ (car rl-pivot) rl-offset))
               (>= (car (cadr rl-b)) (+ (car rl-pivot) (car rl-tip)))
               (> rl-size 1.0e-5))
        (list (cons 'PROFILE *r14-profile*) (cons 'PIVOT rl-pivot) (cons 'BASE rl-base)
              (cons 'ARM-BOX rl-local) (cons 'THICKNESS rl-size)
              (cons 'STOP-Y (cadar rl-c)) (cons 'STOP-X rl-x) (cons 'STOP-Z rl-z)
              (cons 'CONTACT-Z (* 0.5 (+ (car rl-az) (cadr rl-az)))))))))

(defun c3d-r14-layout (rl-l rl-s rl-w rl-scan / rl-base)
  (setq rl-base (c3d-dxf 10 rl-s nil))
  (if (c3d-d6-vector-p rl-base)
    (c3d-r14-dimensions
      (c3d-r14-leaf (c3d-dxf 5 rl-l nil) rl-scan)
      (c3d-r14-leaf (c3d-dxf 5 rl-s nil) rl-scan)
      (c3d-r14-leaf (c3d-dxf 5 rl-w nil) rl-scan)
      rl-scan (c3d-dxf 10 rl-l nil) rl-base 0.0 (cadr rl-base))))

(defun c3d-r14-proof (rv-pair / rv-old)
  (setq rv-old (c3d-get 'ORIGINAL rv-pair))
  (equal (c3d-get 'LAYOUT rv-pair)
         (c3d-r14-dimensions (c3d-get 'LEVER rv-pair) (c3d-get 'SLIDER rv-pair)
            (c3d-get 'STOP rv-pair) *ci-source* (c3d-get 'PIVOT rv-pair)
            (c3d-get 'BASE rv-pair) (car rv-old) (cadr rv-old))))

(defun c3d-r14-slide-pos (rv-pair rv-y / rv-base)
  (setq rv-base (c3d-get 'BASE rv-pair))
  (list (car rv-base) rv-y (caddr rv-base)))
