;;; R15. Prove the full stroke of a PIN/SLIDER/PIN/SLIDER train.
;;; Inputs are either selected entity rows at registration or fresh native
;;; leaves with the saved assembly pose. No layer/handle implies a shape.
(defun c3d-r15-pin-p (mx-i) (or (= mx-i 0) (= mx-i 2)))

(defun c3d-r15-arm (mx-body mx-raw mx-angle mx-origin / mx-local mx-map)
  (if (and (<= 0.0 mx-angle (/ pi 3.0))
           (setq mx-local (c3d-r14-local mx-body mx-angle mx-origin))
           (<= (caar mx-local) 0.0) (> (caadr mx-local) 0.0)
           (> (cadr (cadr mx-local)) 0.0)
           (equal (- (cadar mx-local)) (cadr (cadr mx-local)) 1.0e-10)
           (setq mx-map (c3d-g6-pose-to-affine-matrix
              (c3d-g6-pose mx-origin (c3d-r14-rotation mx-angle))))
           (equal mx-raw (c3d-d6-map-box mx-map mx-local) 1.0e-8))
    mx-local))

(defun c3d-r15-slide-pos (mx-origin mx-y)
  (list (car mx-origin) mx-y (caddr mx-origin)))

(defun c3d-r15-thick (mx-box)
  (- (cadr (cadr mx-box)) (cadar mx-box)))

;;; x of the top-right corner decreases over the permitted positive arc.
(defun c3d-r15-covers (mx-pin mx-arm mx-box mx-cap / mx-x mx-tip)
  (setq mx-x (car mx-pin) mx-tip (cadr mx-arm))
  (and (<= (caar mx-box) (+ mx-x (* (car mx-tip) (cos mx-cap))
                                 (- (* (cadr mx-tip) (sin mx-cap)))))
       (>= (caadr mx-box) (+ mx-x (car mx-tip)))))

(defun c3d-r15-radius (mx-pt)
  (sqrt (+ (* (car mx-pt) (car mx-pt)) (* (cadr mx-pt) (cadr mx-pt)))))

(defun c3d-r15-dimensions (mx-all mx-scan mx-origins mx-v /
    mx-raw mx-aa mx-b mx-cc mx-d mx-w mx-pa mx-pc mx-a mx-c mx-offset
    mx-profile mx-max mx-x mx-z mx-t)
  (if (and (= 5 (length mx-all) (length (c3d-get 'BODIES mx-scan)))
           (= 4 (length mx-origins) (length mx-v))
           (vl-every 'c3d-d6-vector-p mx-origins)
           (vl-every 'c3d-d6-number-p mx-v)
           (vl-every '(lambda (mx-body) (and (c3d-get 'OWNER mx-body)
                        (equal (c3d-get 'ID mx-body)
                          (c3d-get 'ID (c3d-r14-leaf (c3d-get 'OWNER mx-body) mx-scan)))))
                     mx-all)
           (setq mx-raw (mapcar '(lambda (mx-body) (c3d-r14-raw mx-body mx-scan)) mx-all))
           (vl-every 'c3d-d6-box-p mx-raw)
           (setq mx-aa (car mx-raw) mx-b (cadr mx-raw) mx-cc (caddr mx-raw)
                 mx-d (nth 3 mx-raw) mx-w (nth 4 mx-raw)
                 mx-pa (car mx-origins) mx-pc (caddr mx-origins))
           (equal (car mx-b) (c3d-r15-slide-pos (cadr mx-origins) (cadr mx-v)) 1.0e-8)
           (equal (car mx-d) (c3d-r15-slide-pos (nth 3 mx-origins) (nth 3 mx-v)) 1.0e-8)
           (vl-every '(lambda (mx-i) (equal "BOX"
                  (C3D_CI22_BOX_8 (c3d-get 'ID (nth mx-i mx-all))))) '(1 3 4))
           (setq mx-a (c3d-r15-arm (car mx-all) mx-aa (car mx-v) mx-pa))
           (setq mx-c (c3d-r15-arm (caddr mx-all) mx-cc (caddr mx-v) mx-pc))
           (c3d-r14-wide (c3d-r14-span mx-aa mx-b 2))
           (c3d-r14-wide (c3d-r14-span mx-b mx-cc 2))
           (c3d-r14-wide (c3d-r14-span mx-cc mx-d 2))
           (c3d-r14-wide (setq mx-x (c3d-r14-span mx-d mx-w 0)))
           (c3d-r14-wide (setq mx-z (c3d-r14-span mx-d mx-w 2)))
           (> (setq mx-t (c3d-r15-thick mx-d)) 1.0e-5)
           (> (c3d-r15-thick mx-b) 1.0e-5)
           (setq mx-offset (- (caar mx-b) (car mx-pc))
                 mx-profile (list (caadr mx-a) (cadr (cadr mx-a)) (cadr mx-pa)
                       (cadr mx-pc) mx-offset (cadr (cadr mx-c)) (caadr mx-c)
                       (c3d-r15-thick mx-b) (- (cadar mx-w) mx-t)))
           (setq mx-max (c3d-r15-upper mx-profile))
           (c3d-r15-safe mx-profile mx-v)
           (c3d-r15-covers mx-pa mx-a mx-b (car mx-max))
           (c3d-r15-covers mx-pc mx-c mx-d (caddr mx-max))
           ;; B's left top corner stays under the finite lower face of C.
           ;; Its local X when touching is (offset - t sin c) / cos c.
           (> mx-offset (cadr (cadr mx-c)))
           (< (/ mx-offset (cos (caddr mx-max))) (caadr mx-c))
           ;; Non-neighbours: A stays below the rotating heel of C. A/B
           ;; stay left of both D and stop. C <= D bottom < stop by design.
           (< (+ (cadr mx-max) 1.0e-7)
              (- (cadr mx-pc) (c3d-r15-radius (car mx-c))))
           (< (+ 1.0e-7 (max (caadr mx-b) (+ (car mx-pa) (c3d-r15-radius (cadr mx-a)))))
              (min (caar mx-d) (caar mx-w))))
    (list (cons 'PROFILE mx-profile) (cons 'UPPER mx-max)
          (cons 'BOXES mx-raw) (cons 'ARMS (list mx-a mx-c))
          (cons 'THICKNESS mx-t) (cons 'STOP-X mx-x)
          (cons 'STOP-Y (cadar mx-w)) (cons 'STOP-Z mx-z))))

(defun c3d-r15-layout (ml-rows ml-scan / ml-origins ml-all)
  (if (and (= 5 (length ml-rows))
           (setq ml-origins (mapcar '(lambda (ml-i) (c3d-dxf 10 (nth ml-i ml-rows) nil))
                                    '(0 1 2 3)))
           (vl-every 'c3d-d6-vector-p ml-origins)
           (setq ml-all (mapcar '(lambda (ml-row)
              (c3d-r14-leaf (c3d-dxf 5 ml-row nil) ml-scan)) ml-rows))
           (vl-every '(lambda (ml-body) (c3d-get 'ID ml-body)) ml-all))
    (c3d-r15-dimensions ml-all ml-scan ml-origins
      (list 0.0 (cadr (cadr ml-origins)) 0.0 (cadr (nth 3 ml-origins))))))

(defun c3d-r15-proof (ml-group)
  (equal (c3d-get 'LAYOUT ml-group)
    (c3d-r15-dimensions (c3d-get 'ALL ml-group) *ci-source*
      (c3d-get 'ORIGINS ml-group) (c3d-get 'ORIGINAL ml-group))))
