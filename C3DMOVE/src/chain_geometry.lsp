;;; Parallel sliders in a single verified frame. The driver is row 0.
;;; A reached slide moves max(0, driver travel - its contact distance).
;;; All coordinates are WCS. Only live calls check elapsed time and input.
(defun c3d-r9g-valid (cg-slides cg-walls cg-dir cg-len cg-gap cg-limits /
    cg-left cg-slide cg-raw cg-pad cg-path cg-seen cg-wall cg-ok)
  (setq cg-ok (and (c3d-d6-list-p cg-slides) (<= 2 (length cg-slides) 16)
    (c3d-d6-list-p cg-walls) (<= (+ (length cg-slides) (length cg-walls)) 256)
    (c3d-d6-list-p cg-limits) (= (length cg-slides) (length cg-limits))
    (vl-every '(lambda (cg-v) (or (null cg-v) (and (c3d-d6-number-p cg-v) (>= cg-v 0.0)))) cg-limits)
    (c3d-d6-vector-p cg-dir) (equal (c3d-d6-dot cg-dir cg-dir) 1.0 1.0e-8)
    (c3d-d6-number-p cg-len) (>= cg-len 0.0)
    (c3d-d6-number-p cg-gap) (>= cg-gap 0.0))
    cg-left cg-slides)
  (while (and cg-ok cg-left)
    (setq cg-slide (car cg-left) cg-left (cdr cg-left)
          cg-ok (and (c3d-d6-list-p cg-slide) (= (length cg-slide) 3)
            (c3d-d6-box-p (setq cg-raw (car cg-slide)))
            (vl-every '< (car cg-raw) (cadr cg-raw))
            (c3d-d6-box-p (setq cg-pad (cadr cg-slide)))
            (vl-every '<= (car cg-pad) (car cg-raw)) (vl-every '<= (cadr cg-raw) (cadr cg-pad))
            (setq cg-path (caddr cg-slide)) (not (member cg-path cg-seen))))
    (setq cg-seen (cons cg-path cg-seen)))
  (if cg-ok
    (foreach cg-wall cg-walls
      (if (not (and (c3d-d6-list-p cg-wall) (c3d-d6-box-p (c3d-get 'BOX cg-wall))
                    (c3d-get 'PATH cg-wall) (not (member (c3d-get 'PATH cg-wall) cg-seen))))
        (setq cg-ok nil))))
  ;; A shared face is permitted. A pre-existing overlap is never a push.
  (while (and cg-ok cg-slides)
    (setq cg-raw (caar cg-slides) cg-slides (cdr cg-slides)
          cg-ok (vl-every '(lambda (cg-s) (c3d-r8-separated cg-raw (car cg-s) cg-raw (car cg-s)))
                          cg-slides)))
  cg-ok)

;;; Dijkstra over directed face contacts. A row is (index delay raw-box).
;;; Finalize the earliest reachable row, then test only its unsettled
;;; neighbors. This visits at most n(n-1)/2 edges, even for touching groups.
(defun c3d-r9g-earliest (cg-rows / cg-row cg-best)
  (foreach cg-row cg-rows
    (if (and (cadr cg-row) (or (null cg-best) (< (cadr cg-row) (cadr cg-best))))
      (setq cg-best cg-row)))
  cg-best)

(defun c3d-r9g-entries (cg-slides cg-dir cg-len cg-gap /
    cg-i cg-row cg-slide cg-rows cg-best cg-at cg-cost cg-next cg-final cg-out)
  (setq cg-i 0)
  (foreach cg-slide cg-slides
    (setq cg-rows (cons (list cg-i (if (= cg-i 0) 0.0) (car cg-slide)) cg-rows)
          cg-i (1+ cg-i)))
  (if (> cg-gap 0.0)
    (setq cg-final '((0 . 0.0)))
    (while (setq cg-best (c3d-r9g-earliest cg-rows))
      (setq cg-at (cadr cg-best) cg-final (cons (cons (car cg-best) cg-at) cg-final) cg-next nil)
      (foreach cg-row cg-rows
        (if (/= (car cg-best) (car cg-row))
          (progn
            (if (and (or (null (cadr cg-row)) (< cg-at (cadr cg-row)))
                     (setq cg-cost (c3d-r8-entry (caddr cg-best) (caddr cg-row) cg-dir (- cg-len cg-at)))
                     (or (null (cadr cg-row)) (< (+ cg-at cg-cost) (cadr cg-row))))
              (setq cg-row (list (car cg-row) (+ cg-at cg-cost) (caddr cg-row))))
            (setq cg-next (cons cg-row cg-next)))))
      (setq cg-rows cg-next)))
  (repeat cg-i
    (setq cg-i (1- cg-i) cg-out (cons (cdr (assoc cg-i cg-final)) cg-out)))
  cg-out)

;;; Retain a job group only if a full prefix can violate the margin.
;;; A positive gap turns every other slider into a fixed obstacle.
(defun c3d-r9g-groups (cg-slides cg-walls cg-dir cg-high cg-gap cg-entries /
    cg-slide cg-delay cg-jobs cg-groups)
  (if (> cg-gap 0.0)
    (foreach cg-slide (cdr cg-slides)
      (setq cg-walls (cons (list (cons 'BOX (cadr cg-slide)) (cons 'PATH (caddr cg-slide))) cg-walls))))
  (foreach cg-slide cg-slides
    (setq cg-delay (car cg-entries) cg-entries (cdr cg-entries))
    (if (and cg-delay (> cg-high cg-delay)
             (setq cg-jobs (c3d-r8-jobs cg-slide cg-walls cg-dir (- cg-high cg-delay) cg-gap)))
      (setq cg-groups (cons (cons cg-delay cg-jobs) cg-groups))))
  cg-groups)

(defun c3d-r9g-hit (cg-groups cg-dir cg-drive cg-gap / cg-group cg-delay cg-delta cg-hit)
  (while (and cg-groups (not cg-hit))
    (setq cg-group (car cg-groups) cg-groups (cdr cg-groups) cg-delay (car cg-group))
    (if (or (= cg-delay 0.0) (> cg-drive cg-delay))
      (setq cg-delta (c3d-vscale cg-dir (- cg-drive cg-delay))
            cg-hit (c3d-r7-hit (cdr cg-group) cg-delta cg-gap))))
  (if cg-hit (list cg-hit cg-delta)))

;;; Bisect in driver distance. Preserve the offending pair AND its own
;;; delayed displacement at the failing upper bracket for the WCS marker.
(defun c3d-r9g-stop (cg-groups cg-dir cg-high cg-gap cg-start /
    cg-count cg-state cg-low cg-mid cg-hit cg-next cg-n cg-bracket)
  (setq cg-count 0 cg-state "STOP" cg-low 0.0 cg-n 0
        cg-hit (c3d-r9g-hit cg-groups cg-dir cg-high cg-gap))
  (foreach cg-next cg-groups (setq cg-count (+ cg-count (length (cdr cg-next)))))
  (cond
    ((null cg-hit) (setq cg-state "BLOCKED"))
    ((setq cg-next (c3d-r9g-hit cg-groups cg-dir 0.0 cg-gap)) (setq cg-high 0.0 cg-hit cg-next)))
  (while (and (equal cg-state "STOP") (> (- cg-high cg-low) 0.001))
    (cond
      ((or (>= cg-n 24) (> (* (1+ cg-n) cg-count) 8192)
           (and cg-start (> (c3d-g6af-elapsed cg-start) 150.0))) (setq cg-state "BLOCKED"))
      ((and cg-start (= (rem cg-n 4) 0) (not (c3d-jm-permit))) (setq cg-state "INPUT_CHANGED"))
      (T
        (setq cg-mid (* 0.5 (+ cg-high cg-low)) cg-n (1+ cg-n)
              cg-next (c3d-r9g-hit cg-groups cg-dir cg-mid cg-gap))
        (if cg-next (setq cg-high cg-mid cg-hit cg-next) (setq cg-low cg-mid)))))
  (if (equal cg-state "STOP")
    (setq cg-bracket (list (cons 'STATUS (if (> cg-low 1.0e-7) "CLIPPED" "AT_LIMIT"))
      '(METHOD . "SWEPT_AABB") (cons 'SAFE cg-low) (cons 'BLOCKED cg-high)
      (cons 'WIDTH (- cg-high cg-low)) '(TOLERANCE . 0.001) (cons 'ITERATIONS cg-n)
      (cons 'PAIR (caddr (car cg-hit)))
      (cons 'REGION (c3d-r7-region (car cg-hit) (cadr cg-hit) cg-gap))))
    (setq cg-low 0.0))
  (list cg-state cg-low cg-bracket))

(defun c3d-r9-solve (cg-slides cg-walls cg-dir cg-len cg-gap cg-limits cg-live /
    cg-start cg-status cg-drive cg-entries cg-delay cg-limit cg-left cg-groups cg-stop cg-bracket cg-dist)
  (setq cg-start (if cg-live (getvar "MILLISECS")) cg-drive 0.0)
  (if (not (c3d-r9g-valid cg-slides cg-walls cg-dir cg-len cg-gap cg-limits))
    (progn
      (setq cg-status "BLOCKED")
      (if (and (c3d-d6-list-p cg-slides) (<= 1 (length cg-slides) 16))
        (setq cg-entries (cons 0.0 (mapcar '(lambda (cg-s) nil) (cdr cg-slides))))))
    (progn
      (setq cg-dir (mapcar 'float cg-dir)
            cg-entries (c3d-r9g-entries cg-slides cg-dir cg-len cg-gap)
            cg-status "FREE" cg-drive cg-len cg-left cg-limits)
      (foreach cg-delay (cdr cg-entries)
        (if cg-delay
          (cond ((< cg-delay cg-len) (setq cg-status "PUSH"))
                ((equal cg-status "FREE") (setq cg-status "CONTACT")))))
      (foreach cg-delay cg-entries
        (setq cg-limit (car cg-left) cg-left (cdr cg-left))
        (if (and cg-delay cg-limit (<= (+ cg-delay cg-limit) cg-drive))
          (setq cg-drive (+ cg-delay cg-limit) cg-status "LIMIT")))
      (if (setq cg-groups (c3d-r9g-groups cg-slides cg-walls cg-dir cg-drive cg-gap cg-entries))
        (setq cg-stop (c3d-r9g-stop cg-groups cg-dir cg-drive cg-gap cg-start)
              cg-status (car cg-stop) cg-drive (cadr cg-stop) cg-bracket (caddr cg-stop)))))
  (if (and cg-start (not (equal cg-status "INPUT_CHANGED")) (> (c3d-g6af-elapsed cg-start) 150.0))
    (setq cg-status "BLOCKED" cg-drive 0.0 cg-bracket nil))
  ;; (delay + limit) - delay can round just above a fractional stop.
  ;; Cap each residual before the caller verifies the reconstructed poses.
  (setq cg-dist (if (= cg-drive 0.0)
    (mapcar '(lambda (cg-d) 0.0) cg-entries)
    (mapcar '(lambda (cg-d cg-max)
      (if cg-d (min (if cg-max cg-max cg-drive) (max 0.0 (- cg-drive cg-d))) 0.0))
      cg-entries cg-limits)))
  (list (cons 'STATUS cg-status) (cons 'DRIVE cg-drive) (cons 'DISTANCES cg-dist)
        (cons 'ENTRIES cg-entries) (cons 'BISECTION cg-bracket)))
