;;; Two certified sliders, each (raw-box padded-box path ramp). A ramp is
;;; ("RAMP" outward-unit-normal plane-point). A plain box has a nil ramp.
;;; The normal points from driver A to follower B regardless of their axes.
(defun c3d-r10g-unit (wg-v)
  (and (c3d-d6-vector-p wg-v) (equal (c3d-d6-dot wg-v wg-v) 1.0 1.0e-10)))

(defun c3d-r10g-ramp (wg-r / wg-n wg-k)
  (and (c3d-d6-list-p wg-r) (= (length wg-r) 3)
       (member (car wg-r) '("RAMP" RAMP)) (c3d-r10g-unit (setq wg-n (cadr wg-r)))
       (c3d-d6-vector-p (caddr wg-r))
       (setq wg-k (mapcar 'abs wg-n))
       (= 0.0 (apply 'min wg-k))
       (vl-every '(lambda (wg-x) (or (= wg-x 0.0) (> wg-x 1.0e-9))) wg-k)
       (= 1 (apply '+ (mapcar '(lambda (wg-x) (if (= wg-x 0.0) 1 0)) wg-k)))))

(defun c3d-r10-normal (wg-a wg-b / wg-ra wg-rb wg-na wg-nb)
  (if (and (c3d-d6-list-p wg-a) (c3d-d6-list-p wg-b)
           (= 4 (length wg-a) (length wg-b))
           (or (null (setq wg-ra (nth 3 wg-a))) (c3d-r10g-ramp wg-ra))
           (or (null (setq wg-rb (nth 3 wg-b))) (c3d-r10g-ramp wg-rb))
           (or wg-ra wg-rb))
    (progn
      (setq wg-na (cadr wg-ra) wg-nb (if wg-rb (c3d-d6-scale (cadr wg-rb) -1.0)))
      (if (or (null wg-na) (null wg-nb) (equal wg-na wg-nb 1.0e-12))
        (if wg-na wg-na wg-nb)))))

;;; Use the two nonzero coordinates U,V of the normal for the profile and
;;; the remaining coordinate Z for extrusion. A face is represented by its
;;; plane point, U interval, Z interval, and slope coefficient nU/nV.
(defun c3d-r10g-face (wg-s wg-out wg-u wg-v wg-z /
    wg-box wg-lo wg-hi wg-r wg-p wg-k wg-l wg-h wg-x wg-y)
  (if (and (c3d-d6-box-p (setq wg-box (car wg-s)))
           (vl-every '< (setq wg-lo (car wg-box)) (setq wg-hi (cadr wg-box))))
    (progn
      (if (setq wg-r (nth 3 wg-s))
        (progn
          (setq wg-p (caddr wg-r) wg-k (/ (float (nth wg-u (cadr wg-r))) (nth wg-v (cadr wg-r)))
                wg-x (+ (nth wg-u wg-p) (/ (- (nth wg-v wg-p) (nth wg-v wg-lo)) wg-k))
                wg-y (+ (nth wg-u wg-p) (/ (- (nth wg-v wg-p) (nth wg-v wg-hi)) wg-k))
                wg-l (max (nth wg-u wg-lo) (min wg-x wg-y))
                wg-h (min (nth wg-u wg-hi) (max wg-x wg-y))))
        ;; The support edge of a box projects to a point in the profile.
        (setq wg-p (mapcar '(lambda (wg-i wg-j wg-n) (if (> wg-n 0.0) wg-j wg-i))
                           wg-lo wg-hi wg-out)
              wg-l (nth wg-u wg-p) wg-h wg-l))
      (if (or (null wg-r) (> (- wg-h wg-l) 1.0e-7))
        (list wg-p wg-l wg-h (nth wg-z wg-lo) (nth wg-z wg-hi) wg-k)))))

(defun c3d-r10g-geometry (wg-a wg-b / wg-n wg-z wg-u wg-v wg-tmp wg-fa wg-fb wg-d wg-slope wg-diff wg-k)
  (if (setq wg-n (c3d-r10-normal wg-a wg-b))
    (progn
      (cond ((= (car wg-n) 0.0) (setq wg-z 0 wg-u 1 wg-v 2))
            ((= (cadr wg-n) 0.0) (setq wg-z 1 wg-u 0 wg-v 2))
            (T (setq wg-z 2 wg-u 0 wg-v 1)))
      (if (> (abs (nth wg-u wg-n)) (abs (nth wg-v wg-n)))
        (setq wg-tmp wg-v wg-v wg-u wg-u wg-tmp))
      (if (and (setq wg-fa (c3d-r10g-face wg-a wg-n wg-u wg-v wg-z))
               (setq wg-fb (c3d-r10g-face wg-b (c3d-d6-scale wg-n -1.0) wg-u wg-v wg-z)))
        (progn
          ;; Subtract plane points first, keeping large shared WCS offsets
          ;; out of the dot product. For nearly opposite normals minimize B's
          ;; projection over its actual clipped face instead of its anchor.
          (setq wg-diff (c3d-v- (car wg-fb) (car wg-fa))
                wg-k (/ (float (nth wg-u wg-n)) (nth wg-v wg-n))
                wg-d (* (nth wg-v wg-n) (+ (nth wg-v wg-diff) (* wg-k (nth wg-u wg-diff)))))
          (if (and (nth 5 wg-fa) (nth 5 wg-fb))
            (setq wg-slope (* (nth wg-v wg-n) (- (nth 5 wg-fa) (nth 5 wg-fb)))
                  wg-d (+ wg-d (* wg-slope
                    (- (if (< wg-slope 0.0) (caddr wg-fb) (cadr wg-fb)) (nth wg-u (car wg-fb)))))))
          (if (c3d-d6-number-p wg-d) (list wg-n wg-d wg-u wg-z wg-fa wg-fb)))))))

(defun c3d-r10-offset (wg-a wg-b)
  (cadr (c3d-r10g-geometry wg-a wg-b)))

;;; Equality is allowed only at zero clearance. The caller rechecks the
;;; actual rounded poses before displaying a frame and again at commit.
(defun c3d-r10-safe (wg-a wg-b wg-gap / wg-d)
  (and (c3d-d6-number-p wg-gap) (>= wg-gap 0.0) (setq wg-d (c3d-r10-offset wg-a wg-b))
       (if (= wg-gap 0.0) (>= wg-d 0.0) (> wg-d wg-gap))))

;;; At contact A's interval has already moved by shift. Over the push its
;;; relative velocity is dir - ratio*axis. Both facing inequalities must
;;; remain strict, including when one interval is a box support edge.
(defun c3d-r10g-room (wg-al wg-ah wg-bl wg-bh wg-shift wg-speed / wg-r wg-l)
  (setq wg-r (- wg-bh wg-al wg-shift 1.0e-7)
        wg-l (- (+ wg-ah wg-shift) wg-bl 1.0e-7))
  (cond ((or (<= wg-r 0.0) (<= wg-l 0.0)) -1.0)
        ((> wg-speed 0.0) (/ wg-r wg-speed))
        ((< wg-speed 0.0) (/ wg-l (- wg-speed)))))

(defun c3d-r10g-span (wg-geo wg-dir wg-axis wg-entry wg-ratio /
                     wg-u wg-z wg-a wg-b wg-rel wg-p wg-q)
  (setq wg-u (nth 2 wg-geo) wg-z (nth 3 wg-geo) wg-a (nth 4 wg-geo) wg-b (nth 5 wg-geo)
        wg-rel (c3d-v- wg-dir (c3d-vscale wg-axis wg-ratio))
        wg-p (c3d-r10g-room (cadr wg-a) (caddr wg-a) (cadr wg-b) (caddr wg-b)
               (* wg-entry (nth wg-u wg-dir)) (nth wg-u wg-rel))
        wg-q (c3d-r10g-room (nth 3 wg-a) (nth 4 wg-a) (nth 3 wg-b) (nth 4 wg-b)
               (* wg-entry (nth wg-z wg-dir)) (nth wg-z wg-rel)))
  (cond ((and wg-p wg-q) (min wg-p wg-q)) (wg-p) (wg-q)))

(defun c3d-r10g-follow (wg-drive wg-entry wg-ratio wg-max / wg-d)
  (setq wg-d (if (and wg-entry (> wg-drive wg-entry)) (* (- wg-drive wg-entry) wg-ratio) 0.0))
  (if wg-max (min wg-d wg-max) wg-d))

;;; External walls use padded swept boxes. A requested positive clearance
;;; between the sliders is tested on the support planes, because the two
;;; world boxes may overlap even at the starting pose.
(defun c3d-r10g-hit (wg-jobs wg-x / wg-dir wg-gap wg-delta wg-hit wg-plane wg-d)
  (setq wg-dir (nth 0 wg-jobs) wg-gap (nth 1 wg-jobs) wg-delta (c3d-vscale wg-dir wg-x)
        wg-plane (nth 2 wg-jobs))
  (cond
    ((and wg-plane (<= (- (car wg-plane) (* wg-x (cadr wg-plane))) wg-gap))
      (list (caddr wg-plane) wg-delta (nth 3 wg-plane)))
    ((setq wg-hit (c3d-r7-hit (nth 3 wg-jobs) wg-delta wg-gap)) (list wg-hit wg-delta))
    ((and (nth 4 wg-jobs)
          (> (setq wg-d (c3d-r10g-follow wg-x (nth 6 wg-jobs) (nth 7 wg-jobs) (nth 8 wg-jobs))) 0.0)
          (setq wg-delta (c3d-vscale (nth 5 wg-jobs) wg-d)
                wg-hit (c3d-r7-hit (nth 4 wg-jobs) wg-delta wg-gap)))
      (list wg-hit wg-delta))))

;;; Project A onto B along n. Center the warning on the overlapping part
;;; of the profile and span the actual normal gap over the common extrusion.
(defun c3d-r10g-region (wg-geo wg-delta /
    wg-n wg-d wg-u wg-v wg-z wg-fa wg-fb wg-shift wg-lo wg-hi wg-zlo wg-zhi wg-x wg-y wg-point)
  (setq wg-n (car wg-geo) wg-d (- (cadr wg-geo) (c3d-d6-dot wg-n wg-delta))
        wg-u (nth 2 wg-geo) wg-z (nth 3 wg-geo) wg-v (- 3 wg-u wg-z)
        wg-fa (nth 4 wg-geo) wg-fb (nth 5 wg-geo)
        wg-shift (+ (nth wg-u wg-delta) (* wg-d (nth wg-u wg-n)))
        wg-lo (max (+ (cadr wg-fa) wg-shift) (cadr wg-fb))
        wg-hi (min (+ (caddr wg-fa) wg-shift) (caddr wg-fb))
        wg-zlo (max (+ (nth 3 wg-fa) (nth wg-z wg-delta)) (nth 3 wg-fb))
        wg-zhi (min (+ (nth 4 wg-fa) (nth wg-z wg-delta)) (nth 4 wg-fb)))
  (if (and (<= wg-lo wg-hi) (< wg-zlo wg-zhi))
    (progn
      (setq wg-x (* 0.5 (+ wg-lo wg-hi))
            wg-y (- (nth wg-v (car wg-fb))
                    (* (- wg-x (nth wg-u (car wg-fb))) (/ (nth wg-u wg-n) (nth wg-v wg-n))))
            wg-point (mapcar '(lambda (wg-i)
              (cond ((= wg-i wg-u) wg-x) ((= wg-i wg-v) wg-y) (T wg-zlo))) '(0 1 2)))
      (list (cons 'BOX (c3d-d6-enclose (list wg-point
        (mapcar '(lambda (wg-i wg-p wg-c) (if (= wg-i wg-z) wg-zhi (- wg-p (* wg-c wg-d))))
                '(0 1 2) wg-point wg-n)))) '(KIND . "GAP")))))

(defun c3d-r10g-stop (wg-jobs wg-high wg-hit wg-start /
    wg-status wg-low wg-mid wg-step wg-count wg-next wg-bracket wg-region)
  (setq wg-status "STOP" wg-low 0.0 wg-step 0
        wg-count (+ (length (nth 3 wg-jobs)) (length (nth 4 wg-jobs)) (if (nth 2 wg-jobs) 1 0)))
  (if (setq wg-next (c3d-r10g-hit wg-jobs 0.0)) (setq wg-high 0.0 wg-hit wg-next))
  (while (and (equal wg-status "STOP") (> (- wg-high wg-low) 0.001))
    (cond
      ((or (>= wg-step 24) (> (* (1+ wg-step) wg-count) 8192)
           (and wg-start (> (c3d-g6af-elapsed wg-start) 150.0))) (setq wg-status "BLOCKED"))
      ((and wg-start (= (rem wg-step 4) 0) (not (c3d-jm-permit))) (setq wg-status "INPUT_CHANGED"))
      (T
        (setq wg-mid (* 0.5 (+ wg-low wg-high)) wg-step (1+ wg-step)
              wg-next (c3d-r10g-hit wg-jobs wg-mid))
        (if wg-next (setq wg-high wg-mid wg-hit wg-next) (setq wg-low wg-mid)))))
  (if (equal wg-status "STOP")
    (setq wg-region (if (caddr wg-hit) (c3d-r10g-region (caddr wg-hit) (cadr wg-hit)))
          wg-bracket (list (cons 'STATUS (if (> wg-low 1.0e-7) "CLIPPED" "AT_LIMIT"))
      (cons 'METHOD (if (caddr wg-hit) "SUPPORT_PLANE" "SWEPT_AABB"))
      (cons 'SAFE wg-low) (cons 'BLOCKED wg-high)
      (cons 'WIDTH (- wg-high wg-low)) '(TOLERANCE . 0.001) (cons 'ITERATIONS wg-step)
      (cons 'PAIR (caddr (car wg-hit)))
      (cons 'REGION (if wg-region wg-region
        (c3d-r7-region (car wg-hit) (cadr wg-hit) (cadr wg-jobs))))))
    (setq wg-low 0.0))
  (list wg-status wg-low wg-bracket))

(defun c3d-r10g-valid (wg-a wg-b wg-walls wg-dir wg-axis wg-gap wg-len wg-maxa wg-maxb)
  (and (c3d-r10g-unit wg-dir) (c3d-r10g-unit wg-axis)
       (< (abs (c3d-d6-dot wg-dir wg-axis)) 0.9999999999)
       (c3d-d6-number-p wg-gap) (>= wg-gap 0.0) (c3d-d6-number-p wg-len) (>= wg-len 0.0)
       (vl-every '(lambda (wg-m) (or (null wg-m) (and (c3d-d6-number-p wg-m) (>= wg-m 0.0))))
         (list wg-maxa wg-maxb))
       (vl-every '(lambda (wg-s)
          (and (c3d-d6-box-p (cadr wg-s)) (c3d-alert-path-p (caddr wg-s))
               (vl-every '<= (caadr wg-s) (caar wg-s))
               (vl-every '<= (cadar wg-s) (cadadr wg-s)))) (list wg-a wg-b))
       (not (equal (caddr wg-a) (caddr wg-b)))
       (c3d-d6-list-p wg-walls) (<= (length wg-walls) 254)
       (vl-every '(lambda (wg-w)
         (and (c3d-d6-box-p (c3d-get 'BOX wg-w)) (c3d-alert-path-p (c3d-get 'PATH wg-w))
              (not (member (c3d-get 'PATH wg-w) (list (caddr wg-a) (caddr wg-b)))))) wg-walls)))

(defun c3d-r10-solve (wg-a wg-b wg-walls wg-dir wg-axis wg-gap wg-len wg-maxa wg-maxb wg-live /
    wg-start wg-geo wg-n wg-d wg-na wg-nb wg-ratio wg-entry wg-room wg-status wg-high
    wg-cap wg-face wg-plane wg-jobs wg-hit wg-stop wg-bracket wg-follow)
  (setq wg-start (if wg-live (getvar "MILLISECS")) wg-high 0.0 wg-ratio 0.0 wg-status "BLOCKED")
  (if (and (setq wg-geo (c3d-r10g-geometry wg-a wg-b)) (>= (setq wg-d (cadr wg-geo)) 0.0)
           (c3d-r10g-valid wg-a wg-b wg-walls wg-dir wg-axis wg-gap wg-len wg-maxa wg-maxb))
    (progn
      (setq wg-n (car wg-geo) wg-na (c3d-d6-dot wg-n wg-dir) wg-nb (c3d-d6-dot wg-n wg-axis)
            wg-high (if wg-maxa (min wg-maxa wg-len) wg-len)
            wg-status (if (and wg-maxa (<= wg-maxa wg-len)) "LIMIT" "FREE"))
      (cond
        ((> wg-gap 0.0)
          ;; The minimum over a retracting segment is at its start.
          (setq wg-plane (list wg-d (max 0.0 wg-na)
            (list (cadr wg-a) (cadr wg-b) (list (caddr wg-a) (caddr wg-b))) wg-geo)))
        ;; A separating translation is free even after leaving the slope.
        ((<= wg-na 0.0) nil)
        ((or (<= wg-na 1.0e-10) (<= wg-nb 1.0e-10)) (setq wg-status "BLOCKED"))
        (T
          (setq wg-ratio (/ wg-na wg-nb))
          (if (<= (/ wg-d wg-na) wg-high)
            (progn
              (setq wg-entry (/ wg-d wg-na)
                    wg-high (if (equal wg-entry wg-high 1.0e-10) wg-entry wg-high)
                    wg-room (c3d-r10g-span wg-geo wg-dir wg-axis wg-entry wg-ratio))
              (cond
                ((and wg-room (< wg-room 0.0)) (setq wg-status "BLOCKED"))
                (T
                  (if (and wg-maxb (<= (setq wg-cap (+ wg-entry (/ wg-maxb wg-ratio))) wg-high))
                    (setq wg-high wg-cap wg-status "LIMIT"))
                  (if (and wg-room (<= (+ wg-entry wg-room) wg-high))
                    (setq wg-high (+ wg-entry wg-room) wg-status "LIMIT" wg-face T))
                  (if (not (equal wg-status "LIMIT"))
                    (setq wg-status (if (= wg-high wg-entry) "CONTACT" "PUSH")))))))))
      (if (equal wg-status "BLOCKED")
        (setq wg-high 0.0)
        (progn
          (setq wg-follow (c3d-r10g-follow wg-high wg-entry wg-ratio wg-maxb)
                wg-jobs (list wg-dir wg-gap wg-plane
                  (c3d-r8-jobs wg-a wg-walls wg-dir wg-high wg-gap)
                  (c3d-r8-jobs wg-b wg-walls wg-axis wg-follow wg-gap)
                  wg-axis wg-entry wg-ratio wg-maxb))
          (if (setq wg-hit (c3d-r10g-hit wg-jobs wg-high))
            (setq wg-stop (c3d-r10g-stop wg-jobs wg-high wg-hit wg-start)
                  wg-status (car wg-stop) wg-high (cadr wg-stop) wg-bracket (caddr wg-stop)
                  wg-face nil))))))
  (if (and wg-start (not (equal wg-status "INPUT_CHANGED")) (> (c3d-g6af-elapsed wg-start) 150.0))
    (setq wg-status "BLOCKED" wg-high 0.0 wg-bracket nil wg-face nil))
  (list (cons 'STATUS wg-status) (cons 'DRIVE wg-high)
        (cons 'FOLLOW (if (> wg-high 0.0) (c3d-r10g-follow wg-high wg-entry wg-ratio wg-maxb) 0.0))
        (cons 'ENTRY wg-entry) (cons 'RATIO wg-ratio) (cons 'BISECTION wg-bracket)
        (cons 'FACE-LIMIT wg-face)))
