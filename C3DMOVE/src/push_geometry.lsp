;;; Two independent parallel translations. Units are drawing distances, always
;;; measured from the last acknowledged frame. A slide is (raw padded path).
;;; Only the scan's uninflated WCS boxes establish a possible face contact.
(defun c3d-r8-entry (pe-a pe-b pe-dir pe-length / pe-times pe-time pe-box pe-overlap pe-n pe-x)
  ;; Last entering plane of a swept point against the Minkowski difference.
  ;; A parallel, receding, or grazing plane never starts a push.
  (setq pe-times (mapcar
    '(lambda (a0 a1 b0 b1 v)
      (cond ((<= a1 b0) (if (> v 1.0e-10) (/ (- b0 a1) v) -1.0))
            ((<= b1 a0) (if (< v -1.0e-10) (/ (- b1 a0) v) -1.0))
            (T nil)))
    (car pe-a) (cadr pe-a) (car pe-b) (cadr pe-b) pe-dir))
  (foreach pe-x pe-times
    (if (and pe-x (or (null pe-time) (> pe-x pe-time))) (setq pe-time pe-x)))
  (if (and pe-time (not (member -1.0 pe-times)) (<= pe-time pe-length))
    (progn
      (setq pe-box (c3d-d6-shift pe-a (c3d-vscale pe-dir pe-time))
            pe-overlap (mapcar '- (mapcar 'min (cadr pe-box) (cadr pe-b))
                                  (mapcar 'max (car pe-box) (car pe-b)))
            pe-n 0)
      (foreach pe-x pe-overlap (if (> pe-x 1.0e-7) (setq pe-n (1+ pe-n))))
      (if (and (= pe-n 2) (equal (apply 'min pe-overlap) 0.0 1.0e-8)) pe-time))))

;;; A common separating axis with unchanged order is sufficient throughout
;;; approach, co-travel or withdrawal. Equality permits a shared face only.
;;; No penetration tolerance: even tiny overlaps must be corrected or held.
(defun c3d-r8-separated (ps-a ps-b ps-c ps-d)
  (or (member T (mapcar '(lambda (a b c d) (and (<= a b) (<= c d)))
        (cadr ps-a) (car ps-b) (cadr ps-c) (car ps-d)))
      (member T (mapcar '(lambda (a b c d) (and (<= a b) (<= c d)))
        (cadr ps-b) (car ps-a) (cadr ps-d) (car ps-c)))))

(defun c3d-r8-jobs (pj-slide pj-walls pj-dir pj-distance pj-gap / pj-envelope pj-wall pj-box pj-out)
  (if (> pj-distance 0.0)
    (progn
      (setq pj-envelope (c3d-r7-envelope (cadr pj-slide) (c3d-vscale pj-dir pj-distance)))
      (foreach pj-wall pj-walls
        (setq pj-box (c3d-get 'BOX pj-wall))
        (if (<= (c3d-d6-gap pj-envelope pj-box) pj-gap)
          (setq pj-out (cons (list (cadr pj-slide) pj-box
            (list (caddr pj-slide) (c3d-get 'PATH pj-wall))) pj-out))))))
  pj-out)

;;; Return the offending job and its own displacement. The follower is at
;;; rest for the first ENTRY units and moves only through the residual.
(defun c3d-r8-hit (ph-ja ph-jb ph-dir ph-len ph-entry ph-gap / ph-delta ph-hit)
  (setq ph-delta (c3d-vscale ph-dir ph-len))
  (cond
    ((setq ph-hit (c3d-r7-hit ph-ja ph-delta ph-gap)) (list ph-hit ph-delta))
    ((and ph-jb (> ph-len ph-entry)
          (setq ph-delta (c3d-vscale ph-dir (- ph-len ph-entry))
                ph-hit (c3d-r7-hit ph-jb ph-delta ph-gap)))
      (list ph-hit ph-delta))))

(defun c3d-r8-solve (ps-a ps-b ps-walls ps-dir ps-len ps-gap ps-limit ps-live /
    ps-entry ps-status ps-low ps-high ps-mid ps-n ps-ja ps-jb ps-hit ps-next ps-start ps-bracket)
  (setq ps-start (if ps-live (getvar "MILLISECS"))
        ps-entry (if (= ps-gap 0.0) (c3d-r8-entry (car ps-a) (car ps-b) ps-dir ps-len))
        ps-low 0.0 ps-high ps-len ps-n 0)
  (cond
    ((not (c3d-r8-separated (car ps-a) (car ps-b) (car ps-a) (car ps-b)))
      (setq ps-status "BLOCKED" ps-high 0.0))
    ((and ps-entry ps-limit (>= ps-len (+ ps-entry ps-limit)))
      (setq ps-status "LIMIT" ps-high (+ ps-entry ps-limit)))
    (ps-entry (setq ps-status (if (> ps-len ps-entry) "PUSH" "CONTACT")))
    (T (setq ps-status "FREE")))
  ;; Positive clearance makes the other slider a stationary obstacle.
  (setq ps-ja (c3d-r8-jobs ps-a
          (if (> ps-gap 0.0)
            (cons (list (cons 'BOX (cadr ps-b)) (cons 'PATH (caddr ps-b))) ps-walls) ps-walls)
          ps-dir ps-high ps-gap)
        ps-jb (if ps-entry (c3d-r8-jobs ps-b ps-walls ps-dir (- ps-high ps-entry) ps-gap))
        ps-hit (c3d-r8-hit ps-ja ps-jb ps-dir ps-high ps-entry ps-gap))
  (if ps-hit
    (progn
      (setq ps-status "STOP")
      (if (c3d-r8-hit ps-ja ps-jb ps-dir 0.0 ps-entry ps-gap) (setq ps-high 0.0))
      (while (and (equal ps-status "STOP") (> (- ps-high ps-low) 0.001))
        (cond
          ((or (>= ps-n 24) (> (* (1+ ps-n) (+ (length ps-ja) (length ps-jb))) 8192)
               (and ps-live (> (c3d-g6af-elapsed ps-start) 150.0)))
            (setq ps-status "BLOCKED"))
          ((and ps-live (= (rem ps-n 4) 0) (not (c3d-jm-permit))) (setq ps-status "INPUT_CHANGED"))
          (T
            (setq ps-mid (* 0.5 (+ ps-high ps-low)) ps-n (1+ ps-n)
                  ps-next (c3d-r8-hit ps-ja ps-jb ps-dir ps-mid ps-entry ps-gap))
            (if ps-next (setq ps-high ps-mid ps-hit ps-next) (setq ps-low ps-mid)))))
      (if (equal ps-status "STOP")
        (setq ps-bracket (list
                (cons 'STATUS (if (> ps-low 1.0e-7) "CLIPPED" "AT_LIMIT"))
                '(METHOD . "SWEPT_AABB") (cons 'SAFE ps-low) (cons 'BLOCKED ps-high)
                (cons 'WIDTH (- ps-high ps-low)) '(TOLERANCE . 0.001) (cons 'ITERATIONS ps-n)
                (cons 'PAIR (caddr (car ps-hit)))
                (cons 'REGION (c3d-r7-region (car ps-hit) (cadr ps-hit) ps-gap))))
        (setq ps-low 0.0)))
    (setq ps-low ps-high))
  (if (and ps-live (> (c3d-g6af-elapsed ps-start) 150.0) (not (equal ps-status "INPUT_CHANGED")))
    (setq ps-status "BLOCKED" ps-low 0.0 ps-bracket nil))
  (list (cons 'STATUS ps-status) (cons 'DRIVE ps-low)
        (cons 'FOLLOW (if ps-entry (max 0.0 (- ps-low ps-entry)) 0.0))
        (cons 'ENTRY ps-entry) (cons 'BISECTION ps-bracket)))
