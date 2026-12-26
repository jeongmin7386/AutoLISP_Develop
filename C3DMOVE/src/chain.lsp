;;; R9. Keep the picked body first. Remaining rows retain their model order.
;;; The solver computes contact order independently on each input step.
(defun c3d-r9-id (ch-b) (c3d-get 'PART ch-b))

(defun c3d-r9-config (ch-source ch-part /
    ch-model ch-ids ch-poses ch-count ch-a ch-b ch-x ch-bodies ch-owners ch-walls ch-ok)
  (setq ch-model (c3d-get 'MODEL ch-source) ch-poses (c3d-get 'POSES ch-source)
        ch-ids (mapcar 'car (c3d-get 'PARTS ch-model)) ch-count (length ch-ids))
  (if (and (<= 3 ch-count 16) (member ch-part ch-ids)
           (= ch-count (length (c3d-get 'JOINTS ch-model)))
           (not (c3d-get 'FIXED ch-model))
           (vl-every '(lambda (ch-rel) (equal "LIMIT" (c3d-get 'TYPE ch-rel)))
                     (c3d-get 'RELATIONS ch-model))
           (setq ch-a (c3d-r8-axis-body ch-part ch-model ch-poses)))
    (progn
      (setq ch-ok T ch-owners (list (c3d-get 'OWNER ch-a)))
      (foreach ch-x ch-ids
        (if (and ch-ok (not (equal ch-x ch-part)))
          (if (and (setq ch-b (c3d-r8-axis-body ch-x ch-model ch-poses))
                   (not (member (c3d-get 'OWNER ch-b) ch-owners))
                   (<= (c3d-vlength (c3d-vcross (c3d-get 'AXIS ch-a) (c3d-get 'AXIS ch-b))) 1.0e-12))
            (setq ch-owners (cons (c3d-get 'OWNER ch-b) ch-owners)
                  ch-bodies (cons ch-b ch-bodies))
            (setq ch-ok nil))))
      (foreach ch-x *ci-bodies*
        (if (not (c3d-r9-id ch-x)) (setq ch-walls (cons ch-x ch-walls))))
      (if (and ch-ok (= (length ch-owners) ch-count)
               (= (+ ch-count (length ch-walls)) (length *ci-bodies*)))
        (list (cons ch-a (reverse ch-bodies)) (reverse ch-walls))))))

(defun c3d-r9-start (/ ch-source ch-id ch-ids)
  (setq *r9-chain* nil *r8-pair* nil *r8-detail* nil
        ch-source (c3d-get 'LAST *sm-g6-state*) ch-id (c3d-get 'PART *c3d-ik-request*))
  (cond
    ((or (not (equal *ci-mode* "On")) (not (c3d-r8-enabled-p))) nil)
    ((< (length (c3d-get 'PARTS (c3d-get 'MODEL ch-source))) 3) (c3d-r8-start))
    ((setq *r9-chain* (c3d-r9-config ch-source ch-id))
      (setq ch-ids (mapcar 'c3d-r9-id (car *r9-chain*))
            *r8-detail* (list '(STATUS . "READY") (cons 'DRIVER ch-id) (cons 'PARTS ch-ids)))
      (princ (if (> *ci-margin* 0.0)
        "\n[C3DPUSH] 최소 간격이 양수여서 선택한 부품만 움직입니다."
        (strcat "\n[C3DPUSH] READY / 슬라이더 " (itoa (length ch-ids))
          "개 / 구동 " ch-id " / 닿는 순서대로 밀고 후퇴하면 분리됩니다.")))
      *r9-chain*)
    (T
      (setq *r8-detail* '((STATUS . "UNSUPPORTED")))
      (princ "\n[C3DPUSH] 연쇄 밀기 조건이 맞지 않아 기존 간섭 검사를 유지합니다.")
      nil)))

;;; Validate the original single-driver proposal. A non-driver must not
;;; arrive with movement from another controller or a changed joint value.
(defun c3d-r9-request (ch-bodies ch-part ch-last ch-next / ch-move ch-ref)
  (if (and (setq ch-move (c3d-r8-request (car ch-bodies) (cadr ch-bodies) ch-part ch-last ch-next))
           (vl-every
             '(lambda (ch-b)
               (and (equal (c3d-r8-pose ch-b (c3d-get 'POSES ch-last))
                           (c3d-r8-pose ch-b (c3d-get 'POSES ch-next)))
                    (setq ch-ref (c3d-get 'REF ch-b))
                    (equal (c3d-g6-coordinate-value ch-ref (c3d-get 'COORDINATES ch-last))
                           (c3d-g6-coordinate-value ch-ref (c3d-get 'COORDINATES ch-next)))))
             (cddr ch-bodies)))
    ch-move))

;;; The same worst-case input travel bounds every follower. Use that whole
;;; range to compute conservative floating-point padding for each slide.
(defun c3d-r9-slide (ch-b ch-from ch-delta / ch-p ch-limit ch-box)
  (setq ch-p (c3d-r8-pose ch-b ch-from)
        ch-limit (c3d-put 'POSITION (c3d-v+ (c3d-get 'POSITION ch-p) ch-delta) ch-p)
        ch-box (c3d-r7-box ch-b ch-p ch-limit))
  (if (null ch-box) (c3d-d6c-fail "PUSH_SWEEP_INVALID"))
  (list (c3d-r8-raw ch-b ch-from) ch-box (c3d-get 'PATH ch-b)))

;;; The relative displacement of two parallel bodies delayed by different
;;; entry distances is monotone, including when one never starts. A common
;;; separating axis in the same order suffices over the whole preview step.
;;; Rows are (part-id initial-box new-box). Compute each box just once.
(defun c3d-r9-boxes (ch-bodies ch-from ch-to)
  (mapcar '(lambda (ch-b)
    (list (c3d-r9-id ch-b) (c3d-r8-raw ch-b ch-from) (c3d-r8-raw ch-b ch-to))) ch-bodies))

(defun c3d-r9-conflict (ch-rows / ch-a ch-b ch-bad)
  (while (and (cdr ch-rows) (not ch-bad))
    (setq ch-a (car ch-rows) ch-rows (cdr ch-rows))
    (foreach ch-b ch-rows
      (if (and (not ch-bad)
               (not (c3d-r8-separated (cadr ch-a) (cadr ch-b) (caddr ch-a) (caddr ch-b))))
        (setq ch-bad (list ch-a ch-b)))))
  ch-bad)

;;; Verification is scoped to one call to c3d-ci-evaluate. No external
;;; obstacle or other leaf can acquire the certificate of a sliding part.
(defun c3d-r9-key (ch-b)
  (list (c3d-r9-id ch-b) (c3d-get 'OWNER ch-b) (c3d-get 'PATH ch-b)))

(defun c3d-r9-verify-pair (ch-a ch-b)
  (or (and (boundp '*r8-verified*) *r8-verified* (c3d-r8-match *r8-verified* ch-a ch-b))
      (and (boundp '*r9-verified*) *r9-verified*
           (c3d-get 'MOVING ch-a) (c3d-get 'MOVING ch-b)
           (member (c3d-r9-key ch-a) *r9-verified*)
           (member (c3d-r9-key ch-b) *r9-verified*))))

(defun c3d-r9-check (ch-from ch-to ch-phase / *r9-verified* ch-bodies ch-check)
  (if (not (and (boundp '*r9-chain*) *r9-chain* (equal *ci-mode* "On") (= *ci-margin* 0.0)))
    (c3d-r8-check ch-from ch-to ch-phase)
    (progn
      (setq ch-bodies (car *r9-chain*))
      (if (and (equal ch-phase "COMMIT")
               (not (vl-every '(lambda (ch-b)
                   (equal "BOX" (C3D_CI22_BOX_6 (c3d-get 'ID ch-b)))) ch-bodies)))
        (c3d-d6c-fail "PUSH_SOURCE_CHANGED"))
      (if (c3d-r9-conflict (c3d-r9-boxes ch-bodies ch-from ch-to))
        (c3d-d6c-fail "PUSH_FACE_ORDER_INVALID"))
      (setq *r9-verified* (mapcar 'c3d-r9-key ch-bodies)
            ch-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* ch-from ch-to ch-phase))
      (c3d-put 'SEPARATING-AXIS (mapcar 'caddr *r9-verified*) ch-check))))

(defun c3d-r9-advance (ch-bodies ch-dir ch-dist / ch-state ch-b)
  (setq ch-state *c3d-pv-last*)
  (foreach ch-b ch-bodies
    (setq ch-state (c3d-r8-advance ch-state ch-b ch-dir (car ch-dist)) ch-dist (cdr ch-dist)))
  ch-state)

;;; INSERT arithmetic may round an exact contact inward. A local backoff on
;;; one follower can then penetrate the part behind it. Collect directed
;;; contacts once and propagate the upper bounds toward the driver before
;;; rebuilding any poses. A correction can only decrease a proposed move.
(defun c3d-r9-backoff (ch-boxes ch-dist ch-dir /
    ch-table ch-a ch-b ch-da ch-db ch-gap ch-edges ch-edge ch-budget ch-changed ch-count)
  (setq ch-table (mapcar '(lambda (ch-row ch-d) (cons (car ch-row) ch-d)) ch-boxes ch-dist)
        ch-budget (length ch-boxes) ch-count 0 ch-changed T)
  (foreach ch-a ch-boxes
    (setq ch-da (c3d-get (car ch-a) ch-table))
    (if (> ch-da 0.0)
      (foreach ch-b ch-boxes
        (if (and (not (equal (car ch-a) (car ch-b)))
                 (setq ch-db (c3d-get (car ch-b) ch-table))
                 (>= ch-da (- ch-db 1.0e-6))
                 (setq ch-gap (c3d-r8-entry (cadr ch-a) (cadr ch-b) ch-dir
                                  (+ 1.0e-6 (- ch-da ch-db))))
                 (equal (- ch-da ch-db) ch-gap 1.0e-6))
          (setq ch-edges (cons (list (car ch-a) (car ch-b) ch-gap) ch-edges))))))
  (while (and ch-changed (> ch-budget 0))
    (setq ch-changed nil ch-budget (1- ch-budget))
    (foreach ch-edge ch-edges
      (setq ch-da (c3d-get (car ch-edge) ch-table)
            ch-db (max 0.0 (- (+ (c3d-get (cadr ch-edge) ch-table) (caddr ch-edge)) 1.0e-8)))
      (if (< ch-db ch-da)
        (setq ch-table (c3d-put (car ch-edge) ch-db ch-table)
              ch-changed T ch-count (1+ ch-count)))))
  (if (and (> ch-count 0) (not ch-changed)
           (vl-every '(lambda (ch-old ch-item) (<= 0.0 (- ch-old (cdr ch-item)) 1.0e-6))
                     ch-dist ch-table))
    (mapcar 'cdr ch-table)))

(defun c3d-r9-fit (ch-bodies ch-dir ch-step /
    ch-dist ch-state ch-first ch-boxes ch-fit)
  (setq ch-dist (c3d-get 'DISTANCES ch-step) ch-first (c3d-get 'POSES *c3d-pv-last*))
  (if (not (and (= (length ch-dist) (length ch-bodies))
                (equal (car ch-dist) (c3d-get 'DRIVE ch-step))
                (vl-every '(lambda (ch-d) (and (c3d-d6-number-p ch-d) (<= 0.0 ch-d (car ch-dist)))) ch-dist)))
    (c3d-d6c-fail "CHAIN_DISTANCE_INVALID"))
  (setq ch-state (c3d-r9-advance ch-bodies ch-dir ch-dist)
        ch-boxes (c3d-r9-boxes ch-bodies ch-first (c3d-get 'POSES ch-state)))
  (cond
    ((not (c3d-r9-conflict ch-boxes)) (list ch-state ch-step))
    ((and (setq ch-fit (c3d-r9-backoff ch-boxes ch-dist ch-dir))
          (setq ch-state (c3d-r9-advance ch-bodies ch-dir ch-fit))
          (not (c3d-r9-conflict (c3d-r9-boxes ch-bodies ch-first (c3d-get 'POSES ch-state)))))
      (list ch-state
        (c3d-put 'ROUNDOFF-BACKOFF (mapcar '- ch-dist ch-fit)
          (c3d-put 'DRIVE (car ch-fit) (c3d-put 'DISTANCES ch-fit ch-step)))))))

;;; The shared presenter calls this only on a matching SHOW receipt or a
;;; non-advancing hold. Never count an attempted or cancelled frame as travel.
(defun c3d-r9-count (ch-key / ch-num)
  (if (setq ch-num (c3d-get ch-key *r8-detail*)) ch-num 0))

(defun c3d-r9-idle-step (ch-step)
  (c3d-put 'DRIVE 0.0
    (if (and (boundp '*r9-chain*) *r9-chain*)
      (c3d-put 'DISTANCES (mapcar '(lambda (ch-b) 0.0) (car *r9-chain*)) ch-step)
      (c3d-put 'FOLLOW 0.0 ch-step))))

(defun c3d-r9-result (ch-a ch-b ch-state ch-step / ch-poses ch-bodies ch-id ch-n ch-d)
  (if (not (and (boundp '*r9-chain*) *r9-chain*))
    (c3d-r8-result ch-a ch-b ch-state ch-step)
    (progn
      (setq ch-poses (c3d-get 'POSES ch-state) ch-bodies (car *r9-chain*)
            ch-id (c3d-r9-id ch-a) ch-n 0)
      (foreach ch-d (c3d-get 'DISTANCES ch-step)
        (if (> ch-d 0.0) (setq ch-n (1+ ch-n))))
      (append ch-step
        (list (cons 'DRIVER ch-id) (cons 'PARTS (mapcar 'c3d-r9-id ch-bodies))
          (cons 'POSITIONS (mapcar '(lambda (ch-item)
             (cons (c3d-r9-id ch-item) (c3d-get 'POSITION (c3d-r8-pose ch-item ch-poses)))) ch-bodies))
          (cons 'PUSH-FRAMES (+ (c3d-r9-count 'PUSH-FRAMES) (if (> ch-n 1) 1 0)))
          (cons 'CHAIN-FRAMES (+ (c3d-r9-count 'CHAIN-FRAMES) (if (> ch-n 2) 1 0)))
          (cons 'MAX-MOVING (max (c3d-r9-count 'MAX-MOVING) ch-n)))))))

(defun c3d-r9-preview (ch-next ch-part ch-local ch-request ch-plan /
    ch-bodies ch-move ch-from ch-dir ch-len ch-delta ch-slides ch-limits ch-step ch-status ch-frame)
  (cond
    ((not (and (boundp '*r9-chain*) *r9-chain* (equal *ci-mode* "On")))
      (c3d-r8-preview ch-next ch-part ch-local ch-request ch-plan))
    ((not (setq ch-bodies (car *r9-chain*)
                ch-move (c3d-r9-request ch-bodies ch-part *c3d-pv-last* ch-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq ch-from (c3d-get 'POSES *c3d-pv-last*) ch-dir (car ch-move) ch-len (cadr ch-move)
            ch-delta (c3d-vscale ch-dir ch-len)
            ch-slides (mapcar '(lambda (ch-b) (c3d-r9-slide ch-b ch-from ch-delta)) ch-bodies)
            ch-limits (mapcar '(lambda (ch-b) (c3d-r8-limit ch-b ch-dir *c3d-pv-last*)) ch-bodies)
            ch-step (c3d-r9-solve ch-slides (cadr *r9-chain*) ch-dir ch-len *ci-margin* ch-limits T)
            ch-status (c3d-get 'STATUS ch-step))
      (cond
        ((equal ch-status "INPUT_CHANGED") (list nil '("STOP" "INPUT_CHANGED")))
        ((or (equal ch-status "BLOCKED") (<= (c3d-get 'DRIVE ch-step) 1.0e-9))
          (c3d-r8-present (car ch-bodies) (cadr ch-bodies) *c3d-pv-last* ch-step ch-dir))
        ((setq ch-frame (c3d-r9-fit ch-bodies ch-dir ch-step))
          (c3d-r8-present (car ch-bodies) (cadr ch-bodies) (car ch-frame) (cadr ch-frame) ch-dir))
        (T (list nil '("COLLISION_HOLD" "PUSH_FACE_ORDER_UNPROVEN") ch-dir))))))
