;;; R11. All moving solids use the same independently captured WORLD frames.
;;; Keep instance identities in model order, except the current driver first.
(defun c3d-r11-group ()
  (cond ((and (boundp '*r11-relay*) *r11-relay*) *r11-relay*)
        ((and (boundp '*r9-chain*) *r9-chain*) *r9-chain*)))

(defun c3d-r11-distinct (rl-model rl-poses / rl-joints rl-axis)
  (setq rl-joints (c3d-get 'JOINTS rl-model))
  (and (<= 3 (length rl-joints) 16)
       (= (length (c3d-get 'PARTS rl-model)) (length rl-joints))
       (not (c3d-get 'FIXED rl-model))
       (vl-every '(lambda (rl-r) (equal (c3d-get 'TYPE rl-r) "LIMIT"))
                 (c3d-get 'RELATIONS rl-model))
       (vl-every '(lambda (rl-j)
         (and (equal "SLIDER" (c3d-get 'TYPE rl-j))
              (member "WORLD" (list (c3d-get 'A rl-j) (c3d-get 'B rl-j))))) rl-joints)
       (setq rl-axis (c3d-if-axis (car rl-joints) rl-poses))
       (vl-some '(lambda (rl-j)
           (< (abs (c3d-vdot rl-axis (c3d-if-axis rl-j rl-poses))) 0.9999999999))
         (cdr rl-joints))))

(defun c3d-r11-config (rl-model rl-poses rl-driver /
    rl-ids rl-id rl-body rl-owners rl-ordered rl-first rl-walls rl-ok rl-ramps)
  (setq rl-ids (mapcar 'car (c3d-get 'PARTS rl-model))
        rl-ok (and (member rl-driver rl-ids) (c3d-r11-distinct rl-model rl-poses)))
  (foreach rl-id rl-ids
    (if (and rl-ok
             (setq rl-body (c3d-r10-axis-body rl-id rl-model rl-poses T))
             (not (member (c3d-get 'OWNER rl-body) rl-owners))
             (or (null (c3d-get 'RAMP rl-body))
                 (c3d-r10g-ramp (c3d-get 'RAMP rl-body))))
      (progn
        (setq rl-owners (cons (c3d-get 'OWNER rl-body) rl-owners))
        (if (c3d-get 'RAMP rl-body) (setq rl-ramps T))
        (if (equal rl-driver rl-id) (setq rl-first rl-body)
          (setq rl-ordered (cons rl-body rl-ordered))))
      (setq rl-ok nil)))
  (foreach rl-body *ci-bodies*
    (if (not (c3d-r9-id rl-body)) (setq rl-walls (cons rl-body rl-walls))))
  (if (and rl-ok rl-first rl-ramps (= (length *ci-bodies*) (+ (length rl-ids) (length rl-walls))))
    (list (cons rl-first (reverse rl-ordered)) (reverse rl-walls))))

(defun c3d-r11-start (/ rl-state rl-model rl-poses rl-driver rl-ids)
  (setq *r11-relay* nil *r10-wedge* nil *r9-chain* nil *r8-pair* nil *r8-detail* nil
        rl-state (c3d-get 'LAST *sm-g6-state*) rl-model (c3d-get 'MODEL rl-state)
        rl-poses (c3d-get 'POSES rl-state) rl-driver (c3d-get 'PART *c3d-ik-request*))
  (cond
    ((not (and (equal *ci-mode* "On") (c3d-r8-enabled-p) (c3d-r11-distinct rl-model rl-poses)))
      (c3d-r10-start))
    ((setq *r11-relay* (c3d-r11-config rl-model rl-poses rl-driver))
      (setq rl-ids (mapcar 'c3d-r9-id (car *r11-relay*))
            *r8-detail* (list '(STATUS . "READY") '(TYPE . "RELAY")
                         (cons 'DRIVER rl-driver) (cons 'PARTS rl-ids)))
      (princ (if (> *ci-margin* 0.0)
        "\n[C3DPUSH] 최소 간격을 유지하고 선택한 부품만 움직입니다."
        (strcat "\n[C3DPUSH] RELAY READY / 슬라이더 " (itoa (length rl-ids))
                "개 / 구동 " rl-driver " / 경사면 접촉 순서대로 밀고 후퇴하면 분리됩니다.")))
      *r11-relay*)
    (T
      (setq *r8-detail* '((STATUS . "UNSUPPORTED")))
      (princ "\n[C3DPUSH] 연쇄 운동에 필요한 경사면과 이동축을 확인할 수 없어 일반 간섭 검사를 유지합니다.")
      nil)))

;;; The R7 padding term varies by <= 1e-12 per unit of translation.
;;; Travel is capped at 1e6 units by c3d-r11-valid-step.
(defun c3d-r11-slide (rl-body rl-poses / rl-row)
  (setq rl-row (c3d-r10-slide rl-body rl-poses '(0.0 0.0 0.0)))
  (list (car rl-row) (c3d-d6-expand (cadr rl-row) 1.0e-6) (caddr rl-row) (nth 3 rl-row)))

(defun c3d-r11-limits (rl-body / rl-axis)
  (setq rl-axis (c3d-get 'AXIS rl-body))
  (list (c3d-r8-limit rl-body rl-axis *c3d-pv-last*)
        (c3d-r8-limit rl-body (c3d-vscale rl-axis -1.0) *c3d-pv-last*)))

;;; Each pair has at most one internal change in relative velocity. Both
;;; solids begin still. One starts, then the other joins. Segment endpoints
;;; suffice only after splitting at this second entry.
(defun c3d-r11-shift (rl-row rl-d / rl-raw rl-ramp)
  (setq rl-raw (c3d-d6-shift (car rl-row) rl-d) rl-ramp (nth 3 rl-row))
  (list rl-raw rl-raw (caddr rl-row)
    (if rl-ramp (list "RAMP" (cadr rl-ramp) (c3d-v+ (caddr rl-ramp) rl-d)))))

(defun c3d-r11-segment (rl-a rl-b rl-x rl-y rl-gap)
  (or (and (= rl-gap 0.0) (c3d-r8-separated (car rl-a) (car rl-b) (car rl-x) (car rl-y)))
      (and (c3d-r10-safe rl-a rl-b rl-gap) (c3d-r10-safe rl-x rl-y rl-gap))))

;;; One row holds key, start, end, swept envelope, translation and entry.
(defun c3d-r11-row (rl-body rl-from rl-to rl-entry / rl-start rl-end rl-delta)
  (setq rl-start (c3d-r10-at rl-body rl-from) rl-end (c3d-r10-at rl-body rl-to)
        rl-delta (c3d-v- (c3d-get 'POSITION (c3d-r8-pose rl-body rl-to))
                         (c3d-get 'POSITION (c3d-r8-pose rl-body rl-from))))
  (list (c3d-r9-key rl-body) rl-start rl-end
        (c3d-r7-envelope (car rl-start) rl-delta) rl-delta rl-entry))

(defun c3d-r11-pair (rl-i rl-j rl-clock rl-gap / rl-a rl-b rl-x rl-y rl-u rl-v rl-mid)
  (setq rl-a (cadr rl-i) rl-b (cadr rl-j) rl-x (caddr rl-i) rl-y (caddr rl-j)
        rl-u (nth 5 rl-i) rl-v (nth 5 rl-j))
  (cond
    ;; COMMIT rechecks only the approved endpoint. Every displayed segment
    ;; already passed this gate including external obstacles.
    ((not rl-clock) (c3d-r11-segment rl-x rl-y rl-x rl-y rl-gap))
    ((and rl-u rl-v (< rl-u rl-v rl-clock))
      (setq rl-mid (c3d-r11-shift rl-a
        (c3d-vscale (nth 4 rl-i) (/ (- rl-v rl-u) (- rl-clock rl-u)))))
      (and (c3d-r11-segment rl-a rl-b rl-mid rl-b rl-gap)
           (c3d-r11-segment rl-mid rl-b rl-x rl-y rl-gap)))
    ((and rl-u rl-v (< rl-v rl-u rl-clock))
      (c3d-r11-pair rl-j rl-i rl-clock rl-gap))
    (T (c3d-r11-segment rl-a rl-b rl-x rl-y rl-gap))))

;;; A wide gap needs no exemption. Only a specifically proven pair can
;;; use the inclined support check in place of the ordinary CI bound.
(defun c3d-r11-proof (rl-bodies rl-from rl-to rl-times rl-clock rl-gap /
    rl-rows rl-a rl-b rl-body rl-pass rl-ok)
  (setq rl-ok T)
  (foreach rl-body rl-bodies
    (setq rl-rows (cons (c3d-r11-row rl-body rl-from rl-to (car rl-times)) rl-rows)
          rl-times (cdr rl-times)))
  (while (and (cdr rl-rows) rl-ok)
    (setq rl-a (car rl-rows) rl-rows (cdr rl-rows))
    (foreach rl-b rl-rows
      (if (and rl-ok (<= (c3d-d6-gap (nth 3 rl-a) (nth 3 rl-b)) (+ 1.0e-7 rl-gap)))
        (if (c3d-r11-pair rl-a rl-b rl-clock rl-gap)
          (setq rl-pass (cons (list (car rl-a) (car rl-b)) rl-pass))
          (setq rl-ok nil)))))
  (if rl-ok (list T rl-pass)))

(defun c3d-r11-verify-pair (rl-a rl-b rl-margin rl-phase / rl-key)
  (and (boundp '*r11-verified*) *r11-verified*
       (equal rl-phase (car *r11-verified*)) (= rl-margin (cadr *r11-verified*))
       (c3d-get 'MOVING rl-a) (c3d-get 'MOVING rl-b)
       (setq rl-key (list (c3d-r9-key rl-a) (c3d-r9-key rl-b)))
       (or (member rl-key (caddr *r11-verified*))
           (member (reverse rl-key) (caddr *r11-verified*)))))

(defun c3d-r11-check (rl-from rl-to rl-phase / *r11-verified* rl-bodies rl-proof rl-check)
  (if (not (and (boundp '*r11-relay*) *r11-relay* (equal *ci-mode* "On")))
    (c3d-r10-check rl-from rl-to rl-phase)
    (progn
      (setq rl-bodies (car *r11-relay*))
      (cond
        ((equal rl-phase "COMMIT")
          (if (not (vl-every 'c3d-r10-current rl-bodies)) (c3d-d6c-fail "PUSH_SOURCE_CHANGED"))
          (setq rl-proof (c3d-r11-proof rl-bodies rl-from rl-to nil nil *ci-margin*)))
        ((and (equal rl-phase "PREVIEW") (boundp '*r11-proof*) *r11-proof*
              (equal rl-from (car *r11-proof*)) (equal rl-to (cadr *r11-proof*))
              (= *ci-margin* (caddr *r11-proof*)))
          (setq rl-proof (nth 3 *r11-proof*))))
      (if (not rl-proof) (c3d-d6c-fail "PUSH_FACE_ORDER_INVALID"))
      (setq *r11-verified* (list rl-phase *ci-margin* (cadr rl-proof))
            rl-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* rl-from rl-to rl-phase))
      (c3d-put 'RELAY-PAIRS (mapcar '(lambda (rl-pair) (mapcar 'caddr rl-pair)) (cadr rl-proof))
        (c3d-put 'SEPARATING-AXIS (mapcar '(lambda (rl-item) (c3d-get 'PATH rl-item)) rl-bodies)
          rl-check)))))

;;; A candidate can change only the signed LINEAR coordinates of these
;;; sliders. Never present a partially applied step, even for a wall hit.
(defun c3d-r11-valid-step (rl-step rl-axes rl-dir rl-len rl-limits /
    rl-dist rl-dirs rl-rates rl-times rl-order rl-drive rl-k rl-pos rl-prev rl-limit rl-ok)
  (setq rl-drive (c3d-get 'DRIVE rl-step) rl-dist (c3d-get 'DISTANCES rl-step)
        rl-dirs (c3d-get 'DIRECTIONS rl-step) rl-rates (c3d-get 'RATIOS rl-step)
        rl-times (c3d-get 'ENTRIES rl-step) rl-order (c3d-get 'ORDER rl-step)
        rl-k 0 rl-prev 0.0)
  (setq rl-ok
    (and (member (c3d-get 'STATUS rl-step) '("FREE" "CONTACT" "PUSH" "LIMIT" "STOP"))
         (c3d-d6-number-p rl-drive) (<= 0.0 rl-drive (+ rl-len 1.0e-9))
         (= (length rl-axes) (length rl-dirs) (length rl-dist) (length rl-times)
            (length rl-rates) (length rl-limits))
         (equal rl-dir (car rl-dirs) 1.0e-10) (= rl-drive (car rl-dist))
         (equal (car rl-rates) 1.0 1.0e-10) (equal (car rl-times) 0.0 1.0e-10)
         (equal (car rl-order) 0) (<= (length rl-order) (length rl-axes))
         (vl-every
           '(lambda (rl-axis rl-d rl-v rl-e rl-r rl-lim)
              (setq rl-pos (c3d-g6-index-of rl-k rl-order) rl-k (1+ rl-k))
              (and (c3d-d6-number-p rl-d) (<= 0.0 rl-d 1.0e6)
                   (c3d-r10g-unit rl-v) (or (equal rl-v rl-axis 1.0e-10)
                                           (equal rl-v (c3d-vscale rl-axis -1.0) 1.0e-10))
                   (c3d-d6-number-p rl-r) (>= rl-r 0.0)
                   (or (null (setq rl-limit (if (> (c3d-vdot rl-v rl-axis) 0.0)
                                                (car rl-lim) (cadr rl-lim))))
                       (<= rl-d (+ rl-limit 1.0e-9)))
                   (if (> rl-d 0.0)
                     (and rl-pos (or (= rl-pos 0) (= *ci-margin* 0.0))
                          (c3d-d6-number-p rl-e) (<= 0.0 rl-e rl-drive)
                          (> rl-r 0.0) (equal rl-d (* rl-r (- rl-drive rl-e)) 1.0e-7))
                     T)))
           rl-axes rl-dist rl-dirs rl-times rl-rates rl-limits)))
  (setq rl-k 0)
  (foreach rl-pos rl-order
    (setq rl-ok (and rl-ok (eq (type rl-pos) 'INT) (<= 0 rl-pos) (< rl-pos (length rl-axes))
                     (= rl-k (c3d-g6-index-of rl-pos rl-order))
                     (c3d-d6-number-p (nth rl-pos rl-times))
                     (<= rl-prev (setq rl-prev (nth rl-pos rl-times)) (+ rl-drive 1.0e-8)))
          rl-k (1+ rl-k)))
  rl-ok)

(defun c3d-r11-advance (rl-bodies rl-dirs rl-dist / rl-next rl-body)
  (setq rl-next *c3d-pv-last*)
  (foreach rl-body rl-bodies
    (setq rl-next (c3d-r8-advance rl-next rl-body (car rl-dirs) (car rl-dist))
          rl-dirs (cdr rl-dirs) rl-dist (cdr rl-dist)))
  rl-next)

;;; A roundoff retry can only shorten travel. Reduce upstream distances
;;; more in driver-time units, including across a change of reduction ratio.
(defun c3d-r11-trim (rl-step / rl-idx rl-order rl-rank rl-new rl-ok rl-cut)
  (setq rl-idx 0 rl-ok T rl-order (c3d-get 'ORDER rl-step)
        rl-new (mapcar '(lambda (rl-d rl-rate)
          (setq rl-rank (c3d-g6-index-of rl-idx rl-order) rl-idx (1+ rl-idx)
                rl-cut (if (and rl-rank (> rl-d 0.0))
                         (min rl-d (* 1.0e-8 rl-rate (- (length rl-order) rl-rank))) 0.0))
          (if (> rl-cut 1.0e-6) (setq rl-ok nil))
          (- rl-d rl-cut)) (c3d-get 'DISTANCES rl-step) (c3d-get 'RATIOS rl-step)))
  (if (and rl-ok (> (car rl-new) 1.0e-9))
    (c3d-put 'ROUNDOFF-BACKOFF (mapcar '- (c3d-get 'DISTANCES rl-step) rl-new)
      (c3d-put 'DISTANCES rl-new (c3d-put 'DRIVE (car rl-new) rl-step)))))

(defun c3d-r11-present (rl-bodies rl-dir rl-step /
    *r11-proof* rl-clock rl-status rl-from rl-to rl-next rl-proof rl-tries)
  (setq rl-step (c3d-put 'TYPE "RELAY" rl-step) rl-clock (c3d-get 'DRIVE rl-step)
        rl-status (c3d-get 'STATUS rl-step) rl-tries 0 rl-from (c3d-get 'POSES *c3d-pv-last*))
  (cond
    ((or (equal rl-status "BLOCKED") (<= rl-clock 1.0e-9))
      (c3d-r8-present (car rl-bodies) (cadr rl-bodies) *c3d-pv-last* rl-step rl-dir))
    (T
      (while (and rl-step (not rl-proof) (< rl-tries 2))
        (setq rl-next (c3d-r11-advance rl-bodies (c3d-get 'DIRECTIONS rl-step) (c3d-get 'DISTANCES rl-step))
              rl-to (c3d-get 'POSES rl-next)
              rl-proof (c3d-r11-proof rl-bodies rl-from rl-to (c3d-get 'ENTRIES rl-step) rl-clock *ci-margin*)
              rl-tries (1+ rl-tries))
        (if (and (not rl-proof) (= rl-tries 1)) (setq rl-step (c3d-r11-trim rl-step))))
      (if rl-proof
        (progn
          (setq *r11-proof* (list rl-from rl-to *ci-margin* rl-proof))
          (c3d-r8-present (car rl-bodies) (cadr rl-bodies) rl-next rl-step rl-dir))
        (list nil '("COLLISION_HOLD" "RELAY_PATH_UNPROVEN") rl-dir)))))

(defun c3d-r11-preview (rl-next rl-part rl-local rl-request rl-plan /
    rl-bodies rl-move rl-dir rl-len rl-from rl-slides rl-axes rl-limits rl-step rl-status)
  (cond
    ((not (and (boundp '*r11-relay*) *r11-relay* (equal *ci-mode* "On")))
      (c3d-r10-preview rl-next rl-part rl-local rl-request rl-plan))
    ((not (setq rl-bodies (car *r11-relay*)
                rl-move (c3d-r9-request rl-bodies rl-part *c3d-pv-last* rl-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq rl-from (c3d-get 'POSES *c3d-pv-last*) rl-dir (car rl-move) rl-len (cadr rl-move)
            rl-slides (mapcar '(lambda (rl-b) (c3d-r11-slide rl-b rl-from)) rl-bodies)
            rl-axes (mapcar '(lambda (rl-b) (c3d-get 'AXIS rl-b)) rl-bodies)
            rl-limits (mapcar 'c3d-r11-limits rl-bodies)
            rl-step (c3d-r11-solve rl-slides (cadr *r11-relay*) rl-axes rl-dir rl-len *ci-margin* rl-limits T)
            rl-status (c3d-get 'STATUS rl-step))
      (cond
        ((equal rl-status "INPUT_CHANGED") (list nil '("STOP" "INPUT_CHANGED")))
        ((or (equal rl-status "BLOCKED")
             (and (equal rl-status "STOP") (= 0.0 (c3d-get 'DRIVE rl-step)))
             (c3d-r11-valid-step rl-step rl-axes rl-dir rl-len rl-limits))
          (c3d-r11-present rl-bodies rl-dir rl-step))
        (T (list nil '("COLLISION_HOLD" "RELAY_STEP_UNVERIFIED") rl-dir))))))
