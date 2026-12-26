;;; Pure geometry. Both entry points take the ORIGINAL captured D6C solid.
;;; BASE is the owner's absolute pose when the WCS bounds were measured.
(defun c3d-ci-geometry-base (ci-body / ci-row ci-seen ci-base ci-part ci-chain)
  (if (not (c3d-d6-list-p ci-body)) (c3d-d6c-fail "COLLISION_BODY_SCHEMA"))
  (foreach ci-row ci-body
    (if (or (atom ci-row) (member (car ci-row) ci-seen))
      (c3d-d6c-fail "COLLISION_BODY_SCHEMA"))
    (setq ci-seen (cons (car ci-row) ci-seen)))
  (setq ci-base (c3d-get 'BASE ci-body) ci-part (c3d-get 'PART ci-body)
        ci-chain (c3d-get 'CHAIN ci-body))
  (if (not (and (c3d-d6-box-p (c3d-get 'BOX ci-body))
                (assoc 'CHAIN ci-body) (c3d-d6-list-p ci-chain)
                (vl-every 'c3d-d6-matrix-p ci-chain)
                (or (and (null ci-base) (null ci-part))
                    (and (c3d-d6-id-p ci-part) (c3d-g6-screw-pose-p ci-base)))))
    (c3d-d6c-fail "COLLISION_BODY_GEOMETRY"))
  ci-base)

;;; The leaf-to-world chain already includes the original top-level INSERT.
;;; Append the world-space displacement, never the absolute target transform.
(defun c3d-ci-displacement (ci-base ci-pose / ci-map)
  (if (not (if ci-base (c3d-g6-screw-pose-p ci-pose) (null ci-pose)))
    (c3d-d6c-fail "COLLISION_POSE_MISMATCH"))
  (if (not (equal ci-base ci-pose))
    (progn
      (setq ci-map (c3d-g6-pose-to-affine-matrix
        (if (equal (c3d-get 'ROTATION ci-base) (c3d-get 'ROTATION ci-pose))
          (c3d-g6-pose (c3d-v- (c3d-get 'POSITION ci-pose) (c3d-get 'POSITION ci-base))
                       (c3d-g6-mat3-identity))
          (c3d-g6-pose-compose ci-pose (c3d-g6-pose-inverse ci-base)))))
      (if (not (c3d-d6-matrix-p ci-map)) (c3d-d6c-fail "COLLISION_TRANSFORM"))
      ci-map)))

(defun c3d-ci-map-bounds (ci-box ci-map / ci-bounds)
  (setq ci-bounds (if ci-map (c3d-d6-map-box ci-map ci-box) ci-box))
  (if (not (c3d-d6-box-p ci-bounds)) (c3d-d6c-fail "COLLISION_BOUNDS"))
  ci-bounds)

(defun c3d-ci-placed (ci-body ci-pose / ci-map)
  (setq ci-map (c3d-ci-displacement (c3d-ci-geometry-base ci-body) ci-pose))
  (if ci-map
    (c3d-put 'BOX (c3d-ci-map-bounds (c3d-get 'BOX ci-body) ci-map)
      (c3d-put 'CHAIN (append (c3d-get 'CHAIN ci-body) (list ci-map)) ci-body))
    ci-body))

;;; For a shortest screw step (0 <= theta <= pi) axial travel is linear.
;;; A corner departs from its chord by at most the circular sagitta
;;; 0.5 * transverse chord length * tan(theta/4). The full 3D chord gives
;;; an upper bound even with axial travel. Use ||R1-R0||_F / sqrt(8) for
;;; sin(theta/2), preserving very small angles lost by trace subtraction.
(defun c3d-ci-arc-pad (ci-box ci-left ci-right ci-r0 ci-r1
                      / ci-row ci-sum ci-sin ci-max ci-pt ci-diff)
  (setq ci-sum 0.0 ci-max 0.0)
  (foreach ci-row (mapcar 'c3d-v- ci-r0 ci-r1)
    (setq ci-sum (+ ci-sum (c3d-d6-dot ci-row ci-row))))
  (setq ci-sin (min 1.0 (+ 1.0e-9 (sqrt (/ ci-sum 8.0)))))
  (foreach ci-pt (c3d-d6-corners ci-box)
    (setq ci-diff (c3d-v- (if ci-left (c3d-d6-map-point ci-left ci-pt) ci-pt)
                          (if ci-right (c3d-d6-map-point ci-right ci-pt) ci-pt))
          ci-max (max ci-max (c3d-d6-dot ci-diff ci-diff))))
  (/ (* 0.5 (sqrt ci-max) ci-sin) (+ 1.0 (sqrt (max 0.0 (- 1.0 (* ci-sin ci-sin)))))))

;;; The box is a broad-phase bound for one interpolated preview step only.
;;; It cannot certify an arbitrary joint trajectory or a multi-turn motion.
(defun c3d-ci-sweep (ci-body ci-from ci-to / ci-base ci-left ci-right ci-box ci-out ci-r0 ci-r1)
  (setq ci-base (c3d-ci-geometry-base ci-body)
        ci-left (c3d-ci-displacement ci-base ci-from)
        ci-right (c3d-ci-displacement ci-base ci-to)
        ci-box (c3d-get 'BOX ci-body)
        ci-out (c3d-ci-map-bounds ci-box ci-left))
  (if (not (equal ci-from ci-to))
    (progn
      (setq ci-out (c3d-d6-enclose (append ci-out (c3d-ci-map-bounds ci-box ci-right)))
            ci-r0 (c3d-get 'ROTATION ci-from) ci-r1 (c3d-get 'ROTATION ci-to))
      (if (not (equal ci-r0 ci-r1))
        (setq ci-out (c3d-d6-expand ci-out (c3d-ci-arc-pad ci-box ci-left ci-right ci-r0 ci-r1))))))
  (if (not (c3d-d6-box-p ci-out)) (c3d-d6c-fail "COLLISION_SWEEP_BOUNDS"))
  ci-out)
