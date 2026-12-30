;;; R11. One serial load path through independently constrained sliders.
;;; A node stores (index entry ratio signed-axis slide limit parent face-end).
;;; Entry and face-end are driver distances. Limit is local signed-axis travel.
(defun c3d-r11g-slide-p (rg-s)
  (and (c3d-d6-list-p rg-s) (= 4 (length rg-s))
       (c3d-d6-box-p (car rg-s)) (vl-every '< (caar rg-s) (cadar rg-s))
       (c3d-d6-box-p (cadr rg-s)) (vl-every '<= (caadr rg-s) (caar rg-s))
       (vl-every '<= (cadar rg-s) (cadadr rg-s)) (c3d-alert-path-p (caddr rg-s))
       (or (null (nth 3 rg-s)) (c3d-r10g-ramp (nth 3 rg-s)))))

(defun c3d-r11g-parallel (rg-a rg-b)
  (<= (c3d-vlength (c3d-vcross rg-a rg-b)) 1.0e-12))

(defun c3d-r11g-valid (rg-slides rg-walls rg-axes rg-dir rg-len rg-gap rg-limits /
                       rg-ok rg-s rg-paths rg-head)
  (setq rg-ok (and (c3d-d6-list-p rg-slides) (<= 3 (length rg-slides) 16)
    (c3d-d6-list-p rg-walls) (<= (+ (length rg-walls) (length rg-slides)) 256)
    (c3d-d6-list-p rg-axes) (c3d-d6-list-p rg-limits)
    (= (length rg-slides) (length rg-axes) (length rg-limits))
    (vl-every 'c3d-r10g-unit rg-axes) (c3d-r10g-unit rg-dir)
    (c3d-r11g-parallel (car rg-axes) rg-dir)
    (c3d-d6-number-p rg-gap) (>= rg-gap 0.0)
    (c3d-d6-number-p rg-len) (<= 0.0 rg-len 1.0e6)
    (vl-every '(lambda (rg-p)
      (and (c3d-d6-list-p rg-p) (= 2 (length rg-p))
           (vl-every '(lambda (rg-v) (or (null rg-v) (and (c3d-d6-number-p rg-v) (>= rg-v 0.0))))
                     rg-p))) rg-limits)
    (vl-every 'c3d-r11g-slide-p rg-slides)))
  ;; A raw-box overlap must already be justified by opposing support planes.
  (while (and rg-ok rg-slides)
    (setq rg-head (car rg-slides) rg-slides (cdr rg-slides)
          rg-ok (and (not (member (caddr rg-head) rg-paths))
            (vl-every '(lambda (rg-b)
              (or (c3d-r8-separated (car rg-head) (car rg-b) (car rg-head) (car rg-b))
                  (c3d-r10-safe rg-head rg-b 0.0))) rg-slides))
          rg-paths (cons (caddr rg-head) rg-paths)))
  (and rg-ok (vl-every '(lambda (rg-w)
    (and (c3d-d6-list-p rg-w) (c3d-d6-box-p (c3d-get 'BOX rg-w))
         (c3d-alert-path-p (c3d-get 'PATH rg-w))
         (not (member (c3d-get 'PATH rg-w) rg-paths)))) rg-walls)))

(defun c3d-r11g-distance (rg-node rg-driver)
  (c3d-r10g-follow rg-driver (cadr rg-node) (caddr rg-node) (nth 5 rg-node)))

;;; A ramp may transmit via an ordinary flat face only if the entire face
;;; survives the inclined cut. Maximize n.p on that fixed-coordinate face.
(defun c3d-r11g-flat-p (rg-s rg-index rg-positive / rg-face rg-box rg-point)
  (if (not (setq rg-face (nth 3 rg-s))) T
    (progn
      (setq rg-box (car rg-s)
            rg-point (mapcar '(lambda (rg-i rg-n rg-l rg-h)
              (if (if (= rg-i rg-index) rg-positive (> rg-n 0.0)) rg-h rg-l))
              '(0 1 2) (cadr rg-face) (car rg-box) (cadr rg-box)))
      (<= (c3d-d6-dot (cadr rg-face) (c3d-v- rg-point (caddr rg-face))) 0.0))))

(defun c3d-r11g-flat (rg-a rg-b rg-dir rg-len / rg-at rg-end rg-i rg-v rg-found)
  (if (setq rg-at (c3d-r8-entry (car rg-a) (car rg-b) rg-dir rg-len))
    (progn
      (setq rg-end (c3d-d6-shift (car rg-a) (c3d-vscale rg-dir rg-at)))
      (foreach rg-i '(0 1 2)
        (setq rg-v (nth rg-i rg-dir))
        (if (and (or (and (> rg-v 0.0) (equal (nth rg-i (cadr rg-end)) (nth rg-i (caar rg-b)) 1.0e-8))
                     (and (< rg-v 0.0) (equal (nth rg-i (car rg-end)) (nth rg-i (cadar rg-b)) 1.0e-8)))
                 (c3d-r11g-flat-p rg-a rg-i (> rg-v 0.0))
                 (c3d-r11g-flat-p rg-b rg-i (< rg-v 0.0)))
          (setq rg-found rg-at)))))
  rg-found)

;;; Compute an event from the tail's original pose to a stationary target.
;;; An earlier link may still have a later event. Keep it until that target
;;; joins the train or the requested travel stops short of that event.
(defun c3d-r11g-event (rg-tail rg-index rg-b rg-axis rg-limits rg-high /
    rg-a rg-dir rg-len rg-geo rg-na rg-nb rg-at rg-child rg-k rg-room rg-entry rg-rate)
  (setq rg-a (nth 4 rg-tail) rg-dir (nth 3 rg-tail) rg-len (c3d-r11g-distance rg-tail rg-high))
  (if (<= (c3d-d6-gap (c3d-r7-envelope (car rg-a) (c3d-vscale rg-dir rg-len)) (car rg-b)) 1.0e-8)
    (progn
      (cond
        ((c3d-r11g-parallel rg-dir rg-axis)
          (if (setq rg-at (c3d-r11g-flat rg-a rg-b rg-dir rg-len))
            (setq rg-child rg-dir rg-k 1.0)))
        ((and (setq rg-geo (c3d-r10g-geometry rg-a rg-b)) (>= (cadr rg-geo) 0.0)
              (> (setq rg-na (c3d-d6-dot (car rg-geo) rg-dir)) 1.0e-8)
              (<= (/ (cadr rg-geo) rg-na) rg-len))
          (setq rg-at (/ (cadr rg-geo) rg-na) rg-nb (c3d-d6-dot (car rg-geo) rg-axis))
          (if (> (abs rg-nb) 1.0e-8)
            (progn
              (setq rg-child (if (> rg-nb 0.0) rg-axis (c3d-vscale rg-axis -1.0))
                    rg-k (/ rg-na (abs rg-nb))
                    rg-room (c3d-r10g-span rg-geo rg-dir rg-child rg-at rg-k))
              (if (and rg-room (< rg-room 0.0)) (setq rg-k nil))))))
      ;; A missing or clipped flat face cannot transmit. If the proposed
      ;; stroke would also lose separation, queue a refusal unless another
      ;; link engages this target first. The caller rechecks all final pairs.
      (if (and (null rg-at)
               (not (c3d-r8-separated (car rg-a) (car rg-b)
                 (c3d-d6-shift (car rg-a) (c3d-vscale rg-dir rg-len)) (car rg-b)))
               (not (and (or rg-geo (setq rg-geo (c3d-r10g-geometry rg-a rg-b)))
                         (>= (cadr rg-geo) (max 0.0 (* rg-len (c3d-d6-dot (car rg-geo) rg-dir)))))))
        (if (not (setq rg-at (c3d-r8-entry (car rg-a) (car rg-b) rg-dir rg-len)))
          (setq rg-at rg-len)))
      (if rg-at
        (progn
          (setq rg-entry (min rg-high (+ (cadr rg-tail) (/ rg-at (caddr rg-tail))))
                rg-rate (if rg-k (* rg-k (caddr rg-tail))))
          (list rg-index rg-entry rg-rate rg-child rg-b
            (if rg-child (if (> (c3d-d6-dot rg-axis rg-child) 0.0) (car rg-limits) (cadr rg-limits)))
            (car rg-tail) (if rg-room (+ rg-entry (/ rg-room (caddr rg-tail))))))))))

;;; Each directed transfer is evaluated at most once. A tie between paths,
;;; a second output from a previous link, or an unsupported face blocks.
(defun c3d-r11g-plan (rg-slides rg-axes rg-dir rg-len rg-gap rg-limits /
    rg-high rg-first rg-state rg-face rg-tail rg-active rg-pending rg-event rg-i rg-best rg-tie
    rg-cap rg-quit rg-target)
  (setq rg-first (if (> (c3d-d6-dot rg-dir (car rg-axes)) 0.0) (caar rg-limits) (cadar rg-limits))
        rg-state (if (and rg-first (<= rg-first rg-len)) "LIMIT" "FREE")
        rg-high (if rg-first (min rg-first rg-len) rg-len)
        rg-tail (list 0 0.0 1.0 rg-dir (car rg-slides) rg-first)
        rg-active (list rg-tail) rg-quit (> rg-gap 0.0))
  (while (not rg-quit)
    (setq rg-best nil rg-tie nil rg-i 0)
    (foreach rg-target rg-slides
      (if (and (not (assoc rg-i rg-active))
               (setq rg-event (c3d-r11g-event rg-tail rg-i rg-target
                                 (nth rg-i rg-axes) (nth rg-i rg-limits) rg-high)))
        (setq rg-pending (cons rg-event rg-pending)))
      (setq rg-i (1+ rg-i)))
    (foreach rg-event rg-pending
      (if (and (not (assoc (car rg-event) rg-active)) (<= (cadr rg-event) rg-high))
        (cond
          ((and rg-best (equal (cadr rg-best) (cadr rg-event) 1.0e-9)) (setq rg-tie T))
          ((or (null rg-best) (< (cadr rg-event) (cadr rg-best)))
            (setq rg-best rg-event rg-tie nil)))))
    (cond
      ((not rg-best) (setq rg-quit T))
      ((or rg-tie (/= (nth 6 rg-best) (car rg-tail)) (not (c3d-d6-number-p (caddr rg-best)))
           (<= (caddr rg-best) 0.0))
        ;; An earlier wall can still stop the serial path before the branch.
        (setq rg-state "BLOCKED" rg-high (cadr rg-best) rg-quit T))
      (T
        (setq rg-tail rg-best rg-active (cons rg-tail rg-active))
        (if (not (equal rg-state "LIMIT"))
          (setq rg-state (if (or (equal rg-state "PUSH") (< (cadr rg-tail) rg-high)) "PUSH" "CONTACT")))
        (if (and (nth 5 rg-tail)
                 (<= (setq rg-cap (+ (cadr rg-tail) (/ (nth 5 rg-tail) (caddr rg-tail)))) rg-high))
          (setq rg-state "LIMIT" rg-high rg-cap rg-face nil))
        (if (and (nth 7 rg-tail) (<= (nth 7 rg-tail) rg-high))
          (setq rg-state "LIMIT" rg-high (nth 7 rg-tail) rg-face T))
        (if (> (c3d-r11g-distance rg-tail rg-high) 1.0e6)
          (setq rg-state "BLOCKED" rg-high 0.0 rg-quit T)))))
  (list rg-state rg-high (reverse rg-active) rg-face))

;;; Positive clearance suppresses all transfers. Use the actual support
;;; normal wherever it proves initial clearance, otherwise use raw obstacles
;;; with the same conservative padding as ordinary swept collision checks.
(defun c3d-r11g-jobs (rg-plan rg-slides rg-walls rg-dir rg-gap /
    rg-high rg-a rg-b rg-geo rg-rate rg-planes rg-node rg-list rg-count rg-groups)
  (setq rg-high (cadr rg-plan) rg-count 0 rg-a (car rg-slides))
  (if (> rg-gap 0.0)
    (foreach rg-b (cdr rg-slides)
      (if (and (setq rg-geo (c3d-r10g-geometry rg-a rg-b))
               (or (> (cadr rg-geo) rg-gap) (<= (c3d-d6-gap (cadr rg-a) (cadr rg-b)) rg-gap)))
        (progn
          (setq rg-rate (max 0.0 (c3d-d6-dot rg-dir (car rg-geo))))
          (if (<= (- (cadr rg-geo) (* rg-rate rg-high)) rg-gap)
            (setq rg-planes (cons (list (cadr rg-geo) rg-rate
                  (list (cadr rg-a) (cadr rg-b) (list (caddr rg-a) (caddr rg-b))) rg-geo) rg-planes)
                  rg-count (1+ rg-count))))
        (setq rg-walls (cons (list (cons 'BOX (cadr rg-b)) (cons 'PATH (caddr rg-b))) rg-walls)))))
  (foreach rg-node (caddr rg-plan)
    (if (setq rg-list (c3d-r8-jobs (nth 4 rg-node) rg-walls (nth 3 rg-node)
                          (c3d-r11g-distance rg-node rg-high) rg-gap))
      (setq rg-groups (cons (cons rg-node rg-list) rg-groups) rg-count (+ rg-count (length rg-list)))))
  (list rg-count rg-groups rg-planes rg-dir rg-gap))

(defun c3d-r11g-hit (rg-jobs rg-x / rg-groups rg-planes rg-gap rg-p rg-g rg-node rg-d rg-delta rg-hit)
  (setq rg-groups (cadr rg-jobs) rg-planes (caddr rg-jobs) rg-gap (nth 4 rg-jobs))
  (while (and rg-planes (not rg-hit))
    (setq rg-p (car rg-planes) rg-planes (cdr rg-planes))
    (if (<= (- (car rg-p) (* rg-x (cadr rg-p))) rg-gap)
      (setq rg-hit (list (caddr rg-p) (c3d-vscale (nth 3 rg-jobs) rg-x) (nth 3 rg-p)))))
  (while (and rg-groups (not rg-hit))
    (setq rg-g (car rg-groups) rg-groups (cdr rg-groups) rg-node (car rg-g)
          rg-d (c3d-r11g-distance rg-node rg-x))
    (if (and (or (> rg-d 0.0) (= (car rg-node) 0))
             (setq rg-delta (c3d-vscale (nth 3 rg-node) rg-d)
                   rg-p (c3d-r7-hit (cdr rg-g) rg-delta rg-gap)))
      (setq rg-hit (list rg-p rg-delta))))
  rg-hit)

(defun c3d-r11g-stop (rg-jobs rg-high rg-start /
    rg-state rg-low rg-n rg-hit rg-mid rg-next rg-region rg-bracket)
  (setq rg-low 0.0 rg-n 0 rg-state "STOP" rg-hit (c3d-r11g-hit rg-jobs rg-high))
  (cond
    ((not rg-hit) (setq rg-state "BLOCKED"))
    ((setq rg-next (c3d-r11g-hit rg-jobs 0.0)) (setq rg-hit rg-next rg-high 0.0)))
  (while (and (equal rg-state "STOP") (> (- rg-high rg-low) 0.001))
    (cond
      ((or (>= rg-n 24) (> (* (1+ rg-n) (car rg-jobs)) 8192)
           (and rg-start (> (c3d-g6af-elapsed rg-start) 150.0))) (setq rg-state "BLOCKED"))
      ((and rg-start (= (rem rg-n 4) 0) (not (c3d-jm-permit))) (setq rg-state "INPUT_CHANGED"))
      (T
        (setq rg-mid (* 0.5 (+ rg-low rg-high)) rg-n (1+ rg-n)
              rg-next (c3d-r11g-hit rg-jobs rg-mid))
        (if rg-next (setq rg-high rg-mid rg-hit rg-next) (setq rg-low rg-mid)))))
  (if (equal rg-state "STOP")
    (setq rg-region (if (caddr rg-hit) (c3d-r10g-region (caddr rg-hit) (cadr rg-hit)))
          rg-bracket (list (cons 'STATUS (if (> rg-low 1.0e-7) "CLIPPED" "AT_LIMIT"))
            (cons 'METHOD (if (caddr rg-hit) "SUPPORT_PLANE" "SWEPT_AABB"))
            (cons 'SAFE rg-low) (cons 'BLOCKED rg-high) (cons 'WIDTH (- rg-high rg-low))
            '(TOLERANCE . 0.001) (cons 'ITERATIONS rg-n) (cons 'PAIR (caddr (car rg-hit)))
            (cons 'REGION (if rg-region rg-region
              (c3d-r7-region (car rg-hit) (cadr rg-hit) (nth 4 rg-jobs))))))
    (setq rg-low 0.0))
  (list rg-state rg-low rg-bracket))

(defun c3d-r11-solve (rg-slides rg-walls rg-axes rg-dir rg-len rg-gap rg-limits rg-live /
    rg-start rg-plan rg-state rg-drive rg-active rg-face rg-jobs rg-stop rg-bracket
    rg-node rg-used rg-order rg-i rg-directions rg-distances rg-entries rg-ratios rg-axis)
  (setq rg-start (if rg-live (getvar "MILLISECS")) rg-state "BLOCKED" rg-drive 0.0)
  (if (c3d-r11g-valid rg-slides rg-walls rg-axes rg-dir rg-len rg-gap rg-limits)
    (progn
      (setq rg-plan (c3d-r11g-plan rg-slides rg-axes rg-dir rg-len rg-gap rg-limits)
            rg-state (car rg-plan) rg-drive (cadr rg-plan) rg-active (caddr rg-plan)
            rg-face (nth 3 rg-plan))
      (if (and (> rg-drive 0.0)
               (> (car (setq rg-jobs (c3d-r11g-jobs rg-plan rg-slides rg-walls rg-dir rg-gap))) 0))
        (setq rg-stop (c3d-r11g-stop rg-jobs rg-drive rg-start)
              rg-state (car rg-stop) rg-drive (cadr rg-stop) rg-bracket (caddr rg-stop) rg-face nil))))
  (if (and rg-start (not (equal rg-state "INPUT_CHANGED")) (> (c3d-g6af-elapsed rg-start) 150.0))
    (setq rg-state "BLOCKED" rg-drive 0.0 rg-bracket nil))
  ;; Return only those nodes actually reached before a wall or limit.
  (if (member rg-state '("BLOCKED" "INPUT_CHANGED"))
    (setq rg-drive 0.0 rg-active (if rg-active (list (car rg-active))) rg-face nil))
  (foreach rg-node rg-active
    (if (<= (cadr rg-node) rg-drive)
      (setq rg-used (cons rg-node rg-used) rg-order (cons (car rg-node) rg-order))))
  (setq rg-i 0)
  (if (and (c3d-d6-list-p rg-axes) (<= (length rg-axes) 16))
    (foreach rg-axis rg-axes
      (setq rg-node (assoc rg-i rg-used)
            rg-distances (cons (if rg-node (c3d-r11g-distance rg-node rg-drive) 0.0) rg-distances)
            rg-directions (cons (if rg-node (nth 3 rg-node) rg-axis) rg-directions)
            rg-entries (cons (cadr rg-node) rg-entries)
            rg-ratios (cons (if rg-node (caddr rg-node) 0.0) rg-ratios) rg-i (1+ rg-i))))
  (list (cons 'STATUS rg-state) (cons 'DRIVE rg-drive)
        (cons 'DISTANCES (reverse rg-distances)) (cons 'DIRECTIONS (reverse rg-directions))
        (cons 'ENTRIES (reverse rg-entries)) (cons 'RATIOS (reverse rg-ratios))
        (cons 'ORDER (reverse rg-order)) (cons 'FACE-LIMIT rg-face) (cons 'BISECTION rg-bracket)))
