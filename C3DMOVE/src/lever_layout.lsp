;;; R16. Validate native profiles for the whole permitted angular travel.
;;; The extents of a rotated box alone do not identify the working face.
(defun c3d-r16-local (lv-body lv-raw lv-angle lv-origin / lv-local)
  (if (and (setq lv-local (c3d-r15-arm lv-body lv-raw lv-angle lv-origin))
           ;; The support function uses the actual heel for negative
           ;; relative angles. Require the pivot to be one half-width in.
           (equal (caar lv-local) (cadar lv-local) 1.0e-10))
    lv-local))

(defun c3d-r16-high (lv-o lv-arm lv-a)
  (+ (cadr lv-o) (* (caadr lv-arm) (sin lv-a))
                 (* (cadr (cadr lv-arm)) (cos lv-a))))

(defun c3d-r16-dimensions (lv-all lv-scan lv-origins lv-v /
    lv-raw lv-boxes lv-arms lv-wall lv-pa lv-pb lv-pc lv-aa lv-ab lv-ac
    lv-profile lv-upper lv-zs lv-ymax lv-cut)
  (if (and (= 4 (length lv-all) (length (c3d-get 'BODIES lv-scan)))
           (= 3 (length lv-origins) (length lv-v))
           (vl-every 'c3d-d6-vector-p lv-origins)
           (vl-every 'c3d-d6-number-p lv-v)
           (c3d-r15-unique (mapcar '(lambda (lv-b) (c3d-get 'OWNER lv-b)) lv-all))
           (c3d-r15-unique (mapcar '(lambda (lv-b) (c3d-get 'ID lv-b)) lv-all))
           (vl-every '(lambda (lv-b)
              (equal (c3d-get 'ID lv-b)
                     (c3d-get 'ID (c3d-r14-leaf (c3d-get 'OWNER lv-b) lv-scan)))) lv-all)
           (setq lv-raw (mapcar '(lambda (lv-b) (c3d-r14-raw lv-b lv-scan)) lv-all))
           (vl-every 'c3d-d6-box-p lv-raw)
           (setq lv-boxes (c3d-take 3 lv-raw) lv-wall (nth 3 lv-raw))
           (equal "BOX" (C3D_CI22_BOX_8 (c3d-get 'ID (nth 3 lv-all))))
           (setq lv-arms (mapcar 'c3d-r16-local (c3d-take 3 lv-all) lv-boxes lv-v lv-origins))
           (vl-every 'c3d-d6-box-p lv-arms)
           (setq lv-zs (mapcar '(lambda (lv-u lv-w) (c3d-r14-span lv-u lv-w 2))
                                 lv-boxes (cdr lv-raw)))
           (vl-every 'c3d-r14-wide lv-zs)
           (setq lv-pa (car lv-origins) lv-pb (cadr lv-origins) lv-pc (caddr lv-origins)
                 lv-aa (car lv-arms) lv-ab (cadr lv-arms) lv-ac (caddr lv-arms)
                 lv-profile (list (caadr lv-aa) (cadr (cadr lv-aa))
                            (caadr lv-ab) (cadr (cadr lv-ab))
                            (caadr lv-ac) (cadr (cadr lv-ac))
                            (- (car lv-pb) (car lv-pa)) (- (cadr lv-pb) (cadr lv-pa))
                            (- (car lv-pc) (car lv-pb)) (- (cadr lv-pc) (cadr lv-pb))
                            (- (cadar lv-wall) (cadr lv-pc))))
           (setq lv-upper (c3d-r16-upper lv-profile))
           (c3d-r16-safe lv-profile lv-v)
           ;; The highest point of C moves left as its angle increases.
           (c3d-r15-covers lv-pc lv-ac lv-wall (caddr lv-upper))
           ;; The only non-neighbour pairs are A/C, A/stop and B/stop.
           ;; Bound C's rotating heel from below by its circumradius.
           (setq lv-ymax (c3d-r16-high lv-pa lv-aa (car lv-upper))
                 lv-cut (- (cadr lv-pc) (c3d-r15-radius (car lv-ac))))
           (< (+ lv-ymax 1.0e-7) lv-cut)
           (< (+ 1.0e-7 (max lv-ymax (c3d-r16-high lv-pb lv-ab (cadr lv-upper))))
              (cadar lv-wall)))
    (list (cons 'PROFILE lv-profile) (cons 'UPPER lv-upper) (cons 'BOXES lv-raw)
          (cons 'ARMS lv-arms) (cons 'SPANS lv-zs) (cons 'STOP-Y (cadar lv-wall)))))

(defun c3d-r16-layout (lv-rows lv-scan / lv-origins lv-all)
  (if (and (= 4 (length lv-rows))
           (setq lv-origins (mapcar '(lambda (lv-e) (c3d-dxf 10 lv-e nil))
                                 (c3d-take 3 lv-rows)))
           (vl-every 'c3d-d6-vector-p lv-origins)
           (setq lv-all (mapcar '(lambda (lv-row)
              (c3d-r14-leaf (c3d-dxf 5 lv-row nil) lv-scan)) lv-rows))
           (vl-every '(lambda (lv-b) (c3d-get 'ID lv-b)) lv-all))
    (c3d-r16-dimensions lv-all lv-scan lv-origins '(0.0 0.0 0.0))))

(defun c3d-r16-proof (lv-group)
  (equal (c3d-get 'LAYOUT lv-group)
    (c3d-r16-dimensions (c3d-get 'ALL lv-group) *ci-source*
      (c3d-get 'ORIGINS lv-group) (c3d-get 'ORIGINAL lv-group))))

;;; WCS midpoint of a contact generator along Z, for C3DRESULT and marker.
(defun c3d-r16-tip (lv-idx lv-angle / lv-dims lv-o lv-tip lv-span lv-c lv-s)
  (setq lv-dims (c3d-get 'LAYOUT *r16-group*)
        lv-o (nth lv-idx (c3d-get 'ORIGINS *r16-group*))
        lv-tip (cadr (nth lv-idx (c3d-get 'ARMS lv-dims)))
        lv-span (nth lv-idx (c3d-get 'SPANS lv-dims))
        lv-c (cos lv-angle) lv-s (sin lv-angle))
  (list (+ (car lv-o) (* (car lv-tip) lv-c) (- (* (cadr lv-tip) lv-s)))
        (+ (cadr lv-o) (* (car lv-tip) lv-s) (* (cadr lv-tip) lv-c))
        (* 0.5 (+ (car lv-span) (cadr lv-span)))))
