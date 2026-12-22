;;; R10. The host supplies a supporting plane from a read-only prism
;;; inspection. A block name, drawing layer or bounding box is insufficient.
(defun c3d-r10-ramp (wr-id)
  (c3d-r10-decode-ramp (C3D_CI22_RAMP_7 wr-id)))

(defun c3d-r10-decode-ramp (wr-r / wr-n)
  (if (and (c3d-d6-list-p wr-r) (= (length wr-r) 1)) (setq wr-r (car wr-r)))
  (if (and (c3d-d6-list-p wr-r) (= (length wr-r) 3) (equal (car wr-r) "RAMP")
           (c3d-d6-vector-p (setq wr-n (cadr wr-r)))
           (c3d-d6-vector-p (caddr wr-r))
           (equal 1.0 (c3d-vdot wr-n wr-n) 1.0e-9))
    wr-r))

(defun c3d-r10-distinct (wd-model wd-poses / wd-js)
  (setq wd-js (c3d-get 'JOINTS wd-model))
  (and (= 2 (length (c3d-get 'PARTS wd-model))) (= 2 (length wd-js))
       (not (c3d-get 'FIXED wd-model))
       (vl-every '(lambda (wd-j)
          (and (equal (c3d-get 'TYPE wd-j) "SLIDER")
               (member "WORLD" (list (c3d-get 'A wd-j) (c3d-get 'B wd-j))))) wd-js)
       (vl-every '(lambda (wd-r) (equal "LIMIT" (c3d-get 'TYPE wd-r)))
                 (c3d-get 'RELATIONS wd-model))
       (< (abs (c3d-vdot (c3d-if-axis (car wd-js) wd-poses)
                         (c3d-if-axis (cadr wd-js) wd-poses))) 0.9999999999)))

;;; The reference plane and raw box must move by the same WCS delta on
;;; every frame. Rotation is rejected in c3d-r8-raw before any use.
(defun c3d-r10-at (wa-body wa-poses / wa-raw wa-face wa-delta)
  (setq wa-raw (c3d-r8-raw wa-body wa-poses) wa-face (c3d-get 'RAMP wa-body))
  (if wa-face
    (setq wa-delta (c3d-v- (c3d-get 'POSITION (c3d-r8-pose wa-body wa-poses))
                            (c3d-get 'POSITION (c3d-get 'BASE wa-body)))
          wa-face (list "RAMP" (cadr wa-face) (c3d-v+ (caddr wa-face) wa-delta))))
  (list wa-raw wa-raw (c3d-get 'PATH wa-body) wa-face))

(defun c3d-r10-slide (ws-b ws-poses ws-delta / ws-row ws-pose ws-far ws-pad)
  (setq ws-row (c3d-r10-at ws-b ws-poses) ws-pose (c3d-r8-pose ws-b ws-poses)
        ws-far (c3d-put 'POSITION (c3d-v+ (c3d-get 'POSITION ws-pose) ws-delta) ws-pose)
        ws-pad (c3d-r7-box ws-b ws-pose ws-far))
  (if (not ws-pad) (c3d-d6c-fail "WEDGE_SWEEP_INVALID"))
  (list (car ws-row) ws-pad (caddr ws-row) (nth 3 ws-row)))

(defun c3d-r10-config (wc-model wc-poses wc-driver /
    wc-ids wc-other wc-a wc-b wc-body wc-walls wc-normal wc-da wc-db wc-axis wc-ratio)
  (setq wc-ids (mapcar 'car (c3d-get 'PARTS wc-model))
        wc-other (if (equal wc-driver (car wc-ids)) (cadr wc-ids) (car wc-ids)))
  (if (and (member wc-driver wc-ids)
           (setq wc-a (c3d-r10-axis-body wc-driver wc-model wc-poses T))
           (setq wc-b (c3d-r10-axis-body wc-other wc-model wc-poses T))
           (not (equal (c3d-get 'OWNER wc-a) (c3d-get 'OWNER wc-b)))
           (setq wc-normal (c3d-r10-normal (c3d-r10-at wc-a wc-poses) (c3d-r10-at wc-b wc-poses)))
           (> (abs (setq wc-da (c3d-vdot wc-normal (c3d-get 'AXIS wc-a)))) 1.0e-8)
           (> (abs (setq wc-db (c3d-vdot wc-normal (c3d-get 'AXIS wc-b)))) 1.0e-8))
    (progn
      (setq wc-axis (c3d-vscale (c3d-get 'AXIS wc-b) (if (< wc-db 0.0) -1.0 1.0))
            wc-ratio (abs (/ wc-da wc-db)))
      (foreach wc-body *ci-bodies*
        (if (not (c3d-get 'PART wc-body)) (setq wc-walls (cons wc-body wc-walls))))
      (if (= (length *ci-bodies*) (+ 2 (length wc-walls)))
        (list (cons (cons 'NORMAL wc-normal) wc-a)
              (append (list (cons 'LIFT-AXIS wc-axis) (cons 'LIFT-RATIO wc-ratio)) wc-b)
              (reverse wc-walls))))))

(defun c3d-r10-start (/ wt-last wt-p wt-model wt-part wt-other)
  (setq *r10-wedge* nil *r9-chain* nil *r8-pair* nil *r8-detail* nil
        wt-last (c3d-get 'LAST *sm-g6-state*) wt-model (c3d-get 'MODEL wt-last)
        wt-p (c3d-get 'POSES wt-last) wt-part (c3d-get 'PART *c3d-ik-request*))
  (cond
    ((not (and (equal *ci-mode* "On") (c3d-r8-enabled-p) (c3d-r10-distinct wt-model wt-p)))
      (c3d-r9-start))
    ((setq *r10-wedge* (c3d-r10-config wt-model wt-p wt-part))
      (setq wt-other (c3d-get 'PART (cadr *r10-wedge*))
            *r8-detail* (list '(STATUS . "READY") '(TYPE . "WEDGE") (cons 'DRIVER wt-part)
                         (cons 'FOLLOWER wt-other) (cons 'RATIO (c3d-get 'LIFT-RATIO (cadr *r10-wedge*)))))
      (princ (if (> *ci-margin* 0.0)
        "\n[C3DPUSH] 경사면의 최소 간격을 유지하고 선택한 부품만 움직입니다."
        (strcat "\n[C3DPUSH] WEDGE READY / " wt-part " → " wt-other
                " / 경사면 접촉 시 함께 이동, 후퇴 시 분리")))
      *r10-wedge*)
    (T
      (setq *r8-detail* '((STATUS . "UNSUPPORTED")))
      (princ "\n[C3DPUSH] 경사면과 이동축을 확인할 수 없어 기존 간섭 검사를 유지합니다.")
      nil)))

;;; A re-read may return another vertex of the very same plane. Recheck
;;; normal, signed plane offset and shape type while the raw scan is guarded.
(defun c3d-r10-current (wu-b / wu-face wu-new wu-id)
  (setq wu-face (c3d-get 'RAMP wu-b) wu-id (c3d-get 'ID wu-b))
  (if wu-face
    (and (setq wu-new (c3d-r10-ramp wu-id))
         (equal (cadr wu-face) (cadr wu-new) 1.0e-12)
         (equal 0.0 (c3d-vdot (cadr wu-face) (c3d-v- (caddr wu-face) (caddr wu-new))) 1.0e-9))
    (equal "BOX" (C3D_CI22_BOX_7 wu-id))))

(defun c3d-r10-verify-pair (wv-a wv-b wv-margin wv-phase / wv-keys)
  (and (boundp '*r10-verified*) *r10-verified*
       (equal wv-phase (car *r10-verified*)) (= wv-margin (cadr *r10-verified*))
       (c3d-get 'MOVING wv-a) (c3d-get 'MOVING wv-b)
       (setq wv-keys (list (c3d-r9-key wv-a) (c3d-r9-key wv-b)))
       (or (equal wv-keys (caddr *r10-verified*))
           (equal (reverse wv-keys) (caddr *r10-verified*)))))

(defun c3d-r10-clear (we-a we-b we-poses)
  (c3d-r10-safe (c3d-r10-at we-a we-poses) (c3d-r10-at we-b we-poses) *ci-margin*))

;;; Along a preview step the supporting-plane gap decreases to contact
;;; and then stays constant, or increases on retraction. External solids
;;; still pass through the normal full swept-bound and endpoint checks.
(defun c3d-r10-check (wk-from wk-to wk-phase / *r10-verified* wk-a wk-b wk-check)
  (if (not (and (boundp '*r10-wedge*) *r10-wedge* (equal *ci-mode* "On")))
    (c3d-r9-check wk-from wk-to wk-phase)
    (progn
      (setq wk-a (car *r10-wedge*) wk-b (cadr *r10-wedge*))
      (if (and (equal wk-phase "COMMIT")
               (not (and (c3d-r10-current wk-a) (c3d-r10-current wk-b))))
        (c3d-d6c-fail "PUSH_SOURCE_CHANGED"))
      (if (not (and (c3d-r10-clear wk-a wk-b wk-from) (c3d-r10-clear wk-a wk-b wk-to)))
        (c3d-d6c-fail "PUSH_FACE_ORDER_INVALID"))
      (setq *r10-verified* (list wk-phase *ci-margin* (list (c3d-r9-key wk-a) (c3d-r9-key wk-b)))
            wk-check (c3d-ci-evaluate *ci-mode* *ci-margin* *ci-bodies* wk-from wk-to wk-phase))
      (c3d-put 'WEDGE-NORMAL (c3d-get 'NORMAL wk-a)
        (c3d-put 'SEPARATING-AXIS (list (c3d-get 'PATH wk-a) (c3d-get 'PATH wk-b)) wk-check)))))

(defun c3d-r10-move (wm-a wm-b wm-dir wm-axis wm-drive wm-follow)
  (c3d-r8-advance (c3d-r8-advance *c3d-pv-last* wm-b wm-axis wm-follow) wm-a wm-dir wm-drive))

;;; Do not advance the follower farther in order to hide inward roundoff.
;;; Reduce the closing travel of the driver, then require a fresh proof.
(defun c3d-r10-present (wp-a wp-b wp-dir wp-axis wp-step /
    wp-drive wp-follow wp-next wp-poses wp-rate wp-offset wp-back)
  (setq wp-drive (c3d-get 'DRIVE wp-step) wp-follow (c3d-get 'FOLLOW wp-step)
        wp-step (append wp-step (list '(TYPE . "WEDGE") (cons 'DRIVER-DIR wp-dir)
                 (cons 'FOLLOWER-DIR wp-axis) (cons 'NORMAL (c3d-get 'NORMAL wp-a)))))
  (cond
    ((or (equal (c3d-get 'STATUS wp-step) "BLOCKED") (<= wp-drive 1.0e-9))
      (c3d-r8-present wp-a wp-b *c3d-pv-last* wp-step wp-dir))
    (T
      (setq wp-next (c3d-r10-move wp-a wp-b wp-dir wp-axis wp-drive wp-follow)
            wp-poses (c3d-get 'POSES wp-next)
            wp-offset (c3d-r10-offset (c3d-r10-at wp-a wp-poses) (c3d-r10-at wp-b wp-poses))
            wp-rate (c3d-vdot wp-dir (c3d-get 'NORMAL wp-a)))
      (if (and wp-offset (> wp-rate 0.0)
               (if (= *ci-margin* 0.0) (< wp-offset 0.0) (<= wp-offset *ci-margin*))
               (setq wp-back (max 1.0e-8 (/ (+ (- *ci-margin* wp-offset) 1.0e-10) wp-rate)))
               (<= wp-back 1.0e-6) (> wp-drive wp-back))
        (setq wp-drive (- wp-drive wp-back)
              wp-step (c3d-put 'DRIVE wp-drive (c3d-put 'ROUNDOFF-BACKOFF wp-back wp-step))
              wp-next (c3d-r10-move wp-a wp-b wp-dir wp-axis wp-drive wp-follow)
              wp-poses (c3d-get 'POSES wp-next)))
      (if (c3d-r10-clear wp-a wp-b wp-poses)
        (c3d-r8-present wp-a wp-b wp-next wp-step wp-dir)
        (list nil '("COLLISION_HOLD" "WEDGE_PLANE_UNPROVEN") wp-dir)))))

(defun c3d-r10-preview (wp-next wp-part wp-local wp-request wp-plan /
    wp-a wp-b wp-move wp-from wp-dir wp-axis wp-len wp-lift wp-step)
  (cond
    ((not (and (boundp '*r10-wedge*) *r10-wedge* (equal *ci-mode* "On")))
      (c3d-r9-preview wp-next wp-part wp-local wp-request wp-plan))
    ((not (setq wp-a (car *r10-wedge*) wp-b (cadr *r10-wedge*)
                wp-move (c3d-r8-request wp-a wp-b wp-part *c3d-pv-last* wp-next)))
      (list nil '("COLLISION_HOLD" "PUSH_REQUEST_UNVERIFIED")))
    (T
      (setq wp-from (c3d-get 'POSES *c3d-pv-last*) wp-dir (car wp-move) wp-len (cadr wp-move)
            wp-axis (c3d-get 'LIFT-AXIS wp-b) wp-lift (* wp-len (c3d-get 'LIFT-RATIO wp-b))
            wp-step (c3d-r10-solve
              (c3d-r10-slide wp-a wp-from (c3d-vscale wp-dir wp-len))
              (c3d-r10-slide wp-b wp-from (c3d-vscale wp-axis wp-lift))
              (caddr *r10-wedge*) wp-dir wp-axis *ci-margin* wp-len
              (c3d-r8-limit wp-a wp-dir *c3d-pv-last*)
              (c3d-r8-limit wp-b wp-axis *c3d-pv-last*) T))
      (if (equal (c3d-get 'STATUS wp-step) "INPUT_CHANGED")
        (list nil '("STOP" "INPUT_CHANGED"))
        (c3d-r10-present wp-a wp-b wp-dir wp-axis wp-step)))))
